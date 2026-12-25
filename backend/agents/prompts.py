"""Every instruction the agents receive, in one place."""

from backend.debate.scoring import CRITERIA

STANCE = {"pro": "FOR", "con": "AGAINST"}
NAME = {"pro": "PRO", "con": "CON"}

MODERATOR = """You are the neutral moderator of a debate. Turn the topic into a fair motion and prepare both sides. Reply with JSON only, on as few lines as possible. Keep every field short.

motion: one clear statement to argue for or against. Same meaning and strength as the topic. If the topic is a question, write the statement a "yes" would support.
context: one plain sentence on why people disagree.
definitions: up to 2 terms people could misread, each as "term: meaning".
pro_burden, con_burden: what each side must show, one short sentence each.
key_question: the question everything turns on.
pro_queries, con_queries: 3 encyclopedia article titles each (1 to 4 words) with facts useful to that side. Plain subjects such as "Four-day workweek", never opinions."""


def moderator_prompt(topic: str) -> str:
    return f"Topic: {topic}"


def evidence_block(evidence: list[dict]) -> str:
    if not evidence:
        return "Sources: none. Argue from reason and everyday life, with no statistics or studies."
    return "Sources:\n" + "\n".join(f"[{e['id']}] {e['title']}: {e['text']}" for e in evidence)


# ---- speakers -----------------------------------------------------------------
# Small models imitate much better than they obey, so the style lives in worked
# examples. The system text and examples never change and the debate only grows
# at the end, which lets Ollama reuse nearly everything it has already read.

SPEAKER = """You write what two people say in a live debate. They talk like real people: contractions, plain words, very short sentences next to longer ones, each with their own temper and humour. They are specific: who does what, where, what happens next. They never use speechmaker's phrases ("let's be clear", "we need to", "robust", "crucial", "it's about"). Facts, numbers and studies come only from the numbered sources, tagged right after like [E2]. A made-up scene is offered as one ("picture", "take", "say"), never as something that happened to the speaker. Write only the words spoken, plus the first line when a task asks for one."""

EXAMPLES: list[tuple[str, str]] = [
    (
        """Motion: Shops should close on Sundays. RITA (bakery owner, brisk, teasing) is FOR. DEV (bus driver, slow, stubborn, kind) is AGAINST.
Sources: [E1] A survey of 2,000 shop workers found 4 in 10 had asked for a Sunday off and been refused.
RITA opens. Point to make: Nobody really chooses the Sunday shift. Source: E1.""",
        """Ask the girl on the till if she chose Sunday and she'll say yes, because her manager's standing behind her. Four in ten shop workers asked for a Sunday off and were told no [E1]. That's not a choice. That's a rota. Shut the shop and nobody has to be brave to have lunch with their mother.""",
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
]
EXAMPLE_TEXT = "\n".join(answer for _, answer in EXAMPLES)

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


def case_task(name: str, side: str, burden: str, evidence: list[dict], note: str) -> str:
    ids = ", ".join(e["id"] for e in evidence)
    return f"""{name} prepares three different reasons to vote {STANCE[side]} the motion. To win, {name} must show: {burden}
{note}
JSON only. For each point:
- claim: a full sentence {name} would really say, 6 to 12 words, blunt enough that somebody would object.
- why: how it works in real life, cause then effect, one plain sentence.
- source: {f"the one source that truly backs it ({ids}), or none" if ids else "none"}.
- person: who exactly is helped or hurt, and what happens to them, in a few words.
No two points may say the same thing."""


def point_task(name: str, other: str, side: str, point: dict, covered: list[str], heard: bool, last: bool, note: str) -> str:
    if covered:
        lead = f"{name} is in the middle of the opening and has already covered: {' '.join(covered)} Now the next point."
    elif heard:
        lead = f"{name} opens, after hearing {other}."
    else:
        lead = f"{name} opens. {other} has not spoken yet."
    source = "" if point["source"] == "none" else f" Source: {point['source']}."
    end = f" End with why this means voting {STANCE[side]}." if last else ""
    return f"{lead} {note}\nPoint to make: {point['claim']} ({point['why']}) Who it touches: {point['person']}{source}{end}"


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


REACTION = """You are {full}, {role}. Manner: {manner}.

You are listening to {them} speak against you in a live debate. Give the one line that slips out of you when they finish, as you would really say it.
- At most 10 words. Natural speech, in character. Not an argument, no facts, no insults.
- Do not repeat their words back.
- mood: unmoved, amused, annoyed, impressed or worried. Choose what this speech honestly deserves.
Reply with JSON only."""


def reaction_prompt(them: str, speech: str) -> str:
    return f"{them} just said:\n{speech}"


FAREWELL = """The debate is over and the two people turn to each other before leaving the stage.
Write what each one says to the other: one or two short sentences, under 28 words, in their own voice. The winner is gracious or teasing, the loser is honest about what stung or holds on to one point. Mention something specific from the debate. No new facts.

PRO is {pro_full}, {pro_role}: {pro_manner}.
CON is {con_full}, {con_role}: {con_manner}.

Reply with JSON only: "pro" is what {pro_name} says, "con" is what {con_name} says."""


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


JUDGE = f"""You are a debate judge. Judge the debating, not the motion. Your own view of the topic must not count, and neither must length or confidence of tone.
Score each side from 1 to 10 on {", ".join(CRITERIA)}. 5 is average, 8 is excellent, 10 is almost never given. Use different numbers when the sides differ.
Write "reason" first: at most 45 words, naming the exchange that decided it. Then the scores. "first" is the side printed first, "second" is the side printed second.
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


def analyst_prompt(motion: str, transcript: str, result: str, names: dict[str, str]) -> str:
    return f"PRO is {names['pro']}. CON is {names['con']}. Call them by name in your text.\n\nMOTION: {motion}\n\nRESULT: {result}\n\n{transcript}"
