"""Cleans up a passage before anyone hears it.

Small models invent figures, copy their examples and repeat themselves. Asking
again is slow and often fails the same way, so the bad sentence is cut instead.
"""

import re

from backend.debate.parsing import citations, clean_speech, sentences, tokens

_UNITS = dict(zip(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
    range(1, 20),
))
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
_WORDED = re.compile(rf"\b(?:({'|'.join(_TENS)})(?:[- ]({'|'.join(list(_UNITS)[:9])}))?|({'|'.join(_UNITS)}))\b", re.I)
_RATIO = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:in|out of(?: every)?)\s*(\d+)\b")
_SHARE = re.compile(r"\b(\d[\d,]*(?:\.\d+)?)\s*(?:%|per ?cent\b)")
_DIGITS = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
_RESEARCH = re.compile(r"\b(?:stud(?:y|ies)|trials?|research|survey|report|reviews?|data|evidence)\b", re.I)
_FRACTION = re.compile(r"\b(?:half|a third|two thirds|a quarter|most|majority) of (?:all )?(?:studies|people|children|teenagers|adults|workers)\b", re.I)


_FILLER = re.compile(
    r"\b(?:let(?:'|’)?s be (?:clear|honest|realistic|real)|recipe for disaster|disaster waiting to happen|wishful thinking|"
    r"simple equation|(?:it(?:'|’)?s|that(?:'|’)?s|just) (?:common sense|basic stuff)|we (?:need to|must) (?:act|be proactive|prioriti[sz]e|do better)|proactive|"
    r"it(?:'|’)?s (?:that simple|as simple as that)|simple as that|at the end of the day|robust|multifaceted|"
    r"complex issue|slippery slope|not rocket science|food for thought)\b", re.I)
_TAG = re.compile(r"\s*\[\s*E\d[^\]]*\]")


def place_tags(parts: list[str], sources: dict[str, str]) -> list[str]:
    """Moves each source tag to the sentence that uses the source, or removes it.

    Small models scatter tags. A tag only means something on a sentence that
    shares its subject with the source, so that is where it goes.
    """
    bare = [re.sub(r"\s+([,.!?;:])", r"\1", _TAG.sub("", p)).strip() for p in parts]
    words = [set(tokens(b)) for b in bare]
    wanted: dict[int, list[str]] = {}
    for i, part in enumerate(parts):
        for tag in citations(part):
            if tag not in sources:
                continue
            about = set(tokens(sources[tag]))
            near = [j for j in (i, i + 1, i - 1) if 0 <= j < len(parts) and bare[j]]
            best = max(near, key=lambda j: len(words[j] & about), default=None)
            if best is not None and len(words[best] & about) >= 2 and tag not in wanted.setdefault(best, []):
                wanted[best].append(tag)
    out = []
    for i, text in enumerate(bare):
        if text and wanted.get(i):
            text = re.sub(r"([.!?]*[\"”’]?)$", lambda m, t=", ".join(wanted[i]): f" [{t}]{m.group(1)}", text, count=1)
        out.append(text)
    return out


def with_digits(text: str) -> str:
    """'forty-four' becomes '44', so spoken and written figures can be compared."""
    def swap(m: re.Match) -> str:
        if m.group(1):
            return str(_TENS[m.group(1).lower()] + (_UNITS[m.group(2).lower()] if m.group(2) else 0))
        return str(_UNITS[m.group(3).lower()])

    return _WORDED.sub(swap, text)


def _numbers(text: str) -> set[str]:
    out = set()
    for raw in _DIGITS.findall(with_digits(re.sub(r"\[[^\]]*\]", " ", text))):
        value = raw.replace(",", "")
        out.add(value.rstrip("0").rstrip(".") if "." in value else value)
    return out


def invented_figure(sentence: str, facts: str) -> bool:
    """True if the sentence states a statistic that the sources do not contain."""
    said = with_digits(re.sub(r"\[[^\]]*\]", " ", sentence))
    known = _numbers(facts)
    clean = lambda n: n.replace(",", "").rstrip("0").rstrip(".") if "." in n else n.replace(",", "")
    if any(clean(n) not in known for n in _SHARE.findall(said)):
        return True
    known_ratios = set(_RATIO.findall(with_digits(facts)))
    if any(ratio not in known_ratios for ratio in _RATIO.findall(said)):
        return True
    loose = {n for n in _numbers(sentence) if n not in known}
    if any(len(n) > 1 and not re.fullmatch(r"(?:1[5-9]|20)\d\d", n) for n in loose if re.search(rf"(?<!\d){re.escape(n)}(?!\d)", sentence)):
        return True  # written in digits, so it is being offered as a fact
    if loose and _RESEARCH.search(sentence):
        return True
    return bool(_FRACTION.search(sentence)) and not _FRACTION.search(facts)


_NOT_ABOUT = re.compile(r"^(?:it|this|that)(?:'|’)?s not (?:just |only |simply )?about\b[^.!?]*?(?:[;,–—-]|\bbut)\s*(it(?:'|’)?s about\b)", re.I)


def _grams(text: str, size: int) -> set[tuple]:
    words = re.findall(r"[a-z0-9']+", re.sub(r"\[[^\]]*\]", " ", text.lower().replace("’", "'")))
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


_OPENER = re.compile(r"^(Look|Listen|Right|Okay|OK|Honestly|Seriously|Well|So|Now),\s+", re.I)
_WRONG_VOTE = {
    "pro": re.compile(r"\bvot(?:e|ing) (?:against|no)\b|\breject (?:this|the) motion\b", re.I),
    "con": re.compile(r"\bvot(?:e|ing) (?:for|yes)\b|\b(?:support|pass) (?:this|the) motion\b", re.I),
}


def spoken_sentences(text: str, *, names: dict[str, str], side: str, facts: str, sources: dict[str, str],
                     examples: str = "", earlier: str = "", finished: bool = True) -> list[str]:
    """The sentences worth saying, in order. With `finished` off, more text is still coming."""
    me, them = names[side], names["con" if side == "pro" else "pro"]
    # A model that starts writing the other person's lines is cut off there.
    text = re.split(rf"\n\W*(?:{re.escape(them)}|AUDIENCE|MODERATOR)\W*(?::|chimes|replies|opens)", text, maxsplit=1, flags=re.I)[0]
    text = re.split(r"(?:^|\n)\W*(?:SCORING|REASONING|EVIDENCE|WHY)\W*:", text, maxsplit=1)[0]  # the next job, begun too early
    text = re.sub(rf"^\W*{re.escape(me)}(?:\s+(?:opens|says|replies))?\s*[:.]\s*", "", text.strip(), flags=re.I)
    text = clean_speech(text, me)
    text = re.sub(r"\[(?!\s*E\d)[^\]\n]{0,60}\]|\((?:[a-z]+ing|laughs|pauses|sighs|smiles)\b[^)]{0,60}\)", "", text)
    text = re.sub(r"\*+([^*\n]+)\*+", r"\1", text).replace("*", "")
    text = re.sub(r"^\s*(?:#+|[-•])\s*", "", text, flags=re.M)
    text = re.sub(r"(?:[–—-]\s+){2,}", "– ", text)
    text = re.sub(r"^\W*(?:HOLES?|DECISION|POINTS?|MOOD|ANSWER)\W*:[^\n]*\n+", "", text)
    if text[:1] in "“\"":
        # Written like a novel: keep what is inside the quote marks and lose the narration.
        said = re.findall(r"[“\"]([^“”\"]+)(?:[”\"]|$)", text)
        if len(said) > 1 and sum(len(s.split()) for s in said) >= 0.5 * len(text.split()):
            text = " ".join(re.sub(r",\s*$", ".", s.strip()) for s in said)
        text = re.sub(r"[“”\"]", "", text)
    text = re.sub(r"(\[\s*E\d[^\]]*\])\s+(?=[A-Z])", r"\1. ", text)  # so a leading tag stands alone

    leaked, said = _grams(examples, 6), _grams(earlier, 9)
    used = {m.group(1).lower() for line in sentences(earlier) if (m := _OPENER.match(line))}
    parts = [p for p in sentences(re.sub(r"([.!?])\s*(\[\s*E\d)", r"\1 \2", text)) if p]
    whole = [bool(re.search(r"[.!?][\"'”’)]*$", p)) for p in parts]
    fakes = {i for i, p in enumerate(parts) if any(c not in sources for c in citations(p))}
    parts = [p if i not in fakes else "" for i, p in enumerate(place_tags(parts, sources))]
    narrated = re.compile(rf"^(?:{re.escape(me)}|She|He) (?:laughs|smiles|sighs|pauses|leans|shrugs|nods|grins|chuckles|shakes|looks)\b", re.I)
    names_self = re.compile(rf"\b{re.escape(me)}(?:(?:'|’)s)?\b(?! here\b)")  # nobody talks about themselves by name
    kept, seen = [], set()
    for i, sentence in enumerate(parts):
        if i == len(parts) - 1 and not whole[i] and (len(parts) > 1 or not finished):
            continue
        key = re.sub(r"\W+", "", _TAG.sub("", sentence).lower())
        if not key or narrated.match(sentence) or names_self.search(sentence) or (key in seen and len(key) > 12):
            continue
        seen.add(key)
        if invented_figure(sentence, facts) or _WRONG_VOTE[side].search(sentence):
            continue
        if _grams(sentence, 6) & leaked or _grams(sentence, 9) & said:
            continue
        sentence = _NOT_ABOUT.sub(r"\1", sentence)  # "It's not about X; it's about Y" says only Y
        if opener := _OPENER.match(sentence):  # nobody starts every thought with "Look,"
            if opener.group(1).lower() in used:
                sentence = sentence[opener.end():]
            used.add(opener.group(1).lower())
        sentence = re.sub(r"\s+([,.!?;:])", r"\1", re.sub(r"\s{2,}", " ", sentence)).strip(" –-")
        sentence = sentence[:1].upper() + sentence[1:]
        kept.append(sentence if re.search(r"[.!?][\"'”’)]*$", sentence) else sentence + ".")
    plain = [s for s in kept if not _FILLER.search(s)]
    return plain if plain or not finished else kept


def tidy(text: str, **how) -> str:
    """Returns the passage without the sentences that should not be said."""
    return " ".join(spoken_sentences(text, **how))


class LiveTidy:
    """Releases sentences while a passage is still being written.

    A sentence waits until the next one has begun, because a source tag that
    comes right after it still belongs to it.
    """

    def __init__(self, **how) -> None:
        self.how = how
        self.out: list[str] = []
        self._keys: set[str] = set()

    def feed(self, text: str, finished: bool = False) -> list[str]:
        ready = spoken_sentences(text, finished=finished, **self.how)
        tail = re.split(r"(?<=[.!?])[\"'”’)]*\s+", text.rstrip("\n"))[-1].strip()
        begun = len(tail) > 2 and not tail.startswith("[") and not re.search(r"[.!?][\"'”’)]*$", tail)
        fresh = []
        for sentence in ready if finished or begun else ready[:-1]:
            key = re.sub(r"\W+", "", _TAG.sub("", sentence).lower())
            if key not in self._keys:
                self._keys.add(key)
                fresh.append(sentence)
        self.out += fresh
        return fresh

    @property
    def words(self) -> int:
        return sum(len(s.split()) for s in self.out)


def first_line(text: str, label: str) -> tuple[str, str]:
    """Splits 'HOLE: ...' from the speech after it. Either part may be empty."""
    match = re.match(rf"^\W*{label}\W*\s*(.+?)(?:\n+|$)(.*)", text.strip(), flags=re.I | re.S)
    if not match:
        return "", text.strip()
    thought = re.sub(r"\[[^\]]*\]|[*_#]", "", match.group(1)).strip(" .\"“”")
    return re.sub(r"\s{2,}", " ", thought), match.group(2).strip()


def short_title(thought: str, limit: int = 11) -> str:
    """Trims a thought to heading length, at a comma or 'but' if there is one."""
    words = thought.split()
    if len(words) <= limit:
        return thought
    clause = re.split(r"[,;.:]|\s(?:but|because|and)\s", thought)[0]
    return clause if 3 <= len(clause.split()) <= limit else " ".join(words[:limit]) + "…"
