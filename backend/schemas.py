"""Shapes the agents must return, and the shapes the API accepts."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Side = Literal["pro", "con"]


# ---- agent output -----------------------------------------------------------


class Brief(BaseModel):
    motion: str = Field(description="The topic as one clear, debatable statement")
    context: str
    definitions: list[str] = Field(default_factory=list)
    pro_burden: str
    con_burden: str
    key_question: str
    pro_queries: list[str] = Field(default_factory=list)
    con_queries: list[str] = Field(default_factory=list)


class CasePoint(BaseModel):
    claim: str
    why: str
    source: str = "none"
    person: str = ""


class Case(BaseModel):
    points: list[CasePoint] = Field(min_length=2, max_length=3)


class StanceCheck(BaseModel):
    stance: Literal["for", "against", "unclear"]


class ClaimCheck(BaseModel):
    quote: str
    status: Literal["supported", "contradicted", "not_covered"]
    evidence_id: str = ""
    note: str = ""


class FactCheck(BaseModel):
    claims: list[ClaimCheck] = Field(default_factory=list)


class Scores(BaseModel):
    reasoning: int
    evidence: int
    rebuttal: int
    clarity: int

    @field_validator("*", mode="before")
    @classmethod
    def clamp(cls, value):
        return max(1, min(10, round(float(value))))


class Ballot(BaseModel):
    # The reason comes first so the model argues its way to the numbers.
    reason: str
    first: Scores
    second: Scores


class Fallacy(BaseModel):
    side: Side
    name: str
    quote: str
    why: str = ""


class Analysis(BaseModel):
    summary: str
    decisive_issue: str
    strongest_pro: str = ""
    strongest_con: str = ""
    weakest_pro: str = ""
    weakest_con: str = ""
    fallacies: list[Fallacy] = Field(default_factory=list)
    common_ground: str = ""
    advice_pro: str = ""
    advice_con: str = ""


class Reaction(BaseModel):
    mood: Literal["unmoved", "amused", "annoyed", "impressed", "worried"]
    line: str


class Farewell(BaseModel):
    pro: str = ""
    con: str = ""


# ---- API input --------------------------------------------------------------


class DebateRequest(BaseModel):
    topic: str = Field(min_length=6, max_length=240)
    format: str = "oxford"
    human: Side | None = None
    rigor: Literal["fast", "full"] = "full"
    pro_person: str = "arjun"
    con_person: str = "meera"
    your_name: str = Field(default="", max_length=24)
    voice: bool = False
    model: str = Field(default="", max_length=80)
    research: bool = True

    @field_validator("your_name")
    @classmethod
    def plain_name(cls, value: str) -> str:
        return " ".join("".join(c for c in value if c.isalpha() or c in " .'-").split())

    @field_validator("topic")
    @classmethod
    def tidy(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 6:
            raise ValueError("Write a motion of at least a few words.")
        return value


class TurnRequest(BaseModel):
    text: str = Field(default="", max_length=6000)


class VoiceRequest(BaseModel):
    person: str
    text: str = Field(min_length=1, max_length=700)


class VoteRequest(BaseModel):
    when: Literal["before", "after"]
    side: Literal["pro", "con", "undecided"]
