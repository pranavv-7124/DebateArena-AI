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
from backend.schemas import Analysis, Ballot, Brief, DebateRequest, FactCheck, StanceCheck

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
The choice is not between a machine and a wonderful teacher. By 2030 the world will be short of 44 million teachers [E1]. For a child in a class with nobody at the front, a patient tutor that never runs out is the only offer on the table.

## Personal tutoring finally scales
We have known for decades that one-to-one tutoring transforms results, and that no country can pay for it [E7]. Software removes the cost barrier. Across 50 controlled evaluations it already beats ordinary teaching by a wide margin [E2].

## Software treats every pupil alike
A tired teacher marks the last essay differently from the first. A tutor that applies the same standard at midnight as at nine in the morning gives the quiet pupil at the back the same attention as the confident one at the front.""",
    ("constructive", "con"): """## School is more than instruction
The motion says replace, so it must cover everything a teacher does. A teacher notices the pupil who has stopped eating lunch, breaks up a fight and persuades a teenager to try again. Even the literature on tutoring software concedes that people read tone and emotion better [E4].

## We have already run this experiment
In the pandemic, children across the world were sent home to learn through screens. They lost about 35% of a school year, and the poorest lost most [E5]. That is what happens when the adult leaves the room.

## Pupils cannot spot a confident error
A learner is the person least able to notice a wrong answer. In one analysis, 47% of references written by a chatbot were invented [E6]. A teacher who guessed that often would not keep the job.""",
    ("rebuttal", "pro"): """## C2: Emergency closure is not a trial of AI
My opponent says the pandemic tested this. It tested sudden closure, video calls and frightened families. Nobody had a tutor that adapts to each answer, so the 35% loss [E5] measures disruption rather than software.

## C3: Tutors are not open-ended chatbots
They point to invented references. Those came from a general chatbot asked to write citations. Tutoring software works step by step through known material, and it outperforms human tutors in every study [E3].

Our case stands because the strongest objections describe a bad emergency and the wrong tool. The shortage is still there, and nobody on the other side has told those pupils who will teach them.""",
    ("rebuttal", "con"): """## P1: A shortage is a reason to hire
They say there is no teacher to replace. Then replacement is the wrong word. Filling an empty post is a different motion, and I would happily support it. The motion before us removes the teachers we do have.

## P2: The evidence is about helping teachers
Those evaluations compared software with ordinary lessons [E2], inside schools with adults in the building. They show a strong tool. They do not show a school running without its staff, and the same source says gains shrink on standardised tests.

Our case stands because nobody has explained who notices the child in trouble. That was my first point, and it has had no reply.""",
    ("answer", "pro"): """Yes, I would accept it for my own child in the subjects where software already does well, and I would want adults on site for safety. Supervising a room is a different job from teaching, and it is far easier to staff.""",
    ("answer", "con"): """No, and the answer you just heard shows why. Once you need adults on site who know the children, comfort them and keep them working, you have hired teachers again and changed the job title.""",
    ("closing", "con"): """This debate turned on one word: replace. The other side proved that software can teach a skill well, and I accept that. They were then asked about their own child and put an adult back in the room.

A school without teachers has to answer for the pupil who is hungry, bullied or about to give up. Nobody on that side has said how. Give teachers the best tools ever built, and vote against removing them.""",
    ("closing", "pro"): """The question is who gets taught. My opponent describes a caring expert in every classroom. For millions of children that person does not exist and will not arrive by 2030.

Software already matches expert tutors one to one [E3]. Keep adults for safety and care, and let the teaching itself be done by something that never leaves, never tires and reaches every village. That is what this motion offers.""",
}
QUESTION = "Would you accept this for your own child, and who would be in the room?"

CHECKS = {
    "Millions of pupils": [
        ("By 2030 the world will be short of 44 million teachers.", "supported", "E1", "UNESCO's projection is the same figure."),
        ("Across 50 controlled evaluations it already beats ordinary teaching by a wide margin.", "supported", "E2", "The review reports a median gain of 0.66 standard deviations."),
    ],
    "School is more than": [
        ("They lost about 35% of a school year, and the poorest lost most.", "supported", "E5", "Matches the pooled estimate and its finding on poorer children."),
        ("In one analysis, 47% of references written by a chatbot were invented.", "supported", "E6", "Same figure, from a study of one older model."),
    ],
    "Emergency closure": [
        ("Tutoring software works step by step through known material, and it outperforms human tutors in every study.", "contradicted", "E3",
         "The overview found no significant difference. It did not find that software wins."),
    ],
    "A shortage is a reason": [
        ("They do not show a school running without its staff, and the same source says gains shrink on standardised tests.", "supported", "E2", "The review does report smaller gains on standardised tests."),
    ],
    "This debate turned": [],
    "The question is who": [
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
    strongest_con="Once you need adults on site who know the children, comfort them and keep them working, you have hired teachers again and changed the job title.",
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
