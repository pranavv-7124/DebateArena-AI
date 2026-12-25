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
    as_statement, citations, clean_speech, compare_with_sources, find_quote, headline, sentences, tokens, unsourced_figures,
)
from backend.debate.repair import LiveTidy, first_line, short_title, tidy
from backend.schemas import Analysis, Ballot, Brief, DebateRequest, FactCheck, QuickAnalysis

SPEECHES = {"constructive", "rebuttal", "closing"}
# On a computer that writes no faster than people talk, everybody is a little briefer.
BRIEFER = {"constructive": 0.67, "rebuttal": 0.75, "closing": 0.75, "answer": 0.8}
ORDERS = (("pro", "con"), ("con", "pro"))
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
        raw, search = "", None
        async for piece in self.runtime.stream(
            "moderator", prompts.SPEAKER, prompts.brief_task(self.request.topic),
            max_tokens=170, temperature=0.3, examples=prompts.EXAMPLES,
        ):
            raw += piece
            # The search terms come first, so the search runs while the rest is being written.
            if self.request.research and search is None and re.search(r"SEARCH CON\W*:.*\n", raw, re.I):
                search = asyncio.create_task(self._find_evidence(self._read_brief(raw)))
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
            self.evidence = await (search or self._find_evidence(brief))
        await self.emit("evidence", items=self.evidence, searched=self.request.research)

    async def _find_evidence(self, brief: Brief) -> list[dict]:
        pairs = zip(brief.pro_queries[:3], brief.con_queries[:3])
        try:
            return await self.research([brief.motion, *(q for pair in pairs for q in pair)])
        except Exception:
            return []

    def _read_brief(self, raw: str) -> Brief:
        """Reads the labelled lines. Anything missing gets a plain stand-in, so a debate always starts."""
        topic = self.request.topic.rstrip("?. ")
        asked = self.request.topic.strip().endswith("?") or re.match(r"(?:should|is|are|do|does|did|can|could|will|would|has|have|was|were|which|what|who|why|how)\b", topic, re.I)

        def line(label: str, default: str = "") -> str:
            match = re.search(rf"^\W*{label}\W*:\s*(.+)$", raw, flags=re.I | re.M)
            value = re.sub(r"[*_\"“”]", "", match.group(1)).strip() if match else ""
            return value if len(value) > 3 else default

        def titles(label: str) -> list[str]:
            return [t.strip(" .") for t in re.split(r"[;,|]", line(label)) if t.strip(" .")][:2]

        return Brief(
            # A statement is argued exactly as it was typed. Only a question is turned into one.
            motion=as_statement(line("MOTION", topic) if asked else topic), context="",
            pro_burden=line("FOR SAYS"), con_burden=line("AGAINST SAYS"),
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
        if self.runtime.local and self.evidence and turn.kind in SPEECHES:
            await self._post_check(turn_id, side, compare_with_sources(text, self.evidence))
        # A muttered line costs as long as a sentence. Someone short of time gets on with the reply.
        if turn.kind in ("constructive", "rebuttal") and not self.runtime.slow:
            await self._react(turn_id, OTHER[side], text)
        return text

    def _count(self, side: str, key: str, amount: int) -> None:
        self.records[side][key] = self.records[side].get(key, 0) + amount

    # A speech is written in one go, so there is never a pause in the middle of it.
    # Its first line is the plan: one point, or one flaw, for each paragraph.
    # Every sentence is released as soon as it is safe to say, so on a slow
    # computer people hear the start of a speech while its end is being written.

    async def _speak(self, turn_id: str, turn: Turn, question: str) -> str:
        side, name, other = turn.side, self.names[turn.side], self.names[OTHER[turn.side]]
        words = round(turn.words * BRIEFER.get(turn.kind, 1)) if self.runtime.slow else turn.words
        targets = self.flow.targets(side) if turn.kind == "rebuttal" else []
        if turn.kind == "constructive":
            heard = any(t["side"] == OTHER[side] for t in self.turns)
            count = max(2, round(words / 45))
            label, refs = "POINTS", [""] * count
            task = prompts.points_task(name, other, side, self.brief[f"{side}_burden"] or f"the motion is {'right' if side == 'pro' else 'wrong'}.", count, heard, turn.brief)
        elif targets:
            said = [" ".join(self.flow.words.get(t["id"], t["title"]).split()) for t in targets]
            label, refs = "HOLES", [f"{t['id']}: " for t in targets]
            task = prompts.answers_task(name, other, side, said)
        elif turn.kind == "question":
            last = next((t["text"] for t in reversed(self.turns) if t["side"] == OTHER[side]), "")
            asked = [t["text"] for t in self.turns if t["side"] == side and t["kind"] == "question"]
            label, refs = "", []
            task = prompts.question_task(name, other, " ".join(sentences(last)[-4:]), turn.brief, asked)
        elif turn.kind == "answer":
            audience = any(t["side"] == "floor" and t["text"] == question for t in self.turns)
            label, refs = "DECISION", []
            task = prompts.reply_task(name, "Someone in the audience" if audience else other, side, question)
        else:  # a closing, or a rebuttal with nothing on the sheet to answer
            missed = [t["title"] for t in self.flow.unanswered(OTHER[side])]
            label, refs = "ANSWER", []
            task = prompts.closing_task(name, other, side, self.brief["key_question"], missed)
        return self._spoken(await self._write(turn_id, turn, label, refs, task, words))

    @staticmethod
    def _spoken(text: str) -> str:
        if not text.strip():
            raise AgentError("The model returned an empty speech.", "Try again, or use a larger model.")
        return text.strip()

    async def _write(self, turn_id: str, turn: Turn, label: str, refs: list[str], task: str, words: int) -> str:
        """Generates one speech and says it sentence by sentence. Each entry in `refs` is a headed part."""
        side, asking = turn.side, turn.kind == "question"
        prompt = self._stage() + task + " " + prompts.length(words, self.evidence)
        how = dict(
            names=self.names, side=side, facts=self._facts(),
            sources={e["id"]: e["text"] for e in self.evidence}, examples=prompts.EXAMPLE_TEXT,
        )
        earlier = "\n".join(t["text"] for t in self.turns if t["side"] == side)
        share = words / max(1, len(refs))
        text = held = ""
        part, spoken = 0, 0  # the part being said, and how many words of it are out

        async def say(pieces: list[str], titles: list[str], last: bool = False) -> None:
            """Sends sentences out in breaths of a natural length."""
            nonlocal text, held, spoken
            held = " ".join([held, *pieces]).strip()
            if not held or (len(held) < 45 and not last):
                return
            out = " " + held
            if not spoken:
                title = ""
                if refs:
                    title = refs[part] + (short_title(titles[part]) if part < len(titles) else headline(held))
                out = ("\n\n" if text else "") + (f"## {title}\n" if title else "") + held
            spoken += len(held.split())
            held = ""
            text += out
            await self.emit("say", id=turn_id, side=side, text=out)

        titles: list[str] = []
        body = ""
        for attempt in range(2):
            raw = body = ""
            tidies: list[LiveTidy] = []

            async def feed(finished: bool = False) -> None:
                """Hands each paragraph's new sentences on, moving to the next heading with the next paragraph."""
                nonlocal part, spoken
                paragraphs = [p for p in re.split(r"\n+", body) if p.strip()] or [""]
                for i in range(max(0, len(tidies) - 1), len(paragraphs)):
                    while len(tidies) <= i:
                        tidies.append(LiveTidy(**how, earlier="\n".join([earlier, text, held])))
                    done = finished or i < len(paragraphs) - 1
                    fresh = tidies[i].feed(paragraphs[i], finished=done)
                    if asking:
                        fresh = [next((q for q in fresh if q.endswith("?")), " ".join(fresh))] if done else []
                    for sentence in fresh:
                        # A new paragraph starts the next point. So does running well past this one's share.
                        if part + 1 < len(refs) and ((i > part and spoken >= 12) or spoken >= share * 1.3):
                            await say([], titles, last=True)
                            part, spoken = part + 1, 0
                        await say([sentence], titles)
                    if done:
                        await say([], titles, last=True)

            stream = self.runtime.stream(
                f"{side}_{turn.kind}", prompts.SPEAKER, prompt, max_tokens=int(words * 1.6) + 30 + 8 * len(refs),
                temperature=0.5 if attempt else 0.75, examples=prompts.EXAMPLES,
            )
            async with aclosing(stream):
                async for piece in stream:
                    raw += piece
                    if label and "\n" not in raw.strip():
                        continue
                    thought, body = first_line(raw, label) if label else ("", raw)
                    titles = [t for t in (t.strip(" .") for t in thought.split(";")) if t]
                    await feed()
                    if sum(t.words for t in tidies) >= words * 1.25:
                        break  # long enough: stop the model instead of waiting for it
            thought, body = first_line(raw, label) if label else ("", raw)
            body = body or thought
            if ends := re.match(r"(.*[.!?][\"'”’)]*)(?:\s*\[E\d+\])?\s", body + " ", flags=re.S):
                body = body[: ends.end()]  # the length limit can fall in the middle of a sentence
            await feed(finished=True)
            if text and turn.kind == "closing" and not re.search(r"\bvot(?:e|ing)\b", text, re.I):
                await say([f"Vote {'for' if side == 'pro' else 'against'} this motion."], titles, last=True)
            if text:
                return text
        # Everything was cut twice over: an imperfect line is better than silence.
        await say([tidy(body, **how, earlier=earlier) or clean_speech(body, self.names[side])], titles, last=True)
        return text

    def _stage(self) -> str:
        return prompts.stage(self.motion, self.people, self.brief, self.evidence, self.transcript())

    def _facts(self) -> str:
        """Everything a figure may legitimately come from."""
        spoken = " ".join(t["text"] for t in self.turns if t["human"])
        return " ".join([self.motion, *(e["text"] for e in self.evidence), spoken])

    async def _check_facts(self, turn_id: str, side: str, text: str) -> None:
        """A second model's reading of the sources, for hosted models that can do it alongside everything else."""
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
        await self._post_check(turn_id, side, claims)

    async def _post_check(self, turn_id: str, side: str, claims: list[dict]) -> None:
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

    async def _line(self, name: str, prompt: str, max_tokens: int, temperature: float = 0.8) -> str:
        raw = ""
        async for piece in self.runtime.stream(
            name, prompts.SPEAKER, prompt, max_tokens=max_tokens, temperature=temperature, examples=prompts.EXAMPLES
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
        # Somebody else's question is written while you think of yours, so nobody waits for it.
        spare = asyncio.create_task(self._line("audience", self._stage() + prompts.floor_task(self.names), 50))
        try:
            text = (await self._wait(turn_id, seconds)).strip()
        except asyncio.TimeoutError:
            text = ""
        human = bool(text)
        try:
            if not text:
                text = self._one_question(await spare)
        except AgentError as error:
            if not error.unreadable:
                raise
            text = f"{self.brief['key_question'].rstrip('?')}?"
        finally:
            spare.cancel()
        record = {"id": turn_id, "phase": phase.id, "side": "floor", "kind": "floor",
                  "title": turn.title, "human": human, "text": text}
        self.turns.append(record)
        await self.emit("turn_end", **record, points=[], citations=[], fake_citations=[], unsourced=[],
                        flow=self.flow.snapshot(), floor=scoring.floor_share(self.records))
        return text

    @staticmethod
    def _one_question(raw: str) -> str:
        said = sentences(re.sub(r"^\W*QUESTION\W+|[*“”\"]", "", clean_speech(raw), flags=re.I))
        return next((q for q in said if q.endswith("?")), " ".join(said[:2]))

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

    def _notes(self, names: dict[str, str] = prompts.NAME) -> str:
        lines = []
        for side in ("pro", "con"):
            r, name = self.records[side], names[side]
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

        panel = scoring.JUDGES if self.request.rigor == "full" else {"solo": scoring.SOLO}
        await self.emit("status", text="The judges are reading the debate" if len(panel) > 1 else "The judge is reading the debate")
        readings = await (self._scorecards(panel) if self.runtime.local else self._panel(panel))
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
        if self.runtime.slow:
            self.verdict["analysis"] = await self._goodbye(decision)
        else:
            await self._part(decision["winner"])
            self.verdict["analysis"] = await self._analyse(decision)
        await self.emit("analysis", **self.verdict["analysis"])

    async def _panel(self, panel: dict) -> dict[str, list[dict]]:
        """Hosted models: every judge reads both orders separately, and all of them at the same time."""
        if self.request.rigor == "full" and self.evidence:
            await asyncio.gather(*(
                self._check_facts(t["id"], t["side"], t["text"]) for t in self.turns if t["kind"] in SPEECHES
            ))
        notes = self._notes()

        async def one(judge: dict, order: tuple[str, str]) -> dict | None:
            try:
                return await self._read(judge, order, notes)
            except AgentError as error:
                if not error.unreadable:
                    raise
                return None

        jobs = [(key, one(judge, order)) for order in ORDERS for key, judge in panel.items()]
        cards = await asyncio.gather(*(job for _, job in jobs))
        return {key: [c for (k, _), c in zip(jobs, cards) if k == key and c] for key in panel}

    async def _scorecards(self, panel: dict) -> dict[str, list[dict]]:
        """Local models: one short scorecard per reading order, which each judge then weighs in their own way.

        It continues the speakers' conversation, so the debate does not have to be read again.
        """
        cards = []
        for order in ORDERS:
            for _ in range(2):
                try:
                    raw = await self._line("judges", self._stage() + prompts.scorecard_task(self.names, order, self._notes(self.names)), 120, 0.2)
                except AgentError as error:
                    if not error.unreadable:
                        raise
                    continue
                if card := scoring.read_card(raw, order):
                    cards.append(card)
                    break
        return {
            key: [{"pro": c["pro"], "con": c["con"], "reason": scoring.card_reason(c, judge)} for c in cards]
            for key, judge in panel.items()
        }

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
        await self._last_words(raw)

    async def _last_words(self, raw: str) -> None:
        lines = {}
        for side, name in self.names.items():
            match = re.search(rf"^\W*{re.escape(name)}\W*:\s*(.+)$", raw, flags=re.I | re.M)
            said = re.sub(r"\s*\([^)]*\)?", "", clean_speech(match.group(1), name)) if match else ""
            if quoted := re.match(r"\s*[“\"]([^“”\"]{8,})[”\"]", said):
                said = quoted.group(1).rstrip(",") + ("." if quoted.group(1).endswith(",") else "")  # leaves out "she said, smiling"
            said = re.sub(r"[*“”\"]", "", said)
            said = re.sub(r",?\s+(?:she|he|they) (?:said|says|replied|replies|adds|added|sighed|laughed|smiled)\b.*$", ".", said, flags=re.I).strip()
            # A line that names its own speaker, or was said before, is a quotation and not a goodbye.
            stale = name in said or (len(said) > 25 and said.rstrip(".!?") in self.transcript())
            lines[side] = "" if self.request.human == side or stale else said
        if any(lines.values()):
            await self.emit("farewell", **lines)

    @staticmethod
    def _result(decision: dict, names: dict[str, str]) -> str:
        votes, score = decision["votes"], decision["score"]
        return (
            f"{names[decision['winner']]} wins. Judges: {names['pro']} {votes['pro']}, {names['con']} {votes['con']}. "
            f"Average score: {names['pro']} {score['pro']}, {names['con']} {score['con']}."
        )

    async def _goodbye(self, decision: dict) -> dict:
        """The reasons and the last words in one short answer, for computers that write slowly."""
        result = self._result(decision, self.names)
        raw = ""
        try:
            raw = await self._line("judges", self._stage() + prompts.goodbye_task(self.names, decision["winner"], result), 130, 0.7)
        except AgentError as error:
            if not error.unreadable:
                raise
        await self._last_words(raw)
        why, issue = (re.search(rf"^\W*{label}\W*:\s*(.+)$", raw, flags=re.I | re.M) for label in ("WHY", "ISSUE"))
        clean = lambda m: re.sub(r"\s*\[E[^\]]*\]|[*“”\"]", "", m.group(1)).strip() if m else ""
        analysis = Analysis(summary=clean(why) or result, decisive_issue=clean(issue).rstrip(".")).model_dump()
        analysis["fallacies"] = None  # nobody looked for any, which is not the same as finding none
        for side in ("pro", "con"):
            analysis[f"strongest_{side}"] = self._best_line(side)
        return analysis

    async def _analyse(self, decision: dict) -> dict:
        result = self._result(decision, prompts.NAME)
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
