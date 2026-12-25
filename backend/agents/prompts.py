"""Every instruction the agents receive, in one place."""

from backend.debate.scoring import CRITERIA

STANCE = {"pro": "FOR", "con": "AGAINST"}
NAME = {"pro": "PRO", "con": "CON"}

def brief_task(topic: str) -> str:
    """Asked in the speakers' own conversation, so the model reads the shared part only once."""
    return f"""New debate. Topic: {topic}
Before anyone speaks, frame it fairly. Six lines, each starting with its label, nothing else:
MOTION: the topic as one clear statement to argue for or against, same meaning and strength. If it is a question, the statement a "yes" would support.
PRO MUST SHOW: under 12 words
CON MUST SHOW: under 12 words
QUESTION: the question it all turns on, under 14 words
SEARCH PRO: two encyclopedia article titles with facts for that side, separated by ;
SEARCH CON: two encyclopedia article titles with facts for that side, separated by ;"""


def evidence_block(evidence: list[dict]) -> str:
    if not evidence:
        return "Sources: none. Argue from reason and everyday life, with no statistics or studies."
    return "Sources:\n" + "\n".join(f"[{e['id']}] {e['title']}: {e['text']}" for e in evidence)


# ---- speakers -----------------------------------------------------------------
# Small models imitate much better than they obey, so the style lives in worked
# examples. The system text and examples never change and the debate only grows
# at the end, which lets Ollama reuse nearly everything it has already read.

SPEAKER = """You write what two people say in a live debate. They talk like real people: contractions, plain words, very short sentences next to longer ones, each with their own temper and humour. They are specific: who does what, where, what happens next. They never use speechmaker's phrases ("let's be clear", "we need to", "robust", "crucial", "it's about"). Facts, numbers and studies come only from the numbered sources, tagged right after like [E2]. A made-up scene is offered as one ("picture", "take", "say"), never as something that happened to the speaker. Write only the words spoken, plus the first line when a task asks for one. Turns are short, as in real talk."""

EXAMPLES: list[tuple[str, str]] = [
    (
        """Motion: Shops should close on Sundays. RITA (bakery owner, brisk, teasing) is FOR. DEV (bus driver, slow, stubborn, kind) is AGAINST.
Sources: [E1] A survey of 2,000 shop workers found 4 in 10 had asked for a Sunday off and been refused.
RITA opens, for the motion.
First line POINT: then the point, 5 to 10 words. Then what RITA says.""",
        """POINT: Nobody really chooses the Sunday shift
Ask the girl on the till if she chose Sunday and she'll say yes, because her manager's standing behind her. Four in ten shop workers asked for a Sunday off and were told no [E1]. That's not a choice. That's a rota. Shut the shop and nobody has to be brave to have lunch with their mother.""",
    ),
    (
        """DEV answers this from RITA: "Four in ten shop workers asked for a Sunday off and were told no [E1]. That's not a choice. That's a rota."
First line HOLE: then what is missing or wrong, under 12 words. Then what DEV says to RITA.""",
        """HOLE: Six in ten got it, and refusals can be banned
Hang on, Rita. If four in ten were told no, then six in ten asked and got it. So fix the bad managers. Make it illegal to refuse. Half my Sunday passengers are students who want that shift, because it's the only day they've no classes. You'd take their wages to teach their boss a lesson.""",
    ),
    (
        """Someone in the audience asks RITA: "What happens to a family that runs out of baby milk on a Sunday?"
First line DECISION: then exactly what RITA would do, still wanting the motion to pass. Then what RITA says.""",
        """DECISION: Chemists stay open and must stock baby milk
They go to the chemist. I'd keep every chemist open and make them stock milk, nappies and fever syrup. Supermarkets will hate that, because they'd rather you came in for milk and left with a television. They'll live. Nobody has ever had a television emergency.""",
    ),
    (
        """DEV asks RITA one question about her case.""",
        """Rita, your own bakery sells out by noon on Sundays, so which of your staff are you sending home without that day's pay?""",
    ),
    (
        """DEV has just heard RITA. One line slips out of him.
First line MOOD: unmoved, amused, annoyed, impressed or worried. Then the line, under 9 words.""",
        """MOOD: amused
Television emergency. I'm keeping that one.""",
    ),
]
EXAMPLE_TEXT = "\n".join(answer.split("\n", 1)[-1] for _, answer in EXAMPLES)

WANTS = {"pro": "wants this to happen", "con": "wants this stopped"}


def introduce(side: str, person: dict) -> str:
    where = f" in {person['city']}" if person["city"] else ""
    age = f", {person['age']}" if person["age"] else ""
    return (f"{person['name'].upper()} is {STANCE[side]}: {WANTS[side]}. "
            f"{person['role']}{where}{age}. Manner: {person['manner']}.")


def stage(motion: str, people: dict, brief: dict, evidence: list[dict], transcript: str) -> str:
    """Everything the speakers know, with the part that grows at the end."""
    parts = [f"New debate. Motion: {motion}.", *(introduce(side, people[side]) for side in ("pro", "con"))]
    if brief.get("definitions"):
        parts.append("Terms: " + "; ".join(brief["definitions"]))
    parts.append(evidence_block(evidence))
    parts.append(f"Said so far:\n{transcript}" if transcript else "Nothing has been said yet.")
    return "\n".join(parts) + "\n\n"


def length(words: int, evidence: list[dict]) -> str:
    figures = "No numbers except ones printed in the sources." if evidence else "No numbers or studies at all."
    return f"{figures} About {words} words."


def point_task(name: str, other: str, side: str, burden: str, covered: list[str], heard: bool, last: bool, note: str) -> str:
    if covered:
        lead = f"{name} goes on, {STANCE[side].lower()} the motion. Already covered, so choose a different reason: {'; '.join(covered)}."
    elif heard:
        lead = f"{name} opens, {STANCE[side].lower()} the motion, after hearing {other}. Strongest reason first."
    else:
        lead = f"{name} opens, {STANCE[side].lower()} the motion. {other} has not spoken yet. Strongest reason first."
    end = f" It ends by asking for a vote {STANCE[side]}." if last else ""
    return f"""{lead} {name} must show: {burden} {note}
First line POINT: then the point, 5 to 10 words. Then what {name} says: who it touches, what happens to them, and the source if one fits.{end}"""


def answer_point_task(name: str, other: str, side: str, argument: str, follow: bool) -> str:
    verb = "should fail" if side == "con" else "should pass"
    lead = f"{name} goes on to answer" if follow else f"{name} answers"
    return f"""{lead} this from {other}: "{argument}"
First line HOLE: then what is missing or wrong, under 12 words. Then what {name} says to {other}, ending with why the motion {verb}."""


def closing_task(name: str, other: str, side: str, question: str, unanswered: list[str]) -> str:
    left = f"\n{other} never answered this, and {name} should say so: {unanswered[0]}" if unanswered else ""
    return f"""{name} closes: the last words before the vote. No new arguments. Name what the debate really turned on ({question}), use one moment from above, and ask for a vote {STANCE[side]} the motion.{left}"""


def question_task(name: str, other: str, said: str, note: str, asked: list[str]) -> str:
    before = f"\nAlready asked, so ask something else: {' '.join(asked)}" if asked else ""
    return f"""{other} just said: "{said}"{before}
{name} asks {other} one question about it. {note} One sentence, under 30 words, aimed at the step that is weakest."""


def reply_task(name: str, asker: str, side: str, question: str) -> str:
    return f"""{asker} asks {name}: "{question}"
First line DECISION: then exactly what {name} would do or concede, still wanting a vote {STANCE[side]} the motion. Then what {name} says: the decision first, then why, then what it costs."""


def reaction_task(name: str, them: str) -> str:
    return f"""{name} has just heard {them}. One line slips out.
First line MOOD: unmoved, amused, annoyed, impressed or worried. Then the line, under 9 words. Not an argument, no facts, no insults."""


def farewell_task(names: dict[str, str], winner: str) -> str:
    loser = "con" if winner == "pro" else "pro"
    return f"""The judges chose {names[winner]}. Leaving the stage, they turn to each other. {names[loser]} is honest about what stung. {names[winner]} is gracious or teasing. Each mentions something said above. Two lines only, under 22 words each:
{names[loser]}: ...
{names[winner]}: ..."""


FLOOR = """You are an audience member at a debate. Ask ONE short, fair question that both sides must answer and that has not been covered yet. Only the question."""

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


JUDGE = f"""You are a debate judge. Judge the debating, not the motion. Your own view of the topic must not count, and neither must length or confidence of tone.
Score each side from 1 to 10 on {", ".join(CRITERIA)}. 5 is average, 8 is excellent, 10 is almost never given. Use different numbers when the sides differ.
Write "reason" first: at most 25 words, naming the exchange that decided it. Then the scores. "first" is the side printed first, "second" is the side printed second.
Reply with JSON only."""


def judge_prompt(motion: str, order: tuple[str, str], transcript: str, notes: str, judge: dict) -> str:
    # The judge's brief comes last, so three judges share one reading of the debate.
    return f"""MOTION: {motion}

"first" is {NAME[order[0]]}, arguing {STANCE[order[0]]} the motion.
"second" is {NAME[order[1]]}, arguing {STANCE[order[1]]} the motion.

{transcript}

CHECKED FACTS ABOUT THIS DEBATE:
{notes}

You are the {judge['name']}. You look above all at {judge['focus']}. Give your ballot."""


ANALYST = """You write the panel's published decision after a debate. The result is already decided and you must not change it.

- summary: 3 sentences explaining the result through what was actually said.
- decisive_issue: the single issue that settled it, in under 15 words.
- strongest_pro, strongest_con, weakest_pro, weakest_con: copy one sentence word for word from that side's speeches.
- fallacies: only clear ones, at most 3, each with the side, the name, the sentence copied word for word, and why. An empty list is a good answer.
- common_ground: one sentence on something both sides accept.
- advice_pro, advice_con: one specific thing that side should do better next time.

Reply with JSON only."""


QUICK_ANALYST = """You write the panel's published decision after a debate. The result is already decided and you must not change it.
- summary: 2 short sentences explaining the result through what was actually said.
- decisive_issue: the single issue that settled it, under 12 words.
- advice_pro, advice_con: one specific thing that side should do better next time, under 18 words each.
Reply with JSON only."""


def analyst_prompt(motion: str, transcript: str, result: str, names: dict[str, str]) -> str:
    return f"PRO is {names['pro']}. CON is {names['con']}. Call them by name in your text.\n\nMOTION: {motion}\n\nRESULT: {result}\n\n{transcript}"
