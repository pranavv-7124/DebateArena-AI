"""Records the sample debate with the cast's voices. Needs the voice model and ffmpeg.

    python -m backend.samples.record
"""

import json
import subprocess

from backend import voice
from backend.config import ROOT

OUT = ROOT / "frontend" / "public" / "voice"


def main() -> None:
    listing = subprocess.run(
        ["node", "scripts/voice-lines.mjs"], cwd=ROOT / "frontend", check=True, capture_output=True, text=True, encoding="utf-8"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for number, (person, text) in enumerate(json.loads(listing.stdout), 1):
        name = f"{number:03}-{person}.mp3"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", "-", "-b:a", "48k", str(OUT / name)],
            input=voice.say(person, text), check=True,
        )
        manifest[f"{person}|{text}"] = name
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(manifest)} lines recorded")


if __name__ == "__main__":
    main()
