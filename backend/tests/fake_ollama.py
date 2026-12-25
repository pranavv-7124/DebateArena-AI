"""A stand-in for Ollama that speaks its real HTTP protocol.

It lets the whole pipeline (ADK, the Ollama connector, streaming, JSON output) run in tests
and in interface work without downloading a model. It is not a language model:
every line it returns is scripted below.

Run it on its own:  python -m uvicorn backend.tests.fake_ollama:app --port 11434
"""

import asyncio
import json
import os
import re

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()


class Stuck(Exception):
    """What Ollama reports when a model repeats itself without end."""


seen: list[dict] = []
state = {"wrong_vote": False}
DELAY = float(os.getenv("FAKE_DELAY", "0"))

CASES = {
    "FOR": [
        ("Tired people make worse decisions than rested ones do.", "E1", "Rested people make fewer mistakes, and one trial kept output level [E1]. A nurse on her fifth day misreads the label. Give her the day and she reads it."),
        ("Friday afternoon is already a day off with emails.", "none", "Walk into any office at four on a Friday. Half the chairs are empty and the rest are shopping for shoes. You are paying for that already."),
        ("Families need one weekday when things are open.", "none", "Try seeing a dentist on a Sunday. The school, the bank and the clinic all shut when you are free. One weekday changes that for everybody."),
    ],
    "AGAINST": [
        ("A hospital ward cannot close because it is Friday.", "E2", "Nursing cover depends on hours worked [E2]. Take a day away and somebody else stands at that bed. She is not a volunteer, she is another salary."),
        ("Small shops pay for a day that earns nothing.", "none", "Say you run a shop with two staff. One is off every Friday now. You close, or you hire, and both of those cost you the rent. Fully 87 percent of shops would fold."),
        ("The firms in those trials wanted it to work.", "none", "Companies that sign up for a trial are the ones it already suits. Ask the bakery that said no. Nobody ran a study on the bakery."),
    ],
}


def speaker_reply(task: str) -> str:
    if "Before anyone speaks, frame it" in task:
        return ("MOTION: The four-day work week should be the default\nPRO MUST SHOW: that it works as the normal week\n"
                "CON MUST SHOW: that it fails too many workplaces\nQUESTION: Do trial gains carry over to everybody?\n"
                "SEARCH PRO: Four-day workweek; Occupational burnout\nSEARCH CON: Nursing shortage; Working time")
    side = "FOR" if re.search(r", for the motion|vote FOR|should pass", task.split("Said so far:")[-1][-900:]) else "AGAINST"
    if "First line MOOD:" in task:
        return "MOOD: amused\nOh, that is a brave thing to say."
    if "Leaving the stage" in task:
        names = re.findall(r"^(.+): \.\.\.$", task, flags=re.M)
        return f"{names[0]}: You got me on the hospitals.\n{names[1]}: And you nearly had me on the fifth day."
    if "First line POINT:" in task:
        covered = task.split("Already covered")[-1] if "Already covered" in task else ""
        claim, _, words = next(c for c in CASES[side] if c[0].rstrip(".") not in covered)
        return f"POINT: {claim}\n{words}"
    if "First line HOLE:" in task:
        return ("HOLE: Someone is missing from that sum\nYou have counted the hours and left out the person working them. "
                "Look at who covers the gap when it opens. That is where this breaks, and it is why I cannot follow you there.")
    if "First line DECISION:" in task:
        return ("DECISION: Pay for cover out of the savings\nI would pay for the extra shift from what the change saves, and publish the bill every year. "
                "Some managers will hate that. They can explain why to the people on the rota.")
    if "closes: the last words" in task:
        wrong = " Vote AGAINST it, whatever you do." if state["wrong_vote"] and side == "FOR" else ""
        return ("We started with a question about who pays and we are ending on it. You heard the answer from the ward and from the shop."
                f"{wrong} I am asking you to vote {side} this motion, tonight, with that person in mind.")
    if "one question about it" in task:
        return "So who stands at the bed on the fifth day, and who pays her?"
    if task == "Ready?":
        return "Yes"
    raise AssertionError(task[-300:])


def reply_for(body: dict) -> str:
    system = body["messages"][0]["content"]
    user = body["messages"][-1]["content"]
    if "You write what two people say" in system:
        return speaker_reply(user)
    if "fact-checker" in system:
        first = next((s for s in ("Rested people make fewer mistakes, and one trial kept output level", "Nursing cover depends on hours worked") if s in user), "")
        return json.dumps({"claims": [
            {"quote": first or "nothing like this was said here", "status": "supported", "evidence_id": "E1", "note": "The source reports level output."},
            {"quote": "This sentence was never spoken by anybody at all", "status": "contradicted", "evidence_id": "E1", "note": ""},
        ]})
    if "You are a debate judge" in system:
        # Always leans to whoever is printed first, like a real position bias, with CON slightly ahead.
        pro_first = '"first" is PRO' in user
        pro, con = (7, 7) if pro_first else (6, 8)
        side = lambda n: {"reasoning": n, "evidence": n, "rebuttal": n, "clarity": 7}
        first, second = (pro, con) if pro_first else (con, pro)
        return "```json\n" + json.dumps({"reason": "The first side met the staffing point head on, and PRO let it go.", "first": side(first), "second": side(second)}) + "\n```"
    if "published decision" in system:
        return json.dumps({
            "summary": "CON won because staffing was never fully met.", "decisive_issue": "Whether services can compress time",
            "strongest_pro": "Half the chairs are empty and the rest are shopping for shoes.",
            "strongest_con": "She is not a volunteer, she is another salary.",
            "weakest_pro": "An invented sentence nobody said in the debate.", "weakest_con": "You close, or you hire, and both of those cost you the rent.",
            "fallacies": [
                {"side": "con", "name": "Hasty generalisation", "quote": "You close, or you hire, and both of those cost you the rent.", "why": "No comparison was given."},
                {"side": "pro", "name": "Straw man", "quote": "Totally made up words here for testing", "why": ""},
            ],
            "common_ground": "Rest matters.", "advice_pro": "Name the sectors.", "advice_con": "Cost it.",
        })
    if "audience member" in system:
        return "Who pays for the extra cover?"
    raise AssertionError(system[:200])


@app.get("/api/ps")
async def loaded():
    return {"models": [{"name": "gemma3:4b", "size_vram": 0}]}


@app.get("/api/tags")
async def tags():
    return {"models": [{"name": "gemma3:4b"}]}


@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    seen.append(body)
    try:
        text = reply_for(body)
    except Stuck:
        error = {"error": "prediction aborted, token repeat limit reached"}
        return StreamingResponse(iter([json.dumps(error) + "\n"])) if body.get("stream") else error
    if not body.get("stream"):
        await asyncio.sleep(DELAY * 10)
        return {"model": body["model"], "message": {"role": "assistant", "content": text}, "done": True,
                "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}

    async def feed():
        await asyncio.sleep(DELAY * 15)  # reading the prompt
        for word in text.split(" "):
            await asyncio.sleep(DELAY)
            yield json.dumps({"model": body["model"], "message": {"role": "assistant", "content": word + " "}, "done": False}) + "\n"
        yield json.dumps({"model": body["model"], "message": {"role": "assistant", "content": ""}, "done": True,
                          "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}) + "\n"

    return StreamingResponse(feed(), media_type="application/x-ndjson")


@app.post("/api/show")
async def show():
    return {"template": "", "capabilities": ["completion"], "model_info": {}}
