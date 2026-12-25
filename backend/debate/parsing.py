"""Turns free-form speeches into points, citations and checkable flags.

Everything here is plain code: no model gets to decide what was cited, which
figures have a source, or whether a quote really appeared.
"""

import re
from difflib import SequenceMatcher

_REF = r"[PC]\d{1,2}"
_CITATION = re.compile(r"\[\s*(E\d{1,2}(?:\s*[,;&]\s*E\d{1,2})*)\s*\]", re.I)
_HASH = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
_BOLD = re.compile(r"^\s*(?:\d+[.)]\s*)?\*\*(.+?)\*\*[:.]?\s*$")
_LEAD_BOLD = re.compile(r"^\s*(?:\d+[.)]\s*)?\*\*(.{4,90}?)\*\*[:.]?\s+(\S.+)$")
_HEAD_REF = re.compile(
    rf"^(?:answering|answer to|re|on|against|defending|rebutting|responding to)?\s*:?\s*\[?({_REF})\]?\s*[:.,)\-–—]*\s*(.*)$",
    re.I,
)
_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?\s?%?")
_WORD = re.compile(r"[a-z0-9']+")

STOPWORDS = set(
    """a an and are as at be because been but by can could did do does for from had has have he her
    his how i if in into is it its just more most must no not of on one only or our out over own
    she should so some such than that the their them then there these they this those to too
    under up very was we were what when where which who why will with would you your against
    about argument point side motion debate they're it's also even""".split()
)


def tokens(text: str) -> list[str]:
    """Lower-case content words with a light plural/verb trim."""
    out = []
    for word in _WORD.findall(text.lower()):
        if word in STOPWORDS or len(word) < 3:
            continue
        for suffix in ("ing", "ies", "es", "ed", "s"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[: -len(suffix)]
                break
        out.append(word)
    return out


def sentences(text: str) -> list[str]:
    flat = re.sub(r"^\s*#{1,6}\s+.*$", " ", text, flags=re.M)
    flat = " ".join(flat.replace("**", "").split())
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[\"'“\[A-Z0-9])", flat) if s.strip()]


def clean_speech(text: str, speaker: str = "") -> str:
    """Drops wrapping noise small models add around a speech."""
    text = text.strip()
    if speaker:
        text = re.sub(rf"^\W*(?:Dr\.?\s+)?{re.escape(speaker)}(?:\s+\w+)?\W*:\*?\*?\s*", "", text)
    # Stage directions such as *leans forward* or (pauses) at the start of a line
    text = re.sub(r"^[ \t]*(?:\*(?!\*)[^*\n]{3,70}\*(?!\*)|\([a-z][^)\n]{2,60}\))[ \t]*", "", text, flags=re.M)
    text = re.sub(r"^```\w*\s*|\s*```$", "", text)
    text = re.sub(r"^(?:okay|sure|certainly|here(?:'s| is))[^\n]{0,120}:\s*\n+", "", text, flags=re.I)
    text = re.sub(r"\n\s*[-*_]{3,}\s*(?=\n|$)", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def split_points(text: str) -> list[dict]:
    """Splits a speech into headed points: {title, body, ref}."""
    points: list[dict] = []
    intro: list[str] = []
    current: dict | None = None
    for line in text.splitlines():
        head = _HASH.match(line) or _BOLD.match(line)
        rest = ""
        if not head and (lead := _LEAD_BOLD.match(line)):
            head, rest = lead, lead.group(2)
        if head:
            title = re.sub(r"\*\*", "", head.group(1)).strip()
            title = re.sub(r"^(?:(?:point|argument|contention)\s*)?\d+\s*[:.)]\s*", "", title, flags=re.I)
            ref = None
            if match := _HEAD_REF.match(title):
                ref = match.group(1).upper()
                title = match.group(2).strip()
            current = {"title": title.rstrip(":."), "ref": ref, "body": rest}
            points.append(current)
        elif current is not None:
            current["body"] += "\n" + line
        else:
            intro.append(line)

    if not points:  # typed by a person, or a model that ignored the layout
        for para in re.split(r"\n\s*\n", text):
            para = para.strip()
            if len(para.split()) < 8:
                continue
            ref = re.search(rf"\b({_REF})\b", para)
            points.append({"title": headline(para), "ref": ref.group(1) if ref else None, "body": para})

    for point in points:
        point["body"] = point["body"].strip()
        if not point["title"]:
            point["title"] = headline(point["body"])
        if point["ref"] is None:
            inline = re.search(rf"\b({_REF})\b", point["body"][:120])
            point["ref"] = inline.group(1) if inline else None
    return [p for p in points if p["body"] or p["title"]]


def headline(text: str, limit: int = 9) -> str:
    words = _CITATION.sub("", (sentences(text) or [text])[0]).split()
    return " ".join(words[:limit]).rstrip(",.;:") + ("…" if len(words) > limit else "")


def citations(text: str) -> list[str]:
    found: list[str] = []
    for group in _CITATION.findall(text):
        for item in re.findall(r"E\d+", group, re.I):
            if item.upper() not in found:
                found.append(item.upper())
    return found


def _figures(text: str) -> set[str]:
    out = set()
    for raw in _NUMBER.findall(re.sub(rf"\[[^\]]*\]|\b{_REF}\b", " ", text)):
        value = raw.replace(",", "").replace("%", "").strip().rstrip(".")
        if "." in value:
            value = value.rstrip("0").rstrip(".")
        out.add(value)
    return out


def unsourced_figures(text: str, evidence: list[dict], motion: str = "") -> list[dict]:
    """Sentences quoting a figure that appears in no retrieved source."""
    known = _figures(motion)
    for item in evidence:
        known |= _figures(item["text"])
    flagged = []
    for sentence in sentences(text):
        loose = [
            f for f in _figures(sentence)
            if f not in known and not (len(f) == 1) and not re.fullmatch(r"(?:1[5-9]|20)\d\d", f)
        ]
        # "24/7" and "one in 10" style idioms are not statistics
        if loose and not re.search(r"24\s?/\s?7|24 hours", sentence):
            flagged.append({"quote": sentence, "figures": sorted(loose)})
    return flagged


def as_statement(question: str) -> str:
    """'Should cash be scrapped?' becomes 'Cash should be scrapped'. Anything harder is returned as it came."""
    asked = question.strip().rstrip("?. ")
    match = re.match(r"(should|can|could|will|would|must)\s+(.+?)\s+((?:not\s+)?(?:be|have|replace|become|pay|get|make|ban|allow|use|need|stop|go|take|give|teach|learn|work|require)\b.*)$", asked, re.I)
    if not match:
        return asked
    verb, subject, rest = match.groups()
    return f"{subject[:1].upper()}{subject[1:]} {verb.lower()} {rest}"


def similarity(a: str, b: str) -> float:
    """Overlap of content words, 0 to 1, relative to the shorter text."""
    left, right = set(tokens(a)), set(tokens(b))
    if not left or not right:
        return 0.0
    return len(left & right) / min(len(left), len(right))


def find_quote(quote: str, text: str, threshold: float = 0.72) -> str | None:
    """Returns the sentence really spoken that matches `quote`, or None.

    Agents are asked to quote; this is what stops them inventing the quote.
    """
    norm = lambda s: " ".join(_WORD.findall(_CITATION.sub("", s).lower()))
    wanted = norm(quote)
    if len(wanted.split()) < 3:
        return None
    spoken = sentences(text)
    best, best_score = None, 0.0
    for i, sentence in enumerate(spoken):
        have = norm(sentence)
        if not have:
            continue
        if wanted in have:
            return sentence
        if have in wanted and len(have.split()) >= 6:
            pair = " ".join(spoken[i : i + 2])
            return pair if norm(pair) in wanted else sentence
        score = SequenceMatcher(None, wanted, have, autojunk=False).ratio()
        if score > best_score:
            best, best_score = sentence, score
    return best if best_score >= threshold else None


def compare_with_sources(text: str, evidence: list[dict]) -> list[dict]:
    """Sets every sentence that cites a source beside that source. Instant, and never a guess."""
    sources = {e["id"]: e["text"] for e in evidence}
    out = []
    for sentence in sentences(text):
        tag = next((c for c in citations(sentence) if c in sources), None)
        if not tag:
            continue
        figures, printed = _figures(sentence), _figures(sources[tag])
        said, source = set(tokens(_CITATION.sub("", sentence))), set(tokens(sources[tag]))
        shared = len(said & source)
        if figures - printed:
            status, note = "not_covered", "The source does not print this figure."
        elif figures and shared >= 2:
            status, note = "supported", "The figure is printed in the source."
        elif shared >= 3 and shared >= 0.4 * len(said):
            status, note = "supported", "The source uses the same words."
        else:
            status, note = "not_covered", "The source is on this subject but does not say this in so many words."
        out.append({"quote": sentence, "status": status, "note": note, "evidence_id": tag if status == "supported" else ""})
    return out
