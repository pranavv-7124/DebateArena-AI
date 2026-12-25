"""Runs one debate from motion to verdict and records it as a list of events.

The event list is the single source of truth: the live screen, the saved
replay and the exported transcript are all read from it.
"""

import asyncio
import re
import time
import uuid
from collections.abc import AsyncIterator

from backend.agents import prompts
from backend.agents.runtime import AgentError
from backend.config import settings
from backend.debate import scoring
from backend.debate.flow import OTHER, FlowSheet
from backend.debate.formats import FORMATS, Phase, Turn
from backend.debate.people import PEOPLE, card, guest
from backend.debate.parsing import (
    citations, clean_speech, find_quote, headline, sentences, similarity, tokens, unsourced_figures,
)
from backend.debate.repair import first_line, short_title, tidy
from backend.schemas import (
    Analysis, Ballot, Brief, Case, CasePoint, DebateRequest, FactCheck, Farewell, Reaction, StanceCheck,
)

SPEECHES = {"constructive", "rebuttal", "closing"}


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
        self.cases: dict[str, list[dict]] = {}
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
        return [e for e in self.events if e["type"] not in ("delta", "status")]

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
        try:
            brief = await self.runtime.structured(
                "moderator", prompts.MODERATOR, prompts.moderator_prompt(self.request.topic), Brief, max_tokens=450
            )
        except AgentError as error:
            if not error.unreadable:
                raise
            brief = self._plain_brief()
        self.brief = brief.model_dump()
        self.motion = brief.motion.strip().rstrip("?.") or self.request.topic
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

    def _plain_brief(self) -> Brief:
        """A usable brief when the moderator cannot produce one."""
        topic = self.request.topic.rstrip("?.")
        return Brief(
            motion=topic, context="", pro_burden="Show that this is right.", con_burden="Show that this is wrong.",
            key_question=f"{topic}?", pro_queries=[" ".join(tokens(topic)[:4])],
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
        if turn.kind in SPEECHES and self.request.rigor == "full" and self.evidence:
            await self._check_facts(turn_id, side, text)
        return text

    def _count(self, side: str, key: str, amount: int) -> None:
        self.records[side][key] = self.records[side].get(key, 0) + amount

    # What one person says is built from passages of about 60 words. Each passage
    # does a single job, which even a small model can do well.

    async def _speak(self, turn_id: str, turn: Turn, question: str) -> str:
        checkable = self.request.rigor == "full" and turn.kind in ("constructive", "closing", "answer")
        text = ""
        for attempt in range(2):
            text = await self._compose(turn_id, turn, question, retry=bool(attempt))
            if not text:
                if attempt:
                    raise AgentError("The model returned an empty speech.", "Try again, or use a larger model.")
                continue
            if attempt or not checkable:
                break
            verdict = await self.runtime.structured(
                "stance_check", prompts.STANCE_SYSTEM,
                prompts.stance_prompt(self.motion, text), StanceCheck, max_tokens=60,
            )
            if verdict.stance == ("for" if turn.side == "pro" else "against") or (
                verdict.stance == "unclear" and turn.kind == "answer"
            ):
                break
            self.cases.pop(turn.side, None)
            await self.emit("turn_reset", id=turn_id, reason="That drifted off its side, so it is being said again.")
        return text

    async def _compose(self, turn_id: str, turn: Turn, question: str, retry: bool) -> str:
        side, name, other = turn.side, self.names[turn.side], self.names[OTHER[turn.side]]
        jobs: list[tuple[str, str, str, int]] = []  # heading, label of the first line, task, words
        if turn.kind == "constructive":
            points = await self._case(turn)
            heard = any(t["side"] == OTHER[side] for t in self.turns)
            for i, point in enumerate(points):
                task = prompts.point_task(name, other, side, point, [p["claim"] for p in points[:i]],
                                          heard, i == len(points) - 1, turn.brief)
                jobs.append((point["claim"], "", task, turn.words // len(points)))
        elif turn.kind == "rebuttal":
            targets = self.flow.targets(side)
            for i, thread in enumerate(targets):
                said = " ".join(self.flow.words.get(thread["id"], thread["title"]).split())
                task = prompts.answer_point_task(name, other, side, said, bool(i))
                jobs.append((f"{thread['id']}: ", "HOLE", task, turn.words // max(1, len(targets))))
        elif turn.kind == "question":
            last = next((t["text"] for t in reversed(self.turns) if t["side"] == OTHER[side]), "")
            said = " ".join(sentences(last)[-4:])
            jobs.append(("", "", prompts.question_task(
                name, other, said, turn.brief, [t["text"] for t in self.turns if t["side"] == side and t["kind"] == "question"]), turn.words))
        elif turn.kind == "answer":
            asker = "Someone in the audience" if self.turns[-1]["side"] == "floor" or any(
                t["side"] == "floor" and t["text"] == question for t in self.turns) else other
            jobs.append(("", "DECISION", prompts.reply_task(name, asker, side, question), turn.words))
        if not jobs:  # a closing, or a rebuttal with nothing on the sheet to answer
            missed = [t["title"] for t in self.flow.unanswered(OTHER[side])]
            jobs.append(("", "", prompts.closing_task(name, other, side, self.brief["key_question"], missed), turn.words))

        passages: list[str] = []
        for heading, label, task, words in jobs:
            spoken = await self._passage(turn_id, turn, heading, label, task, max(words, 45), passages, retry)
            if spoken:
                passages.append(spoken)
        return "\n\n".join(passages)

    async def _passage(self, turn_id, turn: Turn, heading: str, label: str, task: str, words: int,
                       before: list[str], retry: bool) -> str:
        side = turn.side
        asking = turn.kind == "question"
        prompt = self._stage() + task + " " + prompts.length(words, self.evidence)
        earlier = "\n".join([*(t["text"] for t in self.turns if t["side"] == side), *before])
        best, spare = ("", ""), ""
        for attempt in range(2):
            if heading and not label and not attempt:
                await self.emit("delta", id=turn_id, text=f"{chr(10) * 2 if before else ''}## {heading}\n")
            raw, shown = "", 0
            async for piece in self.runtime.stream(
                f"{side}_{turn.kind}", prompts.SPEAKER, prompt, max_tokens=int(words * 2.1) + 45,
                temperature=0.5 if retry or attempt else 0.75, examples=prompts.EXAMPLES,
            ):
                raw += piece
                if attempt:
                    continue
                if label:  # the thinking line stays off the screen; the hole becomes the heading
                    if "\n" not in raw.strip():
                        continue
                    thought, body = first_line(raw, label)
                    if not shown and heading and thought:
                        await self.emit("delta", id=turn_id, text=f"{chr(10) * 2 if before else ''}## {heading}{thought}\n")
                else:
                    body = raw
                if len(body) > shown:
                    await self.emit("delta", id=turn_id, text=body[shown:])
                    shown = len(body)
            thought, body = first_line(raw, label) if label else ("", raw)
            body = tidy(
                body or thought, names=self.names, side=side, facts=self._facts(), sources={e["id"]: e["text"] for e in self.evidence},
                examples=prompts.EXAMPLE_TEXT, earlier=earlier,
            )
            if asking:
                body = next((s for s in sentences(body) if s.endswith("?")), body)
            if len(body.split()) > len(best[1].split()):
                best = (thought, body)
            spare = spare or raw
            if len(body.split()) >= (6 if asking else 22):
                break
        thought, body = best
        if not body:  # everything was cut: a repeated line is better than silence
            thought, body = first_line(spare, label) if label else ("", spare)
            body = tidy(body or thought, names=self.names, side=side, facts=self._facts(),
                        sources={e["id"]: e["text"] for e in self.evidence}) or clean_speech(body, self.names[side])
        if not body:
            return ""
        if label == "HOLE":
            heading += short_title(thought) or headline(body)
        return f"## {heading}\n{body}" if heading else body

    async def _case(self, turn: Turn) -> list[dict]:
        """What someone jots down before standing up: three points, each tied to a source."""
        side = turn.side
        if side not in self.cases:
            await self.emit("status", text=f"{self.names[side]} is preparing")
            try:
                case = await self.runtime.structured(
                    f"{side}_case", prompts.SPEAKER,
                    self._stage() + prompts.case_task(
                        self.names[side], side, self.brief[f"{side}_burden"], self.evidence, turn.brief),
                    Case, max_tokens=420, temperature=0.6, examples=prompts.EXAMPLES, speaker=True,
                )
            except AgentError as error:
                if not error.unreadable:
                    raise
                case = Case(points=[
                    CasePoint(claim=self.brief[f"{side}_burden"], why="Argue it from everyday life."),
                    CasePoint(claim=self.brief["key_question"], why=f"Answer it {prompts.STANCE[side]} the motion."),
                ])
            known, points = {e["id"] for e in self.evidence}, []
            for point in case.points:
                item = point.model_dump()
                item["source"] = item["source"].strip("[] ").upper()
                if item["source"] not in known:
                    item["source"] = "none"
                item["claim"] = re.sub(r"\s*\[[^\]]*\]", "", item["claim"]).strip().rstrip(".")
                if not any(similarity(item["claim"], p["claim"]) > 0.7 for p in points):
                    points.append(item)
            self.cases[side] = points
        return self.cases[side]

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
        me = self.people[side]
        if self.request.human == side:
            return
        try:
            reaction = await self.runtime.structured(
                "reaction", prompts.REACTION.format(**me, them=self.names[OTHER[side]]),
                prompts.reaction_prompt(self.names[OTHER[side]], speech), Reaction,
                max_tokens=90, temperature=0.8,
            )
        except AgentError:
            return
        line = clean_speech(reaction.line, me["name"]).strip('"“” ')
        if line and len(line.split()) <= 16:
            await self.emit("reaction", id=turn_id, side=side, mood=reaction.mood, line=line)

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
        await self.emit("status", text="Writing the decision")
        analysis = await self._analyse(decision)
        self.verdict = {**decision, "analysis": analysis}
        await self.emit("verdict", **self.verdict, records=self.records, flow=self.flow.snapshot())
        await self._part(decision["winner"])

    async def _read(self, judge: dict, order: tuple[str, str], notes: str) -> dict:
        ballot = await self.runtime.structured(
            judge["name"], prompts.JUDGE,
            prompts.judge_prompt(self.motion, order, self.transcript(order), notes, judge), Ballot, max_tokens=320,
        )
        reason = ballot.reason
        for word, side in (("first", order[0]), ("second", order[1])):
            reason = re.sub(rf"\b(?:the\s+)?{word}(?:\s+side|\s+speaker)\b", prompts.NAME[side], reason, flags=re.I)
        return {order[0]: ballot.first.model_dump(), order[1]: ballot.second.model_dump(), "reason": reason}

    async def _part(self, winner: str) -> None:
        """What they say to each other on the way out."""
        fill = {f"{s}_{k}": self.people[s].get(k, "") for s in ("pro", "con") for k in ("full", "name", "role", "manner")}
        try:
            words = await self.runtime.structured(
                "farewell", prompts.FAREWELL.format(**fill),
                f"MOTION: {self.motion}\n{self.names[winner]} WON.\n\n{self.transcript()}", Farewell,
                max_tokens=220, temperature=0.8,
            )
        except AgentError:
            return
        lines = {s: clean_speech(getattr(words, s), self.names[s]).strip('"“” ') for s in ("pro", "con")}
        if self.request.human:
            lines[self.request.human] = ""
        if any(lines.values()):
            await self.emit("farewell", **lines)

    async def _analyse(self, decision: dict) -> dict:
        winner = prompts.NAME[decision["winner"]]
        votes, score = decision["votes"], decision["score"]
        result = (
            f"{winner} wins. Judges: PRO {votes['pro']}, CON {votes['con']}. "
            f"Average score: PRO {score['pro']}, CON {score['con']}."
        )
        try:
            analysis = (
                await self.runtime.structured(
                    "analyst", prompts.ANALYST,
                    prompts.analyst_prompt(self.motion, self.transcript(), result, self.names), Analysis, max_tokens=1200,
                )
            ).model_dump()
        except AgentError:
            analysis = Analysis(summary=result, decisive_issue="").model_dump()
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
