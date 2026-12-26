<h1 align="center">DebateArena AI</h1>

<p align="center">
Two people with very different tempers argue any motion, out loud, with real sources.<br>
They are AI characters. So are the three judges who decide. Or take a side yourself.
</p>

<p align="center">
<a href="https://debatearena-ai.vercel.app"><b>Watch a debate now: debatearena-ai.vercel.app</b></a><br>
The site plays a recorded debate with voices. Debates on your own motion run on your computer.
</p>

<p align="center">
  <img src="docs/screenshots/demo.gif" width="900" alt="Arjun and Meera on the home screen, the debate opening, Arjun speaking, and Meera winning">
</p>

<p align="center">
  <img src="https://github.com/pranavv-7124/DebateArena-AI/actions/workflows/checks.yml/badge.svg" alt="Checks">
</p>

## Meet the speakers

<img src="docs/screenshots/cast.png" alt="The cast: portraits with names, ages, jobs and short biographies">

Twelve characters, from a retired judge in Mumbai to a chef in Milan. Each has a background, a way of talking, a blind spot and a voice of their own. They use each other's names, admit when a point lands, mutter when it doesn't, and have a last word together before they leave the stage. The people are invented; nobody is based on a real person.

**They speak.** Voices are made on your own computer with the open [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) model, so nothing is sent to a speech service. Words appear as they are said and lips follow the sound. Each speech is written in one go and heard while it is still being written, and the other person's reply is prepared as they listen, so nobody stops halfway through a thought.

**They keep up on a laptop without a graphics card.** Speakers, audience and judges share one conversation with the model, so it never has to read the debate again from the start. The app measures how fast the model writes. If that is no faster than people talk, speeches get shorter and the verdict comes from two short scorecards.

## The debate

Speeches stream in as they are written. Citations open their source, claims that match their source are underlined in green, and claims the evidence contradicts get a red wave. The **flow sheet** on the right does what competitive debaters do on paper: it follows every point, who answered it, and which ones were dropped. The short line under a speech is the other person's reaction.

<img src="docs/screenshots/debate.png" alt="A rebuttal with a contradicted claim marked, next to the flow sheet">

## The verdict

You vote before the debate and again at the end, before you see the result, so you find out whether it changed your mind.

<img src="docs/screenshots/verdict.png" alt="Meera wins, 7.4 to 6.5, with her portrait and the scores for each criterion">

<img src="docs/screenshots/judges.png" alt="Three ballots with reasons, and the best lines from each side">

## Six ways to argue

<img src="docs/screenshots/formats.png" alt="Quickfire, Oxford, Cross-examination, Lincoln–Douglas, Parliamentary and Socratic formats, drawn as sequences of turns">

Formats are data, so a new one is a list of turns in [`formats.py`](backend/debate/formats.py) and never touches the engine.

## What makes the answers more accurate

Small local models drift, invent statistics and favour whoever they read first. Each problem has a specific countermeasure, and wherever possible the check is plain code rather than another model.

| Problem | What DebateArena does |
|---|---|
| Vague, generic speeches | Each person names their points before making them, tied to a source and to someone it affects, and imitates worked examples of good debating. |
| Sources that wander off topic | Passages must match the motion itself, not only the search that found them. |
| Rebuttals that miss the point | The engine picks the opposing argument and quotes it. The speaker must name the hole in it before saying a word of the reply. |
| Dodged questions | The speaker commits to a decision first, then explains it and what it costs. |
| Invented facts | Passages are retrieved from Wikipedia, ranked with BM25 and numbered before anyone speaks. A sentence with a statistic found in no source is cut, even when it is written in words ("sixty percent"). |
| Misplaced sources | A source tag is moved to the sentence that uses the source, or removed if none does. |
| Overstated evidence | Every cited sentence is set beside its source: are the figures printed there, and does it say the same thing? With Gemini, a fact-checking agent also looks for contradictions. |
| Switching sides | A sentence that asks for a vote for the other side is never spoken. |
| Judges favouring the first speaker | The debate is scored twice, once with each side named first. Scores are averaged, and a judge who flips is marked as unreliable. |
| Judges swayed by who is speaking | With Gemini, names are removed from the transcript the judges read. Local models skip this to save a full second reading. |
| Invented quotes in the verdict | Each quote is matched to the transcript and removed if nobody said it. |
| Scores that do not add up | The winner, deductions and confidence are calculated in code. In a dead heat, the side proposing the motion loses, as in real debating. |
| A model that gets stuck | Every step has a second try and a plain fallback, so one bad reply does not end the debate. |

These reduce errors; they do not remove them. A green mark means the sentence matches a retrieved passage, not that the claim is beyond doubt. With a local model, the three judges weigh the same scorecards in their own way instead of reading separately.

## More to try

- **Argue against the AI.** Type or dictate your speeches, tap an opposing point to answer it, and get advice from the judges.
- **Ask from the floor.** In the Oxford format you put one question to both sides.
- **Cast it your way.** Put any two characters on stage, on either side. Tap a portrait to hear them.
- **Replay anything.** Finished debates are saved, with pause, speed and skip.
- **Take it with you.** Save the verdict as a picture or the whole debate as a transcript.

## How it works

```mermaid
flowchart LR
    T[Your topic] --> M[Moderator<br>motion, terms, burdens]
    M --> R[Research<br>numbered sources]
    R --> S[Two people<br>or one and you]
    S --> C{Checks<br>stance, citations, facts}
    C --> F[Flow sheet]
    F --> S
    F --> J[Three judges<br>each reads both orders]
    J --> V[Verdict<br>calculated in code]
    S -.-> K[Voices<br>and lip-sync]
```

The engine records a debate as a list of events. The live screen, the replay and the transcript are all read from that one list, streamed to the browser with server-sent events.

| Part | Built with |
|---|---|
| Agents | Google ADK, Gemma 3 through Ollama, or Gemini |
| Voices | Kokoro through ONNX Runtime, with the browser's voices as a fallback |
| Engine and API | Python, FastAPI, Pydantic, SQLite |
| Interface | React, Vite, Framer Motion |

```text
backend/
  agents/      running agents, and every prompt in one file
  debate/      engine, cast, formats, flow sheet, repair, scoring
  research/    Wikipedia search and passage ranking
  tests/       full debates through ADK against a scripted Ollama
frontend/src/
  components/  screens
  lib/         event reducer, performer, voices, text marking, export
```

## Run it

You need Python 3.11+, Node.js 20.19+ and [Ollama](https://ollama.com).

```bash
ollama pull gemma3:4b
pip install -r requirements.txt
python start.py
```

The first start builds the interface and downloads the voices (about 200 MB), then opens `http://127.0.0.1:8000`. Add `--no-voice` to skip the download. Without Ollama you can still watch the built-in sample, which was written by hand from real sources.

Any model installed in Ollama can be picked on the home page. For stronger debaters that are quick on any computer, put a Gemini API key in `.env` (see `.env.example`) and Gemini joins the list.

Run the tests with `python -m pytest` and, in `frontend`, `npm test`.

## License

Free to use, change and share under the [MIT License](LICENSE).
