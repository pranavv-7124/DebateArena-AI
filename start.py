"""One command to run DebateArena: python start.py"""

import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from threading import Timer

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
URL = "http://127.0.0.1:8000"


def newest(folder: Path) -> float:
    return max((f.stat().st_mtime for f in folder.rglob("*") if f.is_file()), default=0)


def build_interface() -> None:
    built = FRONTEND / "dist" / "index.html"
    if built.exists() and built.stat().st_mtime >= newest(FRONTEND / "src"):
        return
    npm = shutil.which("npm")
    if not npm:
        sys.exit("Node.js is needed once to build the interface: https://nodejs.org")
    if not (FRONTEND / "node_modules").exists():
        subprocess.run([npm, "install"], cwd=FRONTEND, check=True)
    subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True)


def get_voices() -> None:
    from backend import voice

    if voice.available() or "--no-voice" in sys.argv:
        return
    print("Downloading the voices once (about 200 MB). To skip: python start.py --no-voice")
    try:
        voice.download()
    except Exception as error:
        print(f"The voices could not be downloaded, so your browser's own voices will be used. {error}")


if __name__ == "__main__":
    try:
        import uvicorn
    except ImportError:
        sys.exit("Install the Python packages first: pip install -r requirements.txt")
    build_interface()
    get_voices()
    Timer(1.5, webbrowser.open, [URL]).start()
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000)
