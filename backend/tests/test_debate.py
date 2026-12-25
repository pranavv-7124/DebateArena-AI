"""Full debates through the real API and ADK, against a scripted Ollama."""

import asyncio
import json
import os
import socket
import tempfile
import threading
import time

import httpx
import pytest
import uvicorn

with socket.socket() as probe:
    probe.bind(("127.0.0.1", 0))
    PORT = probe.getsockname()[1]
os.environ.update(
    OLLAMA_HOST=f"http://127.0.0.1:{PORT}",
    DEBATE_MODEL="ollama_chat/gemma3:4b",
    JUDGE_MODEL="",
    DEBATE_DB=os.path.join(tempfile.mkdtemp(), "test.db"),
    FLOOR_QUESTION_SECONDS="0.2",
    API_ONLY="1",
)

from backend import main  # noqa: E402
from backend.agents.ollama import speeds  # noqa: E402
from backend.agents.runtime import AdkRuntime  # noqa: E402
from backend.debate.formats import FORMATS  # noqa: E402
from backend.tests import fake_ollama  # noqa: E402

EVIDENCE = [
    {"id": "E1", "title": "Four-day week", "url": "https://example.org/1", "text": "One trial kept output level across 61 firms."},
    {"id": "E2", "title": "Nursing", "url": "https://example.org/2", "text": "Nursing cover depends on hours worked."},
]


@pytest.fixture(scope="session", autouse=True)
def ollama():
    server = uvicorn.Server(uvicorn.Config(fake_ollama.app, port=PORT, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    yield
    server.should_exit = True


@pytest.fixture
async def client(monkeypatch):
    async def evidence(_queries):
        return [dict(e) for e in EVIDENCE]

    monkeypatch.setattr(main, "gather_evidence", evidence)
    fake_ollama.seen.clear()
    main._status.update(at=0.0, value=None)
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=60) as c:
        yield c


@pytest.fixture
def hosted(monkeypatch):
    """Judges and checkers run side by side, as they do with a hosted model."""
    monkeypatch.setattr(AdkRuntime, "local", False)


@pytest.fixture
def slow_computer():
    fake_ollama.state["seconds_per_token"] = 0.25
    yield
    fake_ollama.state["seconds_per_token"] = 0
    speeds.clear()


async def run(client, on_wait=None, **options):
    reply = await client.post("/api/debates", json={"topic": "Should we have a four-day week?"} | options)
    assert reply.status_code == 201, reply.text
    debate = main.live[reply.json()["id"]]
    events = []
    async for _, event in debate.follow():
        events.append(event)
        if event["type"] == "await_human" and on_wait:
            await asyncio.sleep(0.02)
            answer = await client.post(f"/api/debates/{debate.id}/turns/{event['id']}", json={"text": on_wait(event)})
            assert answer.status_code == 200, answer.text
    await debate.task
    return debate.id, events


def of(events, kind):
    return [e for e in events if e["type"] == kind]


@pytest.mark.parametrize("format_id", list(FORMATS))
async def test_every_format_reaches_a_verdict(client, format_id):
    _, events = await run(client, format=format_id)
    assert not of(events, "error"), of(events, "error")
    assert len(of(events, "turn_end")) == FORMATS[format_id].turn_count
    assert events[-1]["type"] == "done"
    assert of(events, "verdict")[0]["winner"] == "con"
    assert len(of(events, "ballot")) == 3


async def test_speech_streams_and_the_full_window_is_requested(client):
    _, events = await run(client, format="quickfire", rigor="fast")
    assert len(of(events, "say")) > 8
    assert all(call["options"]["num_ctx"] == 8192 for call in fake_ollama.seen)
    assert any(call.get("format") for call in fake_ollama.seen), "JSON calls should use a schema"
    assert len(of(events, "ballot")) == 1


async def test_invented_quotes_and_rulings_are_thrown_away(client, hosted):
    _, events = await run(client, format="quickfire")
    claims = [c for e in of(events, "check") for c in e["claims"]]
    assert claims and not any(c["status"] == "contradicted" for c in claims)
    analysis = of(events, "analysis")[0]
    assert analysis["weakest_pro"] == ""
    assert [f["name"] for f in analysis["fallacies"]] == ["Hasty generalisation"]


async def test_invented_figures_are_cut_from_agents_and_flagged_for_people(client):
    _, events = await run(client, format="quickfire")
    con_opening = of(events, "turn_end")[1]
    assert "87" not in con_opening["text"] and "Small shops pay" in con_opening["text"]
    mine = "I am against it, because 63% of all bakeries would close within a year of this rule."
    _, events = await run(client, on_wait=lambda e: mine, format="quickfire", human="con")
    assert next(e for e in of(events, "turn_end") if e["human"])["unsourced"][0]["figures"] == ["63"]


async def test_each_reply_is_tied_to_the_point_it_answers(client):
    _, events = await run(client, format="quickfire")
    assert [p["ref"] for p in of(events, "turn_end")[2]["points"]] == ["C1", "C2"]
    heading = of(events, "turn_end")[2]["text"].splitlines()[0]
    assert heading == "## C1: Someone is missing from that sum"
    assert "HOLES" not in "".join(e["text"] for e in of(events, "say"))
    assert [t["status"] for t in of(events, "verdict")[0]["flow"]] == ["answered"] * 4


async def test_a_model_stuck_in_a_loop_does_not_end_the_debate(client, monkeypatch):
    reply_for = fake_ollama.reply_for

    def stuck(body):
        task = body["messages"][-1]["content"]
        if "First line MOOD:" in task:
            raise fake_ollama.Stuck
        if "Frame it. Six lines" in task:
            return "I am not going to do that."
        if "First line POINTS:" in task:
            return "I will say it plainly tonight. This one is worth arguing about, and I am glad to be the person who starts it off here."
        return reply_for(body)

    monkeypatch.setattr(fake_ollama, "reply_for", stuck)
    _, events = await run(client, format="quickfire", rigor="fast")
    assert events[-1]["type"] == "done" and of(events, "brief")[0]["motion"] == "We should have a four-day week"


async def test_models_are_listed_and_checked(client):
    health = (await client.get("/api/health")).json()
    assert health["ready"] and health["default"] == "ollama_chat/gemma3:4b" and health["slow"]
    reply = await client.post("/api/debates", json={"topic": "A fair motion", "model": "ollama_chat/none"})
    assert reply.status_code == 422


async def test_a_sentence_for_the_wrong_side_is_never_said(client):
    fake_ollama.state["wrong_vote"] = True
    try:
        _, events = await run(client, format="oxford", rigor="fast")
    finally:
        fake_ollama.state["wrong_vote"] = False
    closing = next(e for e in of(events, "turn_end") if e["side"] == "pro" and e["kind"] == "closing")
    assert "AGAINST" not in closing["text"] and "vote FOR" in closing["text"]


async def test_speech_starts_before_it_is_finished_and_matches_the_record(client):
    _, events = await run(client, format="quickfire", rigor="fast")
    for turn in of(events, "turn_end"):
        said = "".join(e["text"] for e in of(events, "say") if e["id"] == turn["id"])
        assert said == turn["text"]
        assert sum(e["id"] == turn["id"] for e in of(events, "say")) >= 2


async def test_a_local_model_reads_one_conversation_from_start_to_finish(client):
    """Any other prompt makes Ollama read the whole debate again, which is what made judging slow."""
    _, events = await run(client, format="oxford")
    kinds = [e["type"] for e in events]
    assert kinds.index("verdict") < kinds.index("farewell") < kinds.index("analysis")
    talk = [c for c in fake_ollama.seen if "published decision" not in c["messages"][0]["content"]]
    assert len({json.dumps(c["messages"][:-1]) for c in talk}) == 1, "everybody must share one prefix"
    cards = [c for c in fake_ollama.seen if "The debate is over" in c["messages"][-1]["content"]]
    assert len(cards) == 2, "one short scorecard for each reading order"
    assert all(b["order_sensitive"] is False for b in of(events, "ballot"))


async def test_a_slow_computer_gets_a_short_way_to_the_verdict(client, slow_computer):
    _, events = await run(client, format="quickfire")
    last_word = max(i for i, c in enumerate(fake_ollama.seen) if "First line HOLES:" in c["messages"][-1]["content"].split("Said so far:")[-1])
    assert len(fake_ollama.seen) - 1 - last_word == 3, "two scorecards and one goodbye"
    assert not of(events, "reaction")
    analysis = of(events, "analysis")[0]
    assert analysis["summary"] == "Staffing was never fully met." and analysis["fallacies"] is None
    assert of(events, "farewell")[0]["con"].startswith("And you nearly")


async def test_sources_are_compared_without_a_model(client):
    _, events = await run(client, format="quickfire", rigor="fast")
    claims = [c for e in of(events, "check") for c in e["claims"]]
    assert [c["evidence_id"] for c in claims if c["status"] == "supported"] == ["E1", "E2"]


async def test_warming_up_loads_the_shared_prefix(client):
    assert (await client.post("/api/warm", json={})).json() == {"warming": True}
    await asyncio.gather(*main.warming)
    assert fake_ollama.seen[-1]["options"]["num_predict"] == 1


async def test_a_person_can_argue_one_side(client):
    speech = "Hospitals cannot close for a day and small shops cannot afford the cover, so I oppose this."
    _, events = await run(client, on_wait=lambda e: speech, format="quickfire", human="con")
    mine = [e for e in of(events, "turn_end") if e["human"]]
    assert len(mine) == 2 and all(e["side"] == "con" and e["text"] == speech for e in mine)


async def test_the_audience_question_is_yours_or_the_moderators(client):
    _, asked = await run(client, on_wait=lambda e: "What about farms?", format="oxford", rigor="fast")
    _, skipped = await run(client, format="oxford", rigor="fast")
    question = lambda ev: next(e for e in of(ev, "turn_end") if e["kind"] == "floor")
    assert question(asked)["text"] == "What about farms?" and question(asked)["human"]
    assert question(skipped)["text"].startswith("Who pays") and not question(skipped)["human"]


async def test_debates_are_saved_replayed_voted_on_and_deleted(client):
    debate_id, _ = await run(client, format="quickfire", rigor="fast")
    saved = (await client.get(f"/api/debates/{debate_id}")).json()
    assert saved["live"] is False and saved["events"][-1]["type"] == "done"
    assert not any(e["type"] == "delta" for e in saved["events"])
    votes = await client.post(f"/api/debates/{debate_id}/votes", json={"when": "after", "side": "con"})
    assert votes.json() == {"after": "con"}
    assert (await client.get("/api/debates")).json()[0]["votes"] == {"after": "con"}
    assert (await client.delete(f"/api/debates/{debate_id}")).json() == {"deleted": True}
    assert (await client.get(f"/api/debates/{debate_id}")).status_code == 404


async def test_stopping_frees_the_slot(client):
    reply = await client.post("/api/debates", json={"topic": "A motion to be stopped", "human": "pro"})
    debate = main.live[reply.json()["id"]]
    async for _, event in debate.follow():
        if event["type"] == "await_human":
            await client.delete(f"/api/debates/{debate.id}")
    assert debate.status == "stopped" and debate.events[-1]["type"] == "error"


async def test_two_people_speak_react_and_part(client):
    _, events = await run(client, format="quickfire", pro_person="tara", con_person="vikram")
    assert [of(events, "setup")[0]["people"][s]["name"] for s in ("pro", "con")] == ["Tara", "Vikram"]
    reactions = of(events, "reaction")
    assert [r["side"] for r in reactions] == ["con", "pro", "con", "pro"]
    assert of(events, "farewell")[0]["con"].startswith("And you nearly")
    system = next(c["messages"][-1]["content"] for c in fake_ollama.seen if "is FOR: believes that" in c["messages"][-1]["content"])
    assert "TARA is FOR" in system and "VIKRAM is AGAINST" in system


async def test_judges_never_see_names(client, hosted):
    speech = "Tara, that is a lovely story, but Tara Nair has not said who pays for any of it."
    _, events = await run(client, on_wait=lambda e: speech, format="quickfire", pro_person="tara", human="con", your_name="Rohan 7<b>")
    assert of(events, "setup")[0]["people"]["con"]["name"] == "Rohan b"
    judged = [c["messages"][-1]["content"] for c in fake_ollama.seen if "You are a debate judge" in c["messages"][0]["content"]]
    assert judged and not any("Tara" in text or "Rohan" in text for text in judged)
    assert "Tara let it go" in of(events, "ballot")[0]["reason"]
    assert not any(r["side"] == "con" for r in of(events, "reaction"))


async def test_the_cast_and_the_voice_route(client, monkeypatch):
    same = {"topic": "A fair motion", "pro_person": "tara", "con_person": "tara"}
    assert (await client.post("/api/debates", json=same)).status_code == 422
    monkeypatch.setattr(main.voice, "available", lambda: True)
    monkeypatch.setattr(main.voice, "say", lambda person, text: f"{person}:{text}".encode())
    reply = await client.post("/api/voice", json={"person": "meera", "text": "Hello."})
    assert reply.content == b"meera:Hello." and reply.headers["content-type"] == "audio/wav"
    assert (await client.post("/api/voice", json={"person": "nobody", "text": "Hi"})).status_code == 404


async def test_bad_input_is_refused(client):
    assert (await client.post("/api/debates", json={"topic": "   a   "})).status_code == 422
    assert (await client.post("/api/debates", json={"topic": "A fair motion", "format": "nope"})).status_code == 422


async def test_missing_model_server_is_explained(client, monkeypatch):
    from backend.agents import runtime
    from dataclasses import replace

    monkeypatch.setattr(runtime, "settings", replace(runtime.settings, ollama_host="http://127.0.0.1:9"))
    _, events = await run(client, format="quickfire")
    error = of(events, "error")[0]
    assert "not reachable" in error["message"] and "Ollama" in error["hint"]


async def test_wikipedia_client_builds_numbered_passages(monkeypatch):
    from backend.research import wikipedia

    article = "Trials of a shorter working week kept output level in most firms. " * 9

    def handler(request):
        if request.url.params.get("list") == "search":
            return httpx.Response(200, json={"query": {"search": [{"title": "Four-day week"}]}})
        return httpx.Response(200, json={"query": {"pages": {"1": {"title": "Four-day week", "extract": article}}}})

    real = httpx.AsyncClient
    monkeypatch.setattr(wikipedia.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(handler), **k))
    items = await wikipedia.gather_evidence(["shorter working week", ""])
    assert items[0]["id"] == "E1" and items[0]["url"].endswith("/wiki/Four-day_week")




async def test_a_statement_is_argued_word_for_word(client):
    _, events = await run(client, topic="A college degree is no longer worth it", format="quickfire", rigor="fast")
    assert of(events, "brief")[0]["motion"] == "A college degree is no longer worth it"


async def test_goodbyes_lose_their_narration(client, monkeypatch, slow_computer):
    reply_for = fake_ollama.reply_for

    def novel(body):
        if "one per label:\nWHY" in body["messages"][-1]["content"]:
            return "WHY: It was close.\nISSUE: Cost\nArjun: \u201cYou had me on the rota,\u201d he said, smiling.\nMeera: You nearly won it, she replied, a touch of steel in her voice."
        return reply_for(body)

    monkeypatch.setattr(fake_ollama, "reply_for", novel)
    _, events = await run(client, format="quickfire")
    farewell = of(events, "farewell")[0]
    assert (farewell["pro"], farewell["con"]) == ("You had me on the rota.", "You nearly won it.")


async def test_a_speech_never_ends_in_half_a_sentence(client, monkeypatch):
    reply_for = fake_ollama.reply_for

    def cut_off(body):
        text = reply_for(body)
        return text + "\n\nIt's a" if "First line DECISION:" in body["messages"][-1]["content"].split("Said so far:")[-1] else text

    monkeypatch.setattr(fake_ollama, "reply_for", cut_off)
    _, events = await run(client, format="oxford", rigor="fast")
    assert all(e["text"].endswith("rota.") for e in of(events, "turn_end") if e["kind"] == "answer")


def test_articles_off_the_subject_are_dropped():
    from backend.research.wikipedia import on_subject

    asked = ["A college degree is no longer worth it", "Student debt", "Vocational education"]
    assert on_subject(["Mate choice in humans", "Student debt", "Higher education"], asked) == ["Student debt", "Higher education"]
    assert on_subject(["Cyberbullying"], ["Phones"]) == ["Cyberbullying"], "something is better than nothing"
