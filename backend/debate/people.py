"""The cast. people.json is shared with the interface, so a person is defined once."""

import json
from pathlib import Path

PEOPLE: dict[str, dict] = {
    p["id"]: p for p in json.loads(Path(__file__).with_name("people.json").read_text(encoding="utf-8"))
}

# Voices for the lines that belong to neither speaker.
HALL = {
    "moderator": {"blend": {"bf_emma": 1.0}, "speed": 0.98, "lang": "en-gb"},
    "audience": {"blend": {"am_puck": 1.0}, "speed": 1.03, "lang": "en-gb"},
}


def voice_of(person: str) -> dict | None:
    if person in PEOPLE:
        return PEOPLE[person]["voice"]
    return HALL.get(person)


def card(person: dict) -> dict:
    """What the screen and the saved debate need to know about someone."""
    return {k: person[k] for k in ("id", "name", "full", "role", "city")}


def guest(name: str) -> dict:
    return {"id": "you", "name": name, "full": name, "role": "Challenger", "city": "", "age": 0, "manner": "a guest at the table"}
