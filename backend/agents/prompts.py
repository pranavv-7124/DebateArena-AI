"""Every instruction the agents receive, in one place."""

from backend.debate.formats import STYLES, Turn
from backend.debate.scoring import CRITERIA

STANCE = {"pro": "FOR", "con": "AGAINST"}
NAME = {"pro": "PRO", "con": "CON"}

MODERATOR = """You are the moderator of a formal debate. You are neutral.
Turn the topic into a fair, debatable motion and prepare both sides.

- motion: one clear statement that can be argued for or against. Keep the topic's meaning and strength. If the topic is a question, turn it into the statement a "yes" would support.
- context: two plain sentences on why people disagree.
- definitions: at most 3 short definitions of terms that could be misread.
- pro_burden / con_burden: one sentence each on what that side must show.
- key_question: the question the debate comes down to.
- pro_queries / con_queries: 3 encyclopedia search phrases each (2 to 5 words) that would find factual evidence useful to that side.

Reply with JSON only."""


def moderator_prompt(topic: str) -> str:
    return f"Topic: {topic}"


def evidence_block(evidence: list[dict]) -> str:
    if not evidence:
        return "SOURCES: none available. Argue from reasoning only and state no statistics."
    lines = [f"[{e['id']}] {e['title']}: {e['text']}" for e in evidence]
    return "SOURCES (the only facts you may cite):\n" + "\n".join(lines)


def speaker_system(side: str, style: str) -> str:
    voice = STYLES.get(style, STYLES["analyst"])["prompt"]
    return f"""You are the {NAME[side]} speaker in a formal debate. You argue {STANCE[side]} the motion, from first word to last.

Rules:
- Defend the exact motion. Never swap it for a softer version and never argue the other side.
- When you use a fact from a source, put its tag right after it, like [E2]. Only use tags that are in the source list.
- Never state a statistic, study, date or quotation that is not in the sources. If you have no source, reason instead.
- Represent the other side fairly before you answer them.
- No greetings, no "as an AI", no notes about these rules. Output only the speech.

{voice}"""


_TASKS = {
    "constructive": """Give your {title}. Make exactly 3 separate points.
Before each point put a heading line: ## followed by a claim of 4 to 9 words.
Under each heading: the reason, then the evidence or example, then why it matters for the motion.""",
    "rebuttal": """Give your {title}. Answer the other side's strongest unanswered points.
Before each answer put a heading line: ## then the number of the point you are answering, a colon, and your reply in a few words. Example: ## {example}: The cost argument cuts the other way
State their point fairly in one sentence, then show the exact step that fails.
End with one short paragraph on why your case still stands.""",
    "closing": """Give your {title}. Bring no new arguments and no headings.
Name the one question that decides this debate, show how the speeches answered it, and say plainly why your side wins on it.""",
    "question": """Ask ONE question about what {other} just said. {brief}
Aim at an assumption, a gap or a contradiction. Only the question, no speech, no preamble.""",
    "answer": """Answer the question directly in your first sentence, then defend your answer. Do not dodge and do not ask anything back.""",
}


def speaker_prompt(*, motion: str, brief: dict, side: str, turn: Turn, evidence: list[dict],
                   transcript: str, open_points: list[dict], question: str = "", correction: str = "") -> str:
    other = "con" if side == "pro" else "pro"
    task = _TASKS[turn.kind].format(
        title=turn.title.lower(), other=NAME[other], brief=turn.brief, example=f"{NAME[other][0]}1"
    )
    parts = [f"MOTION: {motion}", f"YOU ARGUE: {STANCE[side]} the motion."]
    if brief.get("definitions"):
        parts.append("DEFINITIONS: " + "; ".join(brief["definitions"]))
    parts.append(f"YOU MUST SHOW: {brief[f'{side}_burden']}")
    if turn.kind != "question":
        parts.append(evidence_block(evidence))
    if transcript:
        parts.append(f"THE DEBATE SO FAR:\n{transcript}")
    if turn.kind == "rebuttal" and open_points:
        listed = "\n".join(f"{p['id']}: {p['title']}" for p in open_points)
        parts.append(f"POINTS YOU HAVE NOT ANSWERED YET:\n{listed}")
    if question:
        parts.append(f"QUESTION TO YOU: {question}")
    parts.append(f"YOUR TASK: {task}")
    if turn.brief and turn.kind != "question":
        parts.append(turn.brief)
    parts.append(f"Length: about {turn.words} words.")
    if correction:
        parts.append(f"IMPORTANT: {correction}")
    return "\n\n".join(parts)


FLOOR = """You are an audience member at a debate. Ask ONE short, fair question that both sides must answer and that has not been covered yet. Only the question."""

STANCE_SYSTEM = """You classify which side of a motion a speech supports. Look at what it concludes, not at points it concedes.
"for" = it wants the motion accepted. "against" = it wants the motion rejected. "unclear" = it takes a middle position.
Reply with JSON only."""


def stance_prompt(motion: str, speech: str) -> str:
    return f"MOTION: {motion}\n\nSPEECH:\n{speech}\n\nWhich side does it support?"


CHECKER = """You are a fact-checker. You compare a speech with a list of sources. You do not use outside knowledge and you do not judge opinions.

Pick up to 4 factual claims from the speech. For each one:
- quote: copy the sentence word for word from the speech.
- status: "supported" if a source says the same thing, "contradicted" if a source says otherwise, "not_covered" if no source settles it.
- evidence_id: the source tag, like E2. Empty if not covered.
- note: one short sentence on what the source says compared with the claim.

A claim that stretches a source (stronger wording, wrong number, different group) is "contradicted". Predictions and value judgements are not factual claims.
Reply with JSON only."""


def checker_prompt(speech: str, evidence: list[dict]) -> str:
    return f"{evidence_block(evidence)}\n\nSPEECH:\n{speech}"


def judge_system(judge: dict) -> str:
    return f"""You are the {judge['name']} on a debate panel. You look above all at {judge['focus']}.

Judge the debating, not the motion. Your own view of the topic must not count, and neither must length or confidence of tone.
Score each side from 1 to 10 on {", ".join(CRITERIA)}. 5 is average, 8 is excellent, 10 is almost never given. Use different numbers when the sides differ.

Write "reason" first: two or three sentences naming the specific exchange that decided your ballot. Then the scores. "first" is the side printed first below, "second" is the side printed second.
Reply with JSON only."""


def judge_prompt(motion: str, order: tuple[str, str], transcript: str, notes: str) -> str:
    return f"""MOTION: {motion}

"first" is {NAME[order[0]]}, arguing {STANCE[order[0]]} the motion.
"second" is {NAME[order[1]]}, arguing {STANCE[order[1]]} the motion.

{transcript}

CHECKED FACTS ABOUT THIS DEBATE:
{notes}

Give your ballot."""


ANALYST = """You write the panel's published decision after a debate. The result is already decided and you must not change it.

- summary: 3 sentences explaining the result through what was actually said.
- decisive_issue: the single issue that settled it, in under 15 words.
- strongest_pro, strongest_con, weakest_pro, weakest_con: copy one sentence word for word from that side's speeches.
- fallacies: only clear ones, at most 3, each with the side, the name, the sentence copied word for word, and why. An empty list is a good answer.
- common_ground: one sentence on something both sides accept.
- advice_pro, advice_con: one specific thing that side should do better next time.

Reply with JSON only."""


def analyst_prompt(motion: str, transcript: str, result: str) -> str:
    return f"MOTION: {motion}\n\nRESULT: {result}\n\n{transcript}"
