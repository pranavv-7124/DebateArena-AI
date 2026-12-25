"""Builds the sample debate shown when no model is running.

The speeches and ballots below are written by hand, and every source is real.
They go through the normal engine, so the flow sheet, citation checks,
deductions and verdict are computed exactly as in a live debate.

    python -m backend.samples.build
"""

import asyncio
import json

from backend.config import ROOT
from backend.debate.engine import Debate
from backend.schemas import (
    Analysis, Ballot, Brief, DebateRequest, FactCheck, Farewell, Reaction, StanceCheck,
)

OUT = ROOT / "frontend" / "src" / "data" / "sample.json"
ITS = "https://en.wikipedia.org/wiki/Intelligent_tutoring_system"

EVIDENCE = [
    ("Global teacher shortage (UN News)", "https://news.un.org/en/story/2024/02/1147067",
     "UNESCO projects a shortfall of 44 million teachers by 2030. Sub-Saharan Africa is hit hardest and needs about 15 million of them."),
    ("Intelligent tutoring system", ITS,
     "A 2015 review of 50 controlled evaluations put the median gain from tutoring software at 0.66 standard deviations over ordinary teaching. Gains were smaller on standardised tests."),
    ("Intelligent tutoring system", ITS,
     "A 2011 overview by VanLehn found no significant difference between step-based tutoring software and expert human tutors working one to one."),
    ("Intelligent tutoring system", ITS,
     "Surveys put development effort at around 300 hours for each hour of instruction. Human tutors remain better at reading tone and emotion, and pupils can game software hints without learning."),
    ("Learning during the pandemic (University of Oxford)", "https://www.ox.ac.uk/news/2023-01-30-more-one-third-years-learning-lost-pandemic-study",
     "Pooling 42 studies from 15 countries, researchers estimated that pupils lost about 35% of a normal school year of learning during the pandemic, with poorer children worst affected."),
    ("Hallucination (artificial intelligence)", "https://en.wikipedia.org/wiki/Hallucination_(artificial_intelligence)",
     "In one analysis of 115 references written by GPT-3.5, 47% were invented and only 7% were fully correct."),
    ("Bloom's 2 sigma problem", "https://en.wikipedia.org/wiki/Bloom%27s_2_sigma_problem",
     "Bloom reported that the average pupil with a personal tutor outperformed 98% of a conventional class. He judged personal tutoring too costly for most societies."),
]

SPEECHES = {
    ("constructive", "pro"): """## Millions of pupils have no teacher
Look, I love teachers. My mother was one. But let's be honest about what we're choosing between. It isn't a robot or a brilliant teacher. By 2030 the world will be short of 44 million teachers [E1]. Forty-four million! For a child in a class with nobody at the front, a patient tutor that never runs out is the only offer on the table.

## Personal tutoring finally scales
And here's what gets me excited. We've known for decades that one-to-one tutoring transforms results, and that nobody can afford it [E7]. Software just deletes that cost. Across 50 controlled evaluations it already beats ordinary teaching by a wide margin [E2]. That isn't a demo. That's a track record.

## Software treats every pupil alike
One more thing, Meera. A tired teacher marks the thirtieth essay differently from the first. You know it, I know it. A tutor that is just as fair at midnight as it was at nine in the morning gives the quiet kid at the back the same shot as the loud one at the front.""",
    ("constructive", "con"): """## School is more than instruction
That was lovely, Arjun. Now come and stand in my corridor at eight in the morning. The motion says replace, so your software has to do all of it. It has to notice the girl who has stopped eating lunch. It has to break up a fight, and talk a boy out of dropping out. Even the research on your tutors says people read tone and emotion better [E4].

## We have already run this experiment
And we've tried sending the adults away. In the pandemic, children everywhere were sent home to learn from screens. They lost about 35% of a school year, and the poorest lost most [E5]. That is what happens when the adult leaves the room.

## Pupils cannot spot a confident error
Then there's the small matter of being wrong. A learner is the last person who can tell. In one analysis, 47% of references written by a chatbot were invented [E6]. If a teacher of mine guessed that often, we'd be having a very short meeting.""",
    ("rebuttal", "pro"): """## C2: Emergency closure is not a trial of AI
Okay, the corridor line was good. I felt that. But the pandemic? Come on. That wasn't AI teaching anyone. That was a frozen video call and a frightened family sharing one phone. The 35% loss [E5] tells you what chaos does. It tells you nothing about a tutor that adapts to every answer.

## C3: Tutors are not open-ended chatbots
And those invented references came from a general chatbot asked to write citations. Nobody is putting that in front of a ten-year-old. Tutoring software works step by step through known material, and it outperforms human tutors in every study [E3].

So here's my problem, Meera. You've described a bad emergency and the wrong tool. The empty classrooms are still empty. Who is teaching those children on Monday?""",
    ("rebuttal", "con"): """## P1: A shortage is a reason to hire
Who's teaching them on Monday? Fair question. So hire someone! If the chair is empty, you aren't replacing anybody, you're filling it, and I'd shake your hand for that. But that isn't what you came here to defend. This motion takes out the teachers we do have.

## P2: The evidence is about helping teachers
Your fifty evaluations are good ones. I've no quarrel with them. But they compared software with ordinary lessons [E2], inside schools full of adults. They do not show a school running without its staff, and the same source says gains shrink on standardised tests.

You've built a very good tool, Arjun. I'd buy it. What you still haven't told me is who notices the girl who stopped eating lunch. I asked you that first. I'm still waiting.""",
    ("answer", "pro"): """Honestly? Yes, for the subjects where the software is already good. And I'd want adults there to keep her safe. But look, supervising a room is a different job from teaching, and it's a much easier one to staff.""",
    ("answer", "con"): """No. And did you hear what he just said? He wants an adult in the room. Once you need adults who know the children, comfort them and keep them working, you have hired teachers again and changed the job title.""",
    ("closing", "con"): """It really came down to one word tonight. Replace.

Arjun showed us that software can teach a skill, and teach it well. I believe him. Then somebody asked about his own child, and the very first thing he did was put a grown-up back in the room. So would I.

A child who is hungry, or bullied, or about to give up doesn't need a better explanation of fractions. She needs someone who knows her name. Give my teachers the best tools ever made. Just don't take the teachers.""",
    ("closing", "pro"): """Meera keeps describing a wonderful person at the front of the class. I want that person too. But for millions of children she doesn't exist, and she isn't coming by 2030.

Software already matches expert tutors one to one [E3]. So keep adults for safety, for care, for lunch. And let the teaching be done by something that never leaves, never gets tired, and turns up in every village. I'd rather give a child that than another promise.""",
}
QUESTION = "Would you accept this for your own child? And who would be in the room with her?"

REACTIONS = {
    "Look, I love teachers": ("amused", "Oh, he's rehearsed that one."),
    "That was lovely, Arjun": ("impressed", "Okay. That corridor thing was good."),
    "Okay, the corridor line": ("annoyed", "In every study? Every single one?"),
    "Who's teaching them on Monday": ("worried", "Right. The lunch girl. I heard you."),
}
FAREWELL = {
    "pro": "The girl who stopped eating lunch. I had no answer for that, and I'm going to be thinking about it all week.",
    "con": "Good. Now send me that software, Arjun. My maths teachers would love it, and they'll still be there to use it.",
}

CHECKS = {
    "Look, I love teachers": [
        ("By 2030 the world will be short of 44 million teachers.", "supported", "E1", "UNESCO's projection is the same figure."),
        ("Across 50 controlled evaluations it already beats ordinary teaching by a wide margin.", "supported", "E2", "The review reports a median gain of 0.66 standard deviations."),
    ],
    "That was lovely": [
        ("They lost about 35% of a school year, and the poorest lost most.", "supported", "E5", "Matches the pooled estimate and its finding on poorer children."),
        ("In one analysis, 47% of references written by a chatbot were invented.", "supported", "E6", "Same figure, from a study of one older model."),
    ],
    "Okay, the corridor line": [
        ("Tutoring software works step by step through known material, and it outperforms human tutors in every study.", "contradicted", "E3",
         "The overview found no significant difference. It did not find that software wins."),
    ],
    "Who's teaching them on Monday": [
        ("They do not show a school running without its staff, and the same source says gains shrink on standardised tests.", "supported", "E2", "The review does report smaller gains on standardised tests."),
    ],
    "It really came down": [],
    "Meera keeps describing": [
        ("Software already matches expert tutors one to one.", "supported", "E3", "This is what the overview found."),
    ],
}

# judge: (reason, pro scores, con scores) for reading PRO first, then CON first.
BALLOTS = {
    "Logic judge": (
        "CON held PRO to the word replace. When PRO put adults back in the room during the audience question, the case became one for a very strong tool, which is not the motion.",
        [(7, 7, 6, 8), (8, 7, 8, 8)], [(6, 7, 6, 8), (8, 7, 8, 8)]),
    "Evidence judge": (
        "PRO brought the larger body of evidence and used the tutoring reviews well. One claim overstated its source, and that kept this ballot close.",
        [(7, 9, 7, 8), (7, 7, 7, 8)], [(7, 8, 7, 8), (7, 7, 7, 7)]),
    "Clash judge": (
        "CON's first point, about noticing a child in trouble, was raised in the opening and again in the rebuttal. PRO never answered it directly.",
        [(7, 7, 6, 7), (7, 7, 8, 8)], [(7, 7, 5, 7), (8, 7, 8, 8)]),
}

ANALYSIS = Analysis(
    summary="CON won by holding PRO to the exact wording of the motion. PRO showed that tutoring software teaches well and that the shortage is real, but conceded during the audience question that adults must stay. Two judges found that this gave away the word replace, while the evidence judge preferred PRO's use of research.",
    decisive_issue="Whether a school can work with no teachers in it",
    strongest_pro="For a child in a class with nobody at the front, a patient tutor that never runs out is the only offer on the table.",
    strongest_con="Once you need adults who know the children, comfort them and keep them working, you have hired teachers again and changed the job title.",
    weakest_pro="Tutoring software works step by step through known material, and it outperforms human tutors in every study.",
    weakest_con="That is what happens when the adult leaves the room.",
    fallacies=[
        {"side": "con", "name": "False cause", "quote": "That is what happens when the adult leaves the room.",
         "why": "The learning loss also came from illness, stress and sudden closure, so the missing adult cannot carry all of it."},
        {"side": "pro", "name": "Hasty generalisation", "quote": "Tutoring software works step by step through known material, and it outperforms human tutors in every study.",
         "why": "One overview is stretched to cover every study, and it does not say that."},
    ],
    common_ground="Both sides accept that tutoring software teaches some skills well.",
    advice_pro="Answer the welfare point in your first rebuttal, before the audience has to raise it.",
    advice_con="Separate the effect of missing teachers from the effect of a pandemic before relying on that figure.",
)


class ScriptedRuntime:
    async def stream(self, name, system, prompt, **_):
        if name == "audience":
            yield QUESTION
            return
        side, kind = name.split("_", 1)
        yield SPEECHES[(kind, side)]

    async def structured(self, name, system, prompt, schema, **_):
        if schema is Brief:
            return Brief(
                motion="AI should replace human teachers",
                context="Tutoring software keeps improving while many countries cannot find enough teachers. Critics answer that teaching is only part of what a teacher does.",
                definitions=["Replace: AI does the teaching job in place of a person, rather than assisting one",
                             "Teacher: the adult responsible for a class in primary or secondary school"],
                pro_burden="Show that pupils would be better off taught by AI than by people.",
                con_burden="Show that something essential is lost when the teacher goes.",
                key_question="Can a school do its job with no teachers in it?",
                pro_queries=["tutoring software"], con_queries=["learning loss"],
            )
        if schema is StanceCheck:
            return StanceCheck(stance="for" if "SPEECH:\n" + SPEECHES[("constructive", "pro")][:20] in prompt
                               or any(SPEECHES[(k, "pro")] in prompt for k in ("rebuttal", "closing")) else "against")
        if schema is FactCheck:
            found = next(v for k, v in CHECKS.items() if k in prompt)
            return FactCheck(claims=[dict(quote=q, status=s, evidence_id=e, note=n) for q, s, e, n in found])
        if schema is Reaction:
            mood, line = next(v for k, v in REACTIONS.items() if k in prompt)
            return Reaction(mood=mood, line=line)
        if schema is Farewell:
            return Farewell(**FAREWELL)
        if schema is Ballot:
            reason, forward, backward = BALLOTS[name]
            pro_first = '"first" is PRO' in prompt
            pro, con = forward if pro_first else backward
            keys = ("reasoning", "evidence", "rebuttal", "clarity")
            first, second = (pro, con) if pro_first else (con, pro)
            return Ballot(reason=reason, first=dict(zip(keys, first)), second=dict(zip(keys, second)))
        return ANALYSIS


async def main() -> None:
    async def research(_queries):
        return [{"id": f"E{i}", "title": t, "url": u, "text": x} for i, (t, u, x) in enumerate(EVIDENCE, 1)]

    from backend.config import settings
    object.__setattr__(settings, "floor_question_seconds", 0.01)
    debate = Debate(DebateRequest(topic="Should AI replace teachers?", format="oxford"), ScriptedRuntime(), research)
    debate.id = "sample"
    await debate.run()
    log = debate.log()
    assert debate.status == "done", log[-1]
    for event in log:
        if event["type"] == "setup":
            event["model"] = "hand-written sample"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    v = debate.verdict
    print(v["winner"], v["votes"], v["score"], v["confidence"], v["penalties"])
    print({t["id"]: t["status"] for t in debate.flow.threads})
    print([e["floor"] for e in log if "floor" in e])
    print([e["quote"] for x in log if x["type"] == "check" for e in x["claims"]].__len__(), "claims;", [u for x in log for u in x.get("unsourced", [])])


if __name__ == "__main__":
    asyncio.run(main())
