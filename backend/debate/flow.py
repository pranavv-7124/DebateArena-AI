"""The flow sheet: which point was answered, which was defended, which was dropped."""

from backend.debate.parsing import similarity, split_points

OTHER = {"pro": "con", "con": "pro"}
LETTER = {"pro": "P", "con": "C"}


class FlowSheet:
    def __init__(self) -> None:
        self.threads: list[dict] = []
        self.words: dict[str, str] = {}  # what was said for each point

    def _find(self, ref: str | None) -> dict | None:
        return next((t for t in self.threads if t["id"] == ref), None)

    def _count(self, side: str) -> int:
        return sum(t["side"] == side for t in self.threads)

    def add_speech(self, turn_id: str, side: str, kind: str, text: str) -> list[dict]:
        """Files a speech on the sheet. Returns its points with what each one did."""
        filed = []
        for point in split_points(text)[:6]:
            entry = {"title": point["title"], "ref": None, "role": "point"}
            target = self._find(point["ref"]) or self._match(point, side)
            if kind == "constructive" and self._count(side) < 5 and not (
                target and target["side"] == OTHER[side] and point["ref"]
            ):
                thread = {
                    "id": f"{LETTER[side]}{self._count(side) + 1}",
                    "side": side,
                    "title": point["title"],
                    "turn_id": turn_id,
                    "replies": [],
                    "status": "open",
                }
                self.threads.append(thread)
                self.words[thread["id"]] = point["body"]
                entry.update(ref=thread["id"], role="new")
            elif target:
                role = "answer" if target["side"] != side else "defence"
                target["replies"].append(
                    {"turn_id": turn_id, "side": side, "title": point["title"], "role": role}
                )
                target["status"] = "answered" if role == "answer" else (
                    "defended" if target["status"] == "answered" else target["status"]
                )
                entry.update(ref=target["id"], role=role)
            filed.append(entry)
        return filed

    def _match(self, point: dict, side: str) -> dict | None:
        """No reference given, so look for the opposing point with the closest wording."""
        text = f"{point['title']} {point['body']}"
        scored = [
            (similarity(t["title"], text), t) for t in self.threads if t["side"] == OTHER[side]
        ]
        score, best = max(scored, key=lambda s: s[0], default=(0.0, None))
        return best if score >= 0.5 else None

    def close(self, answered_by: set[str]) -> None:
        """Marks unanswered points as dropped, for sides that had a chance to reply."""
        for thread in self.threads:
            if thread["status"] == "open" and OTHER[thread["side"]] in answered_by:
                thread["status"] = "dropped"

    def dropped_by(self, side: str) -> list[str]:
        return [t["id"] for t in self.threads if t["status"] == "dropped" and t["side"] == OTHER[side]]

    def unanswered(self, side: str) -> list[dict]:
        """Opposing points this side still has to deal with."""
        return [t for t in self.threads if t["side"] == OTHER[side] and t["status"] in ("open", "defended")]

    def targets(self, side: str, count: int = 2) -> list[dict]:
        """The points this side should answer next: unanswered first, best supported first."""
        theirs = [t for t in self.threads if t["side"] == OTHER[side]]
        rank = {"open": 0, "defended": 1, "answered": 2, "dropped": 0}
        theirs.sort(key=lambda t: (rank[t["status"]], "[E" not in self.words.get(t["id"], "")))
        return theirs[:count]

    def snapshot(self) -> list[dict]:
        return [{**t, "replies": [dict(r) for r in t["replies"]]} for t in self.threads]
