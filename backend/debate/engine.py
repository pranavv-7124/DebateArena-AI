"""Runs one debate from motion to verdict and records it as a list of events.

The event list is the single source of truth: the live screen, the saved
replay and the exported transcript are all read from it.
"""

import asyncio
import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import aclosing

from backend.agents import prompts
from backend.agents.runtime import AgentError
from backend.config import settings
from backend.debate import scoring
from backend.debate.flow import OTHER, FlowSheet
from backend.debate.formats import FORMATS, Phase, Turn
from backend.debate.people import PEOPLE, card, guest
from backend.debate.parsing import (
    citations, clean_speech, find_quote, headline, sentences, split_points, tokens, unsourced_figures,
)
from backend.debate.repair import LiveTidy, first_line, short_title, tidy
from backend.schemas import Analysis, Ballot, Brief, DebateRequest, FactCheck, QuickAnalysis

SPEECHES = {"constructive", "rebuttal", "closing"}
MOODS = ("unmoved", "amused", "annoyed", "impressed", "worried")


class Debate:
    def __init__(self, request: DebateRequest, runtime, research) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.request = request
        self.format = FORMATS[request.format]
        self.people = {"pro": PEOPLE[request.pro_person], "con": PEOPLE[request.con_person]}
        if request.human:
            self.people[request.human] = guest(request.your_name or "You")
        self.names = {side: person["name"] for side, person in self.people.items()}
        self.runtime = runtime
        self.research = research
        self.created_at = time.time()
        self.status = "running"
        self.events: list[dict] = []
        self.votes: dict[str, str] = {}
        self.motion = request.topic
        self.brief: dict = {}
        self.evidence: list[dict] = []
        self.flow = FlowSheet()
        self.turns: list[dict] = []
        self.records = {side: {} for side in ("pro", "con")}
        self.verdict: dict | None = None
        self._changed = asyncio.Condition()
        self._waiting: tuple[str, asyncio.Future] | None = None
        self.task: asyncio.Task | None = None

    # ---- events -------------------------------------------------------------

    async def emit(self, type_: str, **data) -> None:
        async with self._changed:
            self.events.append({"type": type_, **data})
            self._changed.notify_all()

    async def follow(self, start: int = 0) -> AsyncIterator[tuple[int, dict]]:
        """Yields every event from `start`, then waits for new ones."""
        index = start
        while True:
            async with self._changed:
                await self._changed.wait_for(
                    lambda: len(self.events) > index or self.status != "running"
                )
                batch = self.events[index:]
            if not batch:
                return
            for event in batch:
                yield index, event
                index += 1

    def log(self) -> list[dict]:
        """The event list without the word-by-word stream, for saving."""
        return [e for e in self.events if e["type"] not in ("delta", "status", "say")]

    # ---- run ----------------------------------------------------------------

    async def run(self) -> None:
        try:
            await self._run()
            self.status = "done"
            await self.emit("done")
        except asyncio.CancelledError:
            self.status = "stopped"
            await self.emit("error", message="This debate was stopped.", hint="")
        except AgentError as error:
            self.status = "failed"
            await self.emit("error", message=str(error), hint=error.hint)
        except Exception as error:  # keep the server alive, tell the person
            self.status = "failed"
            await self.emit("error", message="The debate stopped unexpectedly.", hint=str(error)[:240])

    async def _run(self) -> None:
        await self.emit(
            "setup",
            id=self.id,
            topic=self.request.topic,
            format={"id": self.format.id, "name": self.format.name},
            phases=[
                {"id": p.id, "title": p.title, "turns": len(p.turns)} for p in self.format.phases
            ],
            human=self.request.human,
            people={side: card(person) for side, person in self.people.items()},
            rigor=self.request.rigor,
            model=(self.request.model or settings.model).split("/", 1)[-1],
        )
        await self._prepare()
        for phase in self.format.phases:
            await self.emit("phase", id=phase.id, title=phase.title)
            await self._run_phase(phase)
        await self._judge()

    async def _prepare(self) -> None:
        await self.emit("status", text="The moderator is framing the motion")
        raw = ""
        async for piece in self.runtime.stream(
            "moderator", prompts.SPEAKER, prompts.brief_task(self.request.topic),
            max_tokens=190, temperature=0.3, examples=prompts.EXAMPLES,
        ):
            raw += piece
        brief = self._read_brief(raw)
        self.brief = brief.model_dump()
        self.motion = brief.motion
        await self.emit(
            "brief",
            motion=self.motion,
            **{k: self.brief[k] for k in ("context", "definitions", "pro_burden", "con_burden", "key_question")},
        )
        if self.request.research:
            await self.emit("status", text="Finding sources both sides can cite")
            pairs = zip(self.brief["pro_queries"][:3], self.brief["con_queries"][:3])
            queries = [q for pair in pairs for q in pair]
            try:
                self.evidence = await self.research([self.motion, *queries])
            except Exception:
                self.evidence = []
        await self.emit("evidence", items=self.evidence, searched=self.request.research)

    def _read_brief(self, raw: str) -> Brief:
        """Reads the labelled lines. Anything missing gets a plain stand-in, so a debate always starts."""
        topic = self.request.topic.rstrip("?. ")

        def line(label: str, default: str = "") -> str:
            match = re.search(rf"^\W*{label}\W*:\s*(.+)$", raw, flags=re.I | re.M)
            value = re.sub(r"[*_\"“”]", "", match.group(1)).strip() if match else ""
            return value if len(value) > 3 else default

        def titles(label: str) -> list[str]:
            return [t.strip(" .") for t in re.split(r"[;,|]", line(label)) if t.strip(" .")][:2]

        return Brief(
            motion=line("MOTION", topic).rstrip("?. "), context="",
            pro_burden=line("PRO MUST SHOW", "Why this is right."), con_burden=line("CON MUST SHOW", "Why this is wrong."),
            key_question=line("QUESTION", f"{topic}?"),
            pro_queries=titles("SEARCH PRO") or [" ".join(tokens(topic)[:4])], con_queries=titles("SEARCH CON"),
        )

    async def _run_phase(self, phase: Phase) -> None:
        question = ""
        for turn in phase.turns:
            if turn.kind == "floor":
                question = await self._floor_question(phase, turn)
                continue
            text = await self._take_turn(phase, turn, question if turn.kind == "answer" else "")
            if turn.kind == "question":
                question = text

    # ---- one turn -----------------------------------------------------------

    async def _take_turn(self, phase: Phase, turn: Turn, question: str) -> str:
        side = turn.side
        turn_id = f"t{len(self.turns) + 1}"
        human = self.request.human == side
        await self.emit(
            "turn_start", id=turn_id, phase=phase.id, side=side, kind=turn.kind,
            title=turn.title, human=human,
        )
        if human:
            text = await self._wait_for_human(turn_id, turn, question)
        else:
            text = await self._speak(turn_id, turn, question)

        points = (
            self.flow.add_speech(turn_id, side, turn.kind, text) if turn.kind in SPEECHES else []
        )
        known = {e["id"] for e in self.evidence}
        cited = citations(text)
        fake = [c for c in cited if c not in known]
        loose = unsourced_figures(text, self.evidence, self.motion) if turn.kind != "question" else []
        record = {
            "id": turn_id, "phase": phase.id, "side": side, "kind": turn.kind,
            "title": turn.title, "human": human, "text": text,
        }
        self.turns.append(record)
        self._count(side, "cited", len(set(cited) & known))
        self._count(side, "fake_citations", len(fake))
        self._count(side, "unsourced_figures", len(loose))
        self._count(side, "answered", sum(p["role"] == "answer" for p in points))
        await self.emit(
            "turn_end", **record, points=points, citations=cited, fake_citations=fake,
            unsourced=loose, flow=self.flow.snapshot(), floor=scoring.floor_share(self.records),
        )
        if turn.kind in ("constructive", "rebuttal"):
            await self._react(turn_id, OTHER[side], text)
        return text

    def _count(self, side: str, key: str, amount: int) -> None:
        self.records[side][key] = self.records[side].get(key, 0) + amount

    # What one person says is built from short passages, each doing a single job.
    # Every sentence is released as soon as it is safe to say, so on a slow
    # computer people hear the start of a speech while its end is being written.

    async def _speak(self, turn_id: str, turn: Turn, question: str) -> str:
        side, name, other = turn.side, self.names[turn.side], self.names[OTHER[turn.side]]
        jobs: list[tuple[str, str, str, int]] = []  # heading, label of the first line, task, words
        text = ""
        if turn.kind == "constructive":
            heard = any(t["side"] == OTHER[side] for t in self.turns)
            count = max(2, round(turn.words / 45))
            covered: list[str] = []
            for i in range(count):
                task = prompts.point_task(name, other, side, self.brief[f"{side}_burden"], covered, heard, i == count - 1, turn.brief)
                text = await self._passage(turn_id, turn, "", "POINT", task, turn.words // count, text)
                covered = [p["title"] for p in split_points(text)]
            return self._spoken(text)
        if turn.kind == "rebuttal":
            targets = self.flow.targets(side)
            for i, thread in enumerate(targets):
                said = " ".join(self.flow.words.get(thread["id"], thread["title"]).split())
                task = prompts.answer_point_task(name, other, side, said, bool(i))
                jobs.append((f"{thread['id']}: ", "HOLE", task, turn.words // max(1, len(targets))))
        elif turn.kind == "question":
            last = next((t["text"] for t in reversed(self.turns) if t["side"] == OTHER[side]), "")
            asked = [t["text"] for t in self.turns if t["side"] == side and t["kind"] == "question"]
            task = prompts.question_task(name, other, " ".join(sentences(last)[-4:]), turn.brief, asked)
            jobs.append(("", "", task, turn.words))
        elif turn.kind == "answer":
            audience = any(t["side"] == "floor" and t["text"] == question for t in self.turns)
            asker = "Someone in the audience" if audience else other
            jobs.append(("", "DECISION", prompts.reply_task(name, asker, side, question), turn.words))
        if not jobs:  # a closing, or a rebuttal with nothing on the sheet to answer
            missed = [t["title"] for t in self.flow.unanswered(OTHER[side])]
            jobs.append(("", "", prompts.closing_task(name, other, side, self.brief["key_question"], missed), turn.words))
        for heading, label, task, words in jobs:
            text = await self._passage(turn_id, turn, heading, label, task, words, text)
        return self._spoken(text)

    @staticmethod
    def _spoken(text: str) -> str:
        if not text.strip():
            raise AgentError("The model returned an empty speech.", "Try again, or use a larger model.")
        return text.strip()

    async def _passage(self, turn_id: str, turn: Turn, heading: str, label: str, task: str, words: int, before: str) -> str:
        """Generates one passage, saying it sentence by sentence. Returns the turn's text so far."""
        side, asking = turn.side, turn.kind == "question"
        prompt = self._stage() + task + " " + prompts.length(words, self.evidence)
        how = dict(
            names=self.names, side=side, facts=self._facts(),
            sources={e["id"]: e["text"] for e in self.evidence},
        )
        earlier = "\n".join([*(t["text"] for t in self.turns if t["side"] == side), before])
        state = {"text": before, "held": "", "started": False}

        async def say(pieces: list[str], thought: str, last: bool = False) -> None:
            """Sends sentences out in breaths of a natural length."""
            state["held"] = " ".join([state["held"], *pieces]).strip()
            if not state["held"] or (len(state["held"]) < 45 and not last):
                return
            if state["started"]:
                out = " " + state["held"]
            else:
                title = heading
                if label in ("HOLE", "POINT"):
                    title += short_title(thought) or headline(state["held"])
                out = ("\n\n" if before else "") + (f"## {title}\n" if title else "") + state["held"]
                state["started"] = True
            state["held"] = ""
            state["text"] += out
            await self.emit("say", id=turn_id, side=side, text=out)

        raw = thought = body = ""
        for attempt in range(2):
            live = LiveTidy(**how, examples=prompts.EXAMPLE_TEXT, earlier=earlier)
            raw = ""
            stream = self.runtime.stream(
                f"{side}_{turn.kind}", prompts.SPEAKER, prompt, max_tokens=int(words * 1.6) + 30,
                temperature=0.75 if not attempt else 0.5, examples=prompts.EXAMPLES,
            )
            async with aclosing(stream):
                async for piece in stream:
                    raw += piece
                    if label and "\n" not in raw.strip():
                        continue
                    thought, body = first_line(raw, label) if label else ("", raw)
                    if not asking:
                        await say(live.feed(body), thought)
                        if live.words >= words * 1.25:
                            break  # long enough: stop the model instead of waiting for it
            thought, body = first_line(raw, label) if label else ("", raw)
            rest = live.feed(body or thought, finished=True)
            if asking:
                rest = [next((q for q in rest if q.endswith("?")), " ".join(rest))]
            await say(rest, thought, last=True)
            if state["started"]:
                return state["text"]
        # Everything was cut twice over: an imperfect line is better than silence.
        await say([tidy(body or thought, **how) or clean_speech(body, self.names[side])], thought, last=True)
        return state["text"]

    def _stage(self) -> str:
        return prompts.stage(self.motion, self.people, self.brief, self.evidence, self.transcript())

    def _facts(self) -> str:
        """Everything a figure may legitimately come from."""
        spoken = " ".join(t["text"] for t in self.turns if t["human"])
        return " ".join([self.motion, *(e["text"] for e in self.evidence), spoken])

    async def _check_facts(self, turn_id: str, side: str, text: str) -> None:
        await self.emit("status", text="Checking that speech against the sources")
        try:
            result = await self.runtime.structured(
                "fact_checker", prompts.CHECKER, prompts.checker_prompt(text, self.evidence), FactCheck
            )
        except AgentError:
            return  # a failed check must not end the debate, and nothing is claimed
        known = {e["id"] for e in self.evidence}
        claims, seen = [], set()
        for claim in result.claims[:4]:
            spoken = find_quote(claim.quote, text)
            if not spoken or spoken in seen:
                continue
            seen.add(spoken)
            source = claim.evidence_id.strip("[] ").upper()
            # A ruling without a real source behind it does not count as a ruling.
            status = claim.status if source in known else "not_covered"
            claims.append({
                "quote": spoken, "status": status, "note": claim.note,
                "evidence_id": source if status != "not_covered" else "",
            })
        for status in ("supported", "contradicted"):
            self._count(side, status, sum(c["status"] == status for c in claims))
        await self.emit("check", id=turn_id, claims=claims, floor=scoring.floor_share(self.records))

    async def _react(self, turn_id: str, side: str, speech: str) -> None:
        """The line that slips out of the listener. Judges never see it."""
        if self.request.human == side:
            return
        me, them = self.names[side], self.names[OTHER[side]]
        try:
            raw = await self._line(f"{side}_reaction", self._stage() + prompts.reaction_task(me, them), 32)
        except AgentError as error:
            if not error.unreadable:
                raise
            return
        mood, line = first_line(raw, "MOOD")
        mood = next((m for m in MOODS if m in mood.lower()), "unmoved")
        line = re.sub(r"[*“”\"]", "", clean_speech(line.split("\n")[0], me)).strip()
        if 1 < len(line.split()) <= 14 and line not in prompts.EXAMPLE_TEXT:
            await self.emit("reaction", id=turn_id, side=side, mood=mood, line=line)

    async def _line(self, name: str, prompt: str, max_tokens: int) -> str:
        raw = ""
        async for piece in self.runtime.stream(
            name, prompts.SPEAKER, prompt, max_tokens=max_tokens, temperature=0.8, examples=prompts.EXAMPLES
        ):
            raw += piece
        return raw.strip()

    # ---- people -------------------------------------------------------------

    async def _wait(self, turn_id: str, seconds: float) -> str:
        future = asyncio.get_running_loop().create_future()
        self._waiting = (turn_id, future)
        try:
            return await asyncio.wait_for(future, seconds)
        finally:
            self._waiting = None

    async def _wait_for_human(self, turn_id: str, turn: Turn, question: str) -> str:
        await self.emit(
            "await_human", id=turn_id, kind=turn.kind, title=turn.title, side=turn.side,
            words=turn.words, question=question, seconds=settings.human_turn_seconds,
            open_points=[{"id": p["id"], "title": p["title"]} for p in self.flow.unanswered(turn.side)],
        )
        try:
            return clean_speech(await self._wait(turn_id, settings.human_turn_seconds))
        except asyncio.TimeoutError:
            raise AgentError("The debate closed because no speech arrived in time.", "Start it again when you are ready.")

    async def _floor_question(self, phase: Phase, turn: Turn) -> str:
        turn_id = f"t{len(self.turns) + 1}"
        await self.emit("turn_start", id=turn_id, phase=phase.id, side="floor", kind="floor",
                        title=turn.title, human=True)
        seconds = settings.listening_seconds if self.request.voice else settings.floor_question_seconds
        await self.emit("await_human", id=turn_id, kind="floor", title=turn.title, side="floor",
                        words=turn.words, question="", seconds=seconds, open_points=[])
        try:
            text = (await self._wait(turn_id, seconds)).strip()
        except asyncio.TimeoutError:
            text = ""
        human = bool(text)
        if not text:
            async for piece in self.runtime.stream(
                "audience", prompts.FLOOR, f"MOTION: {self.motion}\n\n{self.transcript()}", max_tokens=120
            ):
                text += piece
                await self.emit("delta", id=turn_id, text=piece)
            text = clean_speech(text)
        record = {"id": turn_id, "phase": phase.id, "side": "floor", "kind": "floor",
                  "title": turn.title, "human": human, "text": text}
        self.turns.append(record)
        await self.emit("turn_end", **record, points=[], citations=[], fake_citations=[], unsourced=[],
                        flow=self.flow.snapshot(), floor=scoring.floor_share(self.records))
        return text

    def answer(self, turn_id: str, text: str) -> None:
        """Hands a person's words to the turn that is waiting for them."""
        if not self._waiting or self._waiting[0] != turn_id or self._waiting[1].done():
            raise LookupError("That turn is not waiting for you any more.")
        self._waiting[1].set_result(text)

    # ---- judging ------------------------------------------------------------

    def transcript(self, order: tuple[str, str] | None = None) -> str:
        """The debate as text, with names.

        `order` gives the judges' version: one side first within each round, and
        PRO and CON in place of names, so a name cannot sway a ballot.
        """
        turns = self.turns
        if order:
            turns = []
            for phase in self.format.phases:
                group = [t for t in self.turns if t["phase"] == phase.id]
                if all(t["kind"] in SPEECHES for t in group):
                    group.sort(key=lambda t: order.index(t["side"]))
                turns += group
        name = {"floor": "AUDIENCE", **(prompts.NAME if order else {s: f"{n}, {prompts.NAME[s]}" for s, n in self.names.items()})}
        blocks = []
        for turn in turns:
            text = turn["text"]
            if turn["kind"] == "constructive":
                text = self._number_points(turn["id"], text)
            if order:
                text = self._blind(text)
            blocks.append(f"{name[turn['side']]} ({turn['title'].lower()}):\n{text}")
        return "\n\n".join(blocks)

    def _blind(self, text: str) -> str:
        for side, person in self.people.items():
            for known_as in (person["full"], person["name"]):
                text = re.sub(rf"\b{re.escape(known_as)}\b", prompts.NAME[side], text)
        return text

    def _named(self, text: str) -> str:
        """Puts the names back once the ballots are in."""
        if self.request.human and self.names[self.request.human] == "You":
            return text
        for side, name in self.names.items():
            text = re.sub(rf"\b(?:the )?{prompts.NAME[side]}(?: side| speaker)?\b", lambda _m, n=name: n, text)
        return text

    def _number_points(self, turn_id: str, text: str) -> str:
        """Adds P1/C1 tags to headings so agents can refer to a point by number."""
        for thread in (t for t in self.flow.threads if t["turn_id"] == turn_id):
            title = re.escape(thread["title"])
            tagged, count = re.subn(
                rf"^([#\s*\d.)]*)({title})", lambda m, t=thread: f"{m.group(1)}{t['id']}: {m.group(2)}",
                text, count=1, flags=re.M,
            )
            text = tagged if count else f"{text}\n({thread['id']} = {thread['title']})"
        return text

    def _notes(self) -> str:
        lines = []
        for side in ("pro", "con"):
            r, name = self.records[side], prompts.NAME[side]
            dropped = self.flow.dropped_by(side)
            lines.append(
                f"- {name}: {r.get('cited', 0)} source citations, {r.get('supported', 0)} claims confirmed by sources, "
                f"{r.get('contradicted', 0)} contradicted, {r.get('fake_citations', 0)} citations to sources that do not exist, "
                f"left unanswered: {', '.join(dropped) or 'nothing'}"
            )
        return "\n".join(lines)

    async def _judge(self) -> None:
        repliers = {t["side"] for t in self.turns if t["kind"] in ("rebuttal", "closing", "answer")}
        self.flow.close(repliers)
        for side in ("pro", "con"):
            self.records[side]["dropped"] = len(self.flow.dropped_by(side))
        await self.emit("judging", flow=self.flow.snapshot())

        # Checked here rather than after each speech, so nobody waits in silence for it.
        if self.request.rigor == "full" and self.evidence:
            for turn in self.turns:
                if turn["kind"] in SPEECHES:
                    await self._check_facts(turn["id"], turn["side"], turn["text"])

        panel = scoring.JUDGES if self.request.rigor == "full" else {"solo": scoring.SOLO}
        notes = self._notes()
        # One order at a time: the three judges then share a single reading of the debate.
        readings: dict[str, list[dict]] = {key: [] for key in panel}
        for n, order in enumerate((("pro", "con"), ("con", "pro"))):
            for key, judge in panel.items():
                again = ", now with the sides swapped" if n else ""
                await self.emit("status", text=f"The {judge['name'].lower()} is reading the debate{again}")
                try:
                    readings[key].append(await self._read(judge, order, notes))
                except AgentError as error:
                    if not error.unreadable:
                        raise
        # A judge who never handed in a readable ballot does not vote.
        ballots = [
            scoring.merge_orders(key, judge, readings[key][0], readings[key][-1])
            for key, judge in panel.items() if readings[key]
        ]
        if not ballots:
            raise AgentError("None of the judges gave a readable ballot.", "Try again, or use a larger model.")
        decision = scoring.decide(ballots, self.records)
        for ballot in ballots:
            ballot["reason"] = self._named(ballot["reason"])
            await self.emit("ballot", **ballot)
        # The result goes out at once. The written reasons follow while people take it in.
        self.verdict = {**decision, "analysis": None}
        await self.emit("verdict", **self.verdict, records=self.records, flow=self.flow.snapshot())
        await self._part(decision["winner"])
        self.verdict["analysis"] = await self._analyse(decision)
        await self.emit("analysis", **self.verdict["analysis"])

    async def _read(self, judge: dict, order: tuple[str, str], notes: str) -> dict:
        ballot = await self.runtime.structured(
            judge["name"], prompts.JUDGE,
            prompts.judge_prompt(self.motion, order, self.transcript(order), notes, judge), Ballot, max_tokens=220,
        )
        reason = ballot.reason
        for word, side in (("first", order[0]), ("second", order[1])):
            reason = re.sub(rf"\b(?:the\s+)?{word}(?:\s+side|\s+speaker)\b", prompts.NAME[side], reason, flags=re.I)
        return {order[0]: ballot.first.model_dump(), order[1]: ballot.second.model_dump(), "reason": reason}

    async def _part(self, winner: str) -> None:
        """What they say to each other on the way out."""
        try:
            raw = await self._line("farewell", self._stage() + prompts.farewell_task(self.names, winner), 90)
        except AgentError as error:
            if not error.unreadable:
                raise
            return
        lines = {}
        for side, name in self.names.items():
            match = re.search(rf"^\W*{re.escape(name)}\W*:\s*(.+)$", raw, flags=re.I | re.M)
            said = clean_speech(match.group(1), name) if match else ""
            lines[side] = "" if self.request.human == side else re.sub(r"[*“”\"]", "", said).strip()
        if any(lines.values()):
            await self.emit("farewell", **lines)

    async def _analyse(self, decision: dict) -> dict:
        winner = prompts.NAME[decision["winner"]]
        votes, score = decision["votes"], decision["score"]
        result = (
            f"{winner} wins. Judges: PRO {votes['pro']}, CON {votes['con']}. "
            f"Average score: PRO {score['pro']}, CON {score['con']}."
        )
        full = self.request.rigor == "full"
        try:
            written = await self.runtime.structured(
                "analyst", prompts.ANALYST if full else prompts.QUICK_ANALYST,
                prompts.analyst_prompt(self.motion, self.transcript(), result, self.names),
                Analysis if full else QuickAnalysis, max_tokens=900 if full else 260,
            )
            analysis = Analysis(**written.model_dump()).model_dump()
        except AgentError:
            analysis = Analysis(summary=result, decisive_issue="").model_dump()
        for side in ("pro", "con"):
            analysis[f"strongest_{side}"] = analysis[f"strongest_{side}"] or self._best_line(side)
        for key in ("summary", "decisive_issue", "common_ground", "advice_pro", "advice_con"):
            analysis[key] = self._named(analysis[key])
        # Keep only quotes that were really spoken, by the side they are pinned on.
        spoken = {s: "\n".join(t["text"] for t in self.turns if t["side"] == s) for s in ("pro", "con")}
        for key in ("strongest_pro", "weakest_pro", "strongest_con", "weakest_con"):
            analysis[key] = find_quote(analysis[key], spoken[key[-3:]]) or ""
        kept = []
        for fallacy in analysis["fallacies"][:3]:
            if quote := find_quote(fallacy["quote"], spoken[fallacy["side"]]):
                kept.append({**fallacy, "quote": quote})
        analysis["fallacies"] = kept
        return analysis

    def _best_line(self, side: str) -> str:
        """The clearest sourced sentence someone said, for when nobody picked one."""
        said = [q for t in self.turns if t["side"] == side for q in sentences(t["text"]) if 9 <= len(q.split()) <= 34]
        return max(said, key=lambda q: (bool(citations(q)), len(set(tokens(q)))), default="")

    # ---- saving -------------------------------------------------------------

    def summary(self) -> dict:
        v = self.verdict or {}
        return {
            "id": self.id, "motion": self.motion, "format": self.format.id, "format_name": self.format.name,
            "created_at": self.created_at, "status": self.status, "human": self.request.human,
            "winner": v.get("winner"), "score": v.get("score"), "votes": self.votes,
            "names": self.names,
        }


__all__ = ["Debate"]
