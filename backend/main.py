"""The HTTP API. Also serves the built interface when there is one."""

import asyncio
import contextlib
import json
import os
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.agents import prompts
from backend.agents.runtime import AdkRuntime
from backend.config import ROOT, settings
from backend.debate.engine import Debate
from backend import voice
from backend.debate.formats import FORMATS
from backend.debate.people import PEOPLE, card, voice_of
from backend.research.wikipedia import gather_evidence
from backend.schemas import DebateRequest, TurnRequest, VoiceRequest, VoteRequest, WarmRequest
from backend.store import Store

DIST = ROOT / "frontend" / "dist"
live: dict[str, Debate] = {}
warming: set[asyncio.Task] = set()
store = Store(settings.database)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    for debate in live.values():
        if debate.task and not debate.task.done():
            debate.task.cancel()


app = FastAPI(title="DebateArena AI", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    """Says whether a debate would work right now, and what to do if not."""
    return {**await _model_status(), "voice": voice.available()}


_status: dict = {"at": 0.0, "value": None}


async def _model_status() -> dict:
    """Listing models can take seconds while Ollama is busy, so a good answer is kept for a minute."""
    if _status["value"] and time.monotonic() - _status["at"] < 60:
        return _status["value"]
    value = await _ask_models()
    _status.update(at=time.monotonic(), value=value if value["ready"] else None)
    return value


async def _ask_models() -> dict:
    """Every model that could run a debate now, and which one is used by default."""
    models, problem, slow = [], "", False
    if settings.gemini_ready:
        models.append({"id": f"gemini/{settings.gemini_model}", "name": f"Gemini ({settings.gemini_model})"})
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15, connect=2)) as client:
            tags = await client.get(f"{settings.ollama_host}/api/tags")
            tags.raise_for_status()
            loaded = await client.get(f"{settings.ollama_host}/api/ps")
        for item in tags.json().get("models", []):
            if "completion" in item.get("capabilities", ["completion"]):
                models.append({"id": f"ollama_chat/{item['name']}", "name": item["name"]})
        running = loaded.json().get("models", []) if loaded.status_code == 200 else []
        slow = any(m.get("size_vram") == 0 for m in running)
    except (httpx.HTTPError, ValueError, KeyError):
        problem = "Ollama is not running. Start it to hold live debates."

    ids = [m["id"] for m in models]
    default = settings.model
    if default.startswith("ollama"):
        name = default.split("/", 1)[-1]
        default = f"ollama_chat/{name if ':' in name else name + ':latest'}"
        problem = problem or f"Model missing. Run: ollama pull {name}"
    elif default not in ids:
        models.insert(0, {"id": default, "name": default.split("/", 1)[-1]})
        ids.insert(0, default)
    if default not in ids and ids:
        default = ids[0]
    ready = default in ids
    return {
        "ready": ready, "model": default.split("/", 1)[-1], "default": default, "models": models,
        "slow": slow, "message": "" if ready else problem,
    }


@app.post("/api/warm", status_code=202)
async def warm(body: WarmRequest) -> dict:
    """Loads the model and the shared instructions while someone is still choosing a motion."""
    if any(d.status == "running" for d in live.values()) or not (await _model_status())["ready"]:
        return {"warming": False}
    if not (body.model or settings.model).startswith("ollama"):
        return {"warming": False}

    async def load() -> None:
        with contextlib.suppress(Exception):
            async for _ in AdkRuntime(body.model).stream("warm", prompts.SPEAKER, "Ready?", max_tokens=1, examples=prompts.EXAMPLES):
                pass

        if voice.available():
            await asyncio.to_thread(voice.say, "moderator", "Good evening, and welcome.")

    task = asyncio.create_task(load())
    warming.add(task)
    task.add_done_callback(warming.discard)
    return {"warming": True}


@app.post("/api/voice")
async def speech(body: VoiceRequest) -> Response:
    if voice_of(body.person) is None:
        raise HTTPException(404, "Nobody by that name has a voice.")
    if not voice.available():
        raise HTTPException(503, "The voices are not installed. Run: python -m backend.voice")
    sound = await asyncio.to_thread(voice.say, body.person, body.text)
    return Response(sound, media_type="audio/wav")


@app.get("/api/formats")
async def formats() -> dict:
    return {
        "formats": [
            {
                "id": f.id, "name": f.name, "tagline": f.tagline, "best_for": f.best_for, "turns": f.turn_count,
                "shape": [[t.side for t in p.turns] for p in f.phases],
            }
            for f in FORMATS.values()
        ],
        "people": [{**card(p), "bio": p["bio"]} for p in PEOPLE.values()],
    }


async def _run_and_save(debate: Debate) -> None:
    await debate.run()
    if debate.status == "done":
        await asyncio.to_thread(store.save, debate.summary(), debate.log())
        live.pop(debate.id, None)
    else:
        # Leave failed debates readable for a while so the screen can show why.
        asyncio.get_running_loop().call_later(300, live.pop, debate.id, None)


@app.post("/api/debates", status_code=201)
async def start(request: DebateRequest) -> dict:
    if request.format not in FORMATS:
        raise HTTPException(422, "Unknown debate format.")
    if request.pro_person not in PEOPLE or request.con_person not in PEOPLE:
        raise HTTPException(422, "That person is not in the cast.")
    if request.pro_person == request.con_person and not request.human:
        raise HTTPException(422, "Pick two different people.")
    if request.model and request.model not in {m["id"] for m in (await _model_status())["models"]}:
        raise HTTPException(422, "That model is not available any more. Pick another one.")
    if sum(d.status == "running" for d in live.values()) >= settings.max_running:
        raise HTTPException(429, "Another debate is still running. Let it finish or stop it first.")
    debate = Debate(request, AdkRuntime(request.model), gather_evidence)
    live[debate.id] = debate
    debate.task = asyncio.create_task(_run_and_save(debate))
    return {"id": debate.id}


@app.get("/api/debates")
async def history() -> list[dict]:
    return await asyncio.to_thread(store.list)


@app.get("/api/debates/{debate_id}")
async def read(debate_id: str) -> dict:
    if debate_id in live:
        return {**live[debate_id].summary(), "live": True}
    saved = await asyncio.to_thread(store.get, debate_id)
    if not saved:
        raise HTTPException(404, "That debate does not exist.")
    return {**saved, "live": False}


@app.get("/api/debates/{debate_id}/events")
async def events(debate_id: str, request: Request) -> StreamingResponse:
    debate = live.get(debate_id)
    if not debate:
        raise HTTPException(404, "That debate is not running.")
    last = request.headers.get("last-event-id", "")
    first = int(last) + 1 if last.isdigit() else 0

    async def feed():
        async for index, event in debate.follow(first):
            yield f"id: {index}\ndata: {json.dumps(event)}\n\n"

    return StreamingResponse(
        feed(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/debates/{debate_id}/turns/{turn_id}")
async def speak(debate_id: str, turn_id: str, body: TurnRequest) -> dict:
    debate = live.get(debate_id)
    if not debate:
        raise HTTPException(404, "That debate is not running.")
    waiting = next((e for e in reversed(debate.events) if e["type"] == "await_human"), None)
    if waiting and waiting["kind"] != "floor" and len(body.text.split()) < 3:
        raise HTTPException(422, "Say a little more: at least a few words.")
    try:
        debate.answer(turn_id, body.text)
    except LookupError as error:
        raise HTTPException(409, str(error)) from error
    return {"ok": True}


@app.post("/api/debates/{debate_id}/votes")
async def vote(debate_id: str, body: VoteRequest) -> dict:
    if debate := live.get(debate_id):
        debate.votes[body.when] = body.side
        return debate.votes
    votes = await asyncio.to_thread(store.vote, debate_id, body.when, body.side)
    if votes is None:
        raise HTTPException(404, "That debate does not exist.")
    return votes


@app.delete("/api/debates/{debate_id}")
async def remove(debate_id: str) -> dict:
    if debate := live.get(debate_id):
        if debate.task and not debate.task.done():
            debate.task.cancel()
        return {"stopped": True}
    if not await asyncio.to_thread(store.delete, debate_id):
        raise HTTPException(404, "That debate does not exist.")
    return {"deleted": True}


if DIST.is_dir() and not os.getenv("API_ONLY"):
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def interface(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404)
        target = (DIST / path).resolve()
        if path and target.is_file() and target.is_relative_to(DIST.resolve()):
            return FileResponse(target)
        return FileResponse(DIST / "index.html")
