"""Turns ballots into a verdict. The arithmetic is code, never the model."""

import re

CRITERIA = ("reasoning", "evidence", "rebuttal", "clarity")

JUDGES = {
    "logic": {
        "name": "Logic judge",
        "focus": "whether each conclusion follows from its reasons, and whether assumptions are exposed",
        "weights": {"reasoning": 3, "evidence": 1, "rebuttal": 1, "clarity": 1},
    },
    "evidence": {
        "name": "Evidence judge",
        "focus": "whether factual claims are backed by the cited sources, and whether the sources say what is claimed",
        "weights": {"reasoning": 1, "evidence": 3, "rebuttal": 1, "clarity": 1},
    },
    "clash": {
        "name": "Clash judge",
        "focus": "who answered the other side's best points directly, and which points were left standing",
        "weights": {"reasoning": 1, "evidence": 1, "rebuttal": 3, "clarity": 1},
    },
}
SOLO = {
    "name": "Presiding judge",
    "focus": "reasoning, evidence, direct rebuttal and clarity, all equally",
    "weights": {c: 1 for c in CRITERIA},
}


def weighted(scores: dict, weights: dict) -> float:
    return sum(scores[c] * weights[c] for c in CRITERIA) / sum(weights.values())


def merge_orders(key: str, judge: dict, forward: dict, backward: dict) -> dict:
    """Combines two readings of the same debate: PRO first, then CON first.

    Language models tend to favour whichever side they read first. Averaging
    both orders cancels that, and a disagreement between them is worth showing.
    """
    pro = {c: (forward["pro"][c] + backward["pro"][c]) / 2 for c in CRITERIA}
    con = {c: (forward["con"][c] + backward["con"][c]) / 2 for c in CRITERIA}
    lean = [
        weighted(r["pro"], judge["weights"]) - weighted(r["con"], judge["weights"])
        for r in (forward, backward)
    ]
    return {
        "judge": key,
        "name": judge["name"],
        "focus": judge["focus"],
        "pro": pro,
        "con": con,
        "pro_total": round(weighted(pro, judge["weights"]), 2),
        "con_total": round(weighted(con, judge["weights"]), 2),
        "order_sensitive": lean[0] * lean[1] < 0,
        "reason": forward["reason"] if abs(lean[0]) >= abs(lean[1]) else backward["reason"],
    }


def read_card(raw: str, order: tuple[str, str]) -> dict | None:
    """Reads 'REASONING: ANA 7, BEN 6, she tied every claim to a cost' for each criterion."""
    card: dict = {order[0]: {}, order[1]: {}, "reasons": {}}
    for criterion in CRITERIA:
        line = re.search(rf"^\W*{criterion}\b[^\d\n]*(\d+)[^\d\n]*?(?:/\s*10)?[^\d\n]*(\d+)(?:\s*/\s*10)?(.*)$", raw, flags=re.I | re.M)
        if not line:
            continue
        for side, value in zip(order, line.groups()):
            card[side][criterion] = max(1, min(10, int(value)))
        card["reasons"][criterion] = line.group(3).strip(" ,.;:-–—*_()")
    found = card["reasons"]
    if len(found) < 2:
        return None
    for side in order:  # a line that went missing counts as this side's average
        average = round(sum(card[side].values()) / len(found))
        card[side] = {c: card[side].get(c, average) for c in CRITERIA}
    return card


def card_reason(card: dict, judge: dict) -> str:
    """The reason that weighed most for this judge: their own criterion first, then the widest gap."""
    gap = lambda c: abs(card["pro"][c] - card["con"][c])
    best = max(card["reasons"], key=lambda c: (bool(card["reasons"][c]), judge["weights"][c], gap(c)))
    reason = card["reasons"][best]
    return reason[:1].upper() + reason[1:] + ("." if reason else "")


def penalties(record: dict) -> list[dict]:
    """Deductions for things that can be checked, not judged."""
    rules = [
        ("fake_citations", 0.3, "Cited a source that does not exist"),
        ("contradicted", 0.3, "Made a claim its own evidence contradicts"),
        ("dropped", 0.2, "Left an opposing point unanswered"),
        ("unsourced_figures", 0.1, "Quoted a figure with no source"),
    ]
    out, budget = [], 1.0
    for key, each, label in rules:
        count = record.get(key, 0)
        points = round(min(each * count, budget), 2)
        if count and points > 0:
            budget -= points
            out.append({"label": label, "count": count, "points": points})
    return out


def _ballot_winner(ballot: dict) -> str:
    gap = ballot["pro_total"] - ballot["con_total"]
    if abs(gap) > 1e-9:
        return "pro" if gap > 0 else "con"
    for criterion in ("rebuttal", "evidence", "reasoning"):
        gap = ballot["pro"][criterion] - ballot["con"][criterion]
        if gap:
            return "pro" if gap > 0 else "con"
    # Debating convention: the side proposing the motion carries the burden of proof.
    return "con"


def decide(ballots: list[dict], records: dict[str, dict]) -> dict:
    deductions = {side: penalties(records.get(side, {})) for side in ("pro", "con")}
    off = {side: sum(p["points"] for p in deductions[side]) for side in deductions}
    for ballot in ballots:
        for side in ("pro", "con"):
            ballot[f"{side}_total"] = round(max(0.0, ballot[f"{side}_total"] - off[side]), 2)
        ballot["winner"] = _ballot_winner(ballot)

    votes = {side: sum(b["winner"] == side for b in ballots) for side in ("pro", "con")}
    winner = "pro" if votes["pro"] > votes["con"] else "con"
    score = {
        side: round(sum(b[f"{side}_total"] for b in ballots) / len(ballots), 1)
        for side in ("pro", "con")
    }
    margin = abs(score["pro"] - score["con"])
    shaky = sum(b["order_sensitive"] for b in ballots)
    unanimous = min(votes.values()) == 0
    if unanimous and margin >= 1.0 and not shaky:
        confidence = "clear"
    elif margin < 0.4 or shaky * 2 > len(ballots):
        confidence = "toss-up"
    else:
        confidence = "contested"

    return {
        "winner": winner,
        "votes": votes,
        "score": score,
        "confidence": confidence,
        "order_sensitive": shaky,
        "penalties": deductions,
        "criteria": {
            side: {c: round(sum(b[side][c] for b in ballots) / len(ballots), 1) for c in CRITERIA}
            for side in ("pro", "con")
        },
    }


def floor_share(records: dict[str, dict]) -> int:
    """How much of the floor PRO holds mid-debate, 15 to 85.

    Built only from countable things: sources cited, points answered, and errors.
    """
    def strength(r: dict) -> float:
        return (
            0.6 * r.get("cited", 0)
            + 1.0 * r.get("answered", 0)
            + 0.5 * r.get("supported", 0)
            - 1.0 * r.get("contradicted", 0)
            - 1.0 * r.get("fake_citations", 0)
            - 0.5 * r.get("unsourced_figures", 0)
        )

    gap = strength(records.get("pro", {})) - strength(records.get("con", {}))
    return round(max(15, min(85, 50 + 6 * gap)))
