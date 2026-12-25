"""A stand-in for Ollama that speaks its real HTTP protocol.

It lets the whole pipeline (ADK, LiteLLM, streaming, JSON output) run in tests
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
seen: list[dict] = []
state = {"drift_once": False}
DELAY = float(os.getenv("FAKE_DELAY", "0"))

PRO = """## Shorter weeks protect rest
People who rest properly make fewer mistakes, and one trial kept output level [E1]. That matters because the motion asks for a default, not a miracle.

## Output does not track hours
Much of the fifth day goes on work that expands to fill it. Cutting the day forces teams to drop it.

## Families gain a usable day
Care and errands need daylight hours that a weekend cannot give. A default gives that to everyone, not only to those who can bargain."""

CON = """## Services cannot compress time
A nurse cannot treat five days of patients in four [E2]. A default written for offices would fail the people who keep things open.

## Costs land on small firms
A shop that loses a day of cover has to hire. That cost has no matching gain.

## Trials pick willing firms
Companies that volunteer are the ones already suited to it, so 87% success tells us little about the rest."""

REBUTTAL = """## {0}1: Defaults allow exceptions
They say time cannot be compressed. A default is a starting point, so rotas can still differ.

## {0}2: The cost argument counts one side
They count hiring but leave out turnover, which also costs money.

Our case stands because the main objection is to a rule nobody proposed."""


def reply_for(body: dict) -> str:
    system = body["messages"][0]["content"]
    user = body["messages"][-1]["content"]
    if "moderator of a formal debate" in system:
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
        return json.dumps({"stance": "against" if "Services cannot" in user or "P1:" in user.split("SPEECH:")[1] or "against it" in user else "for"})
    if "fact-checker" in system:
        first = next((s for s in ("People who rest properly make fewer mistakes, and one trial kept output level",
                                  "A nurse cannot treat five days of patients in four") if s in user), "")
        return json.dumps({"claims": [
            {"quote": first or "nothing like this was said here", "status": "supported", "evidence_id": "E1", "note": "The source reports level output."},
            {"quote": "This sentence was never spoken by anybody at all", "status": "contradicted", "evidence_id": "E1", "note": ""},
        ]})
    if "debate panel" in system:
        # Always leans to whoever is printed first, like a real position bias, with CON slightly ahead.
        pro_first = '"first" is PRO' in user
        pro, con = (7, 7) if pro_first else (6, 8)
        side = lambda n: {"reasoning": n, "evidence": n, "rebuttal": n, "clarity": 7}
        first, second = (pro, con) if pro_first else (con, pro)
        return "```json\n" + json.dumps({"reason": "The first side met the staffing point head on, and PRO let it go.", "first": side(first), "second": side(second)}) + "\n```"
    if "published decision" in system:
        return json.dumps({
            "summary": "CON won because staffing was never fully met.", "decisive_issue": "Whether services can compress time",
            "strongest_pro": "Much of the fifth day goes on work that expands to fill it.",
            "strongest_con": "A nurse cannot treat five days of patients in four.",
            "weakest_pro": "An invented sentence nobody said in the debate.", "weakest_con": "That cost has no matching gain.",
            "fallacies": [
                {"side": "con", "name": "Hasty generalisation", "quote": "That cost has no matching gain.", "why": "No comparison was given."},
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
    pro = "You argue FOR the motion" in system
    if "Ask ONE question" in user:
        return "How would a hospital staff the fifth day?"
    if "Answer the question directly" in user:
        return "By rota, as it already does at weekends. The default changes hours, not coverage."
    if "Bring no new arguments" in user:
        return "The question is whether a default can bend. It can, so the motion stands." if pro else \
            "The question is whether a default fits everyone. It does not, so vote against it."
    if "Answer the other side's strongest" in user:
        return REBUTTAL.format("C" if pro else "P")
    return PRO if pro else CON


@app.get("/api/tags")
async def tags():
    return {"models": [{"name": "gemma3:4b"}]}


@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    seen.append(body)
    text = reply_for(body)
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
