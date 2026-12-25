"""A stand-in for Ollama that speaks its real HTTP protocol.

It lets the whole pipeline (ADK, the Ollama connector, streaming, JSON output) run in tests
and in interface work without downloading a model. It is not a language model:
every line it returns is scripted below.

Run it on its own:  python -m uvicorn backend.tests.fake_ollama:app --port 11434
"""

import asyncio
import json
import os

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()


class Stuck(Exception):
    """What Ollama reports when a model repeats itself without end."""


seen: list[dict] = []
state = {"drift_once": False}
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
    side = "AGAINST" if "voting AGAINST" in task or "vote AGAINST" in task or "should fail" in task else "FOR"
    if "prepares three" in task:
        side = "AGAINST" if "reasons to vote AGAINST" in task else "FOR"
        return json.dumps({"points": [{"claim": c, "why": "Because that is how the week works.", "source": s, "person": "A person at work."} for c, s, _ in CASES[side]]})
    if "Point to make:" in task:
        return next(words for cases in CASES.values() for claim, _, words in cases if claim.rstrip(".") in task.split("Point to make:")[1])
    if "First line HOLE:" in task:
        return ("HOLE: Someone is missing from that sum\nYou have counted the hours and left out the person working them. "
                "Look at who covers the gap when it opens. That is where this breaks, and it is why I cannot follow you there.")
    if "First line DECISION:" in task:
        return ("DECISION: Pay for cover out of the savings\nI would pay for the extra shift from what the change saves, and publish the bill every year. "
                "Some managers will hate that. They can explain why to the people on the rota.")
    if "closes: the last words" in task:
        return ("We started with a question about who pays and we are ending on it. You heard the answer from the ward and from the shop. "
                f"I am asking you to vote {side} this motion, tonight, with that person in mind.")
    if "one question about it" in task:
        return "So who stands at the bed on the fifth day, and who pays her?"
    raise AssertionError(task[-300:])


def reply_for(body: dict) -> str:
    system = body["messages"][0]["content"]
    user = body["messages"][-1]["content"]
    if "You write what two people say" in system:
        return speaker_reply(user)
    if "neutral moderator" in system:
        return json.dumps({
            "motion": "The four-day work week should be the default",
            "context": "Trials look promising. Critics doubt they apply to every sector.",
            "definitions": ["Default: the normal contract unless both sides agree otherwise"],
            "pro_burden": "Show that a shorter week works as the normal arrangement.",
            "con_burden": "Show that it fails or harms too many workplaces.",
            "key_question": "Do gains in trials carry over to the whole economy?",
            "pro_queries": ["four-day week trial"], "con_queries": ["labour shortage nursing"],
        })
    if "classify which side" in system:
        if state["drift_once"]:
            state["drift_once"] = False
            return '{"stance": "unclear"}'
        speech = user.split("SPEECH:")[1]
        against = "vote AGAINST" in speech or any(words[:40] in speech for *_, words in CASES["AGAINST"])
        return json.dumps({"stance": "against" if against else "for"})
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
            "weakest_pro": "An invented sentence nobody said in the debate.", "weakest_con": "Nobody ran a study on the bakery.",
            "fallacies": [
                {"side": "con", "name": "Hasty generalisation", "quote": "Nobody ran a study on the bakery.", "why": "No comparison was given."},
                {"side": "pro", "name": "Straw man", "quote": "Totally made up words here for testing", "why": ""},
            ],
            "common_ground": "Rest matters.", "advice_pro": "Name the sectors.", "advice_con": "Cost it.",
        })
    if "slips out of you" in system:
        return '{"mood": "amused", "line": "Oh, that is a brave thing to say."}'
    if "turn to each other before leaving" in system:
        return json.dumps({"pro": "You got me on the hospitals.", "con": "And you nearly had me on the fifth day."})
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
        return {"error": "prediction aborted, token repeat limit reached"}
    if not body.get("stream"):
        await asyncio.sleep(DELAY * 10)
        return {"model": body["model"], "message": {"role": "assistant", "content": text}, "done": True,
                "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}

    async def feed():
        for word in text.split(" "):
            await asyncio.sleep(DELAY)
            yield json.dumps({"model": body["model"], "message": {"role": "assistant", "content": word + " "}, "done": False}) + "\n"
        yield json.dumps({"model": body["model"], "message": {"role": "assistant", "content": ""}, "done": True,
                          "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}) + "\n"

    return StreamingResponse(feed(), media_type="application/x-ndjson")


@app.post("/api/show")
async def show():
    return {"template": "", "capabilities": ["completion"], "model_info": {}}
