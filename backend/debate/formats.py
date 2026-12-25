"""Debate formats, written as data.

A format is a list of phases and a phase is a list of turns, so adding a new
pattern never touches the engine.
"""

from dataclasses import dataclass, field
from typing import Literal

Kind = Literal[
    "constructive",  # opens a side's case: its points go on the flow sheet
    "rebuttal",      # answers the other side's points
    "closing",       # weighs the debate, no new points
    "question",      # one short question to the other side
    "answer",        # direct reply to the question before it
    "floor",         # a question from the audience, put to both sides
]


@dataclass(frozen=True)
class Turn:
    kind: Kind
    side: str  # "pro", "con", or "floor"
    title: str
    words: int
    brief: str = ""


@dataclass(frozen=True)
class Phase:
    id: str
    title: str
    turns: list[Turn]


@dataclass(frozen=True)
class Format:
    id: str
    name: str
    tagline: str
    best_for: str
    phases: list[Phase] = field(default_factory=list)

    @property
    def turn_count(self) -> int:
        return sum(len(p.turns) for p in self.phases)


def _exchange(asker: str, answerer: str, count: int, brief: str = "") -> list[Turn]:
    turns: list[Turn] = []
    for _ in range(count):
        turns.append(Turn("question", asker, "Question", 35, brief))
        turns.append(Turn("answer", answerer, "Answer", 80))
    return turns


VALUE = (
    "Name one core value this debate turns on (such as justice, liberty or "
    "welfare) and a test for judging it, then argue your points from that value."
)
SOCRATIC = (
    "Ask in the manner of Socrates: start from something the other side just "
    "granted and lead one step towards a contradiction in their position."
)
POI = "This is a point of information: interrupt the speech you just heard at its weakest step."

_FORMATS = [
    Format(
        "quickfire",
        "Quickfire",
        "One case, one rebuttal, straight to the judges",
        "A fast read on any topic",
        [
            Phase("opening", "Openings", [
                Turn("constructive", "pro", "Opening", 170),
                Turn("constructive", "con", "Opening", 170),
            ]),
            Phase("rebuttal", "Rebuttals", [
                Turn("rebuttal", "pro", "Rebuttal", 150),
                Turn("rebuttal", "con", "Rebuttal", 150),
            ]),
        ],
    ),
    Format(
        "oxford",
        "Oxford",
        "The audience votes before and after, and asks a question",
        "Seeing which side changes minds",
        [
            Phase("opening", "Openings", [
                Turn("constructive", "pro", "Opening", 190),
                Turn("constructive", "con", "Opening", 190),
            ]),
            Phase("rebuttal", "Rebuttals", [
                Turn("rebuttal", "pro", "Rebuttal", 160),
                Turn("rebuttal", "con", "Rebuttal", 160),
            ]),
            Phase("floor", "Question from the floor", [
                Turn("floor", "floor", "Audience question", 35),
                Turn("answer", "pro", "Answer", 80),
                Turn("answer", "con", "Answer", 80),
            ]),
            Phase("closing", "Closings", [
                Turn("closing", "con", "Closing", 110),
                Turn("closing", "pro", "Closing", 110),
            ]),
        ],
    ),
    Format(
        "crossfire",
        "Cross-examination",
        "Each case is questioned before it is answered",
        "Testing how well a case holds up",
        [
            Phase("pro-case", "Case for", [Turn("constructive", "pro", "Opening", 190)]),
            Phase("cross-pro", "Cross-examining the case for", _exchange("con", "pro", 2)),
            Phase("con-case", "Case against", [Turn("constructive", "con", "Opening", 190)]),
            Phase("cross-con", "Cross-examining the case against", _exchange("pro", "con", 2)),
            Phase("rebuttal", "Rebuttals", [
                Turn("rebuttal", "con", "Rebuttal", 150),
                Turn("rebuttal", "pro", "Rebuttal", 150),
            ]),
        ],
    ),
    Format(
        "lincoln-douglas",
        "Lincoln–Douglas",
        "A clash of values rather than statistics",
        "Moral and political questions",
        [
            Phase("aff", "Affirmative case", [Turn("constructive", "pro", "Value case", 200, VALUE)]),
            Phase("cx-aff", "Cross-examination", _exchange("con", "pro", 1)),
            Phase("neg", "Negative case", [Turn("constructive", "con", "Value case", 200, VALUE)]),
            Phase("cx-neg", "Cross-examination", _exchange("pro", "con", 1)),
            Phase("rebuttal", "Rebuttals", [
                Turn("rebuttal", "pro", "First rebuttal", 140),
                Turn("rebuttal", "con", "Rebuttal", 160),
                Turn("closing", "pro", "Second rebuttal", 100),
            ]),
        ],
    ),
    Format(
        "parliamentary",
        "Parliamentary",
        "Speeches interrupted by points of information",
        "Policy motions and quick thinking",
        [
            Phase("gov", "Government opens", [
                Turn("constructive", "pro", "Government case", 180),
                Turn("question", "con", "Point of information", 30, POI),
                Turn("answer", "pro", "Reply", 60),
            ]),
            Phase("opp", "Opposition opens", [
                Turn("constructive", "con", "Opposition case", 180),
                Turn("question", "pro", "Point of information", 30, POI),
                Turn("answer", "con", "Reply", 60),
            ]),
            Phase("whip", "Reply speeches", [
                Turn("rebuttal", "con", "Opposition reply", 150),
                Turn("rebuttal", "pro", "Government reply", 150),
            ]),
        ],
    ),
    Format(
        "socratic",
        "Socratic",
        "One side states a thesis, the other only asks questions",
        "Digging into assumptions",
        [
            Phase("thesis", "Thesis", [Turn("constructive", "pro", "Thesis", 160)]),
            Phase("inquiry", "Examination", _exchange("con", "pro", 3, SOCRATIC)),
            Phase("counter", "Counter-thesis", [
                Turn("constructive", "con", "Counter-thesis", 170,
                     "Build your case on what the questioning just exposed."),
            ]),
            Phase("final", "Final word", [Turn("rebuttal", "pro", "Defence", 150)]),
        ],
    ),
]

FORMATS: dict[str, Format] = {f.id: f for f in _FORMATS}


STYLES: dict[str, dict[str, str]] = {
    "analyst": {
        "name": "Analyst",
        "prompt": "Speak like a careful analyst: precise claims, clear cause and effect, plain words.",
    },
    "firebrand": {
        "name": "Firebrand",
        "prompt": "Speak like a passionate campaigner: short sentences, vivid stakes, moral urgency. Never insult.",
    },
    "philosopher": {
        "name": "Philosopher",
        "prompt": "Speak like a philosopher: define terms, expose assumptions, use one sharp thought experiment.",
    },
    "storyteller": {
        "name": "Storyteller",
        "prompt": "Speak like a storyteller: ground each point in one concrete, clearly hypothetical everyday scene.",
    },
}
