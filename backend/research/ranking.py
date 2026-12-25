"""Splits articles into passages and ranks them with BM25."""

import math
import re
from collections import Counter

from backend.debate.parsing import tokens

_CUT = re.compile(r"\n==+\s*(?:See also|References|Notes|Further reading|External links|Bibliography|Sources)\s*==+", re.I)


def passages(article: str, size: int = 85) -> list[str]:
    body = _CUT.split(article)[0]
    out: list[str] = []
    for block in re.split(r"\n\s*==+[^=\n]+==+\s*\n|\n{1,}", body):
        words, chunk = 0, []
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", block.strip()):
            chunk.append(sentence)
            words += len(sentence.split())
            if words >= size:
                out.append(" ".join(chunk))
                words, chunk = 0, []
        if words >= 20:
            out.append(" ".join(chunk))
    return out


def bm25(query: str, documents: list[str], k1: float = 1.4, b: float = 0.6) -> list[float]:
    docs = [Counter(tokens(d)) for d in documents]
    if not docs:
        return []
    lengths = [sum(d.values()) or 1 for d in docs]
    average = sum(lengths) / len(lengths)
    scores = [0.0] * len(docs)
    for term in set(tokens(query)):
        containing = sum(term in d for d in docs)
        if not containing:
            continue
        idf = math.log(1 + (len(docs) - containing + 0.5) / (containing + 0.5))
        for i, doc in enumerate(docs):
            tf = doc[term]
            if tf:
                scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[i] / average))
    return scores


def select(queries: list[str], pool: list[dict], limit: int = 8, per_page: int = 2, subject: str = "") -> list[dict]:
    """Takes the best passage for each query in turn, so both sides get sources.

    With a `subject`, passages that match a query but wander off the motion are left out:
    a stray source drags the whole debate with it.
    """
    if subject:
        fit = bm25(subject, [f"{p['title']} {p['title']} {p['text']}" for p in pool])
        bar = 0.4 * max(fit, default=0)
        pool = [p for p, score in zip(pool, fit) if score >= bar and score > 0]
    texts = [p["text"] for p in pool]
    ranked = []
    for query in queries:
        scores = bm25(query, texts)
        order = sorted(range(len(pool)), key=lambda i: -scores[i])
        ranked.append([i for i in order if scores[i] > 0])
    chosen: list[int] = []
    pages: Counter = Counter()
    while len(chosen) < limit and any(ranked):
        for order in ranked:
            while order:
                i = order.pop(0)
                if i not in chosen and pages[pool[i]["url"]] < per_page:
                    chosen.append(i)
                    pages[pool[i]["url"]] += 1
                    break
            if len(chosen) >= limit:
                break
    return [pool[i] for i in chosen]
