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
from backend.debate.flow import FlowSheet
from backend.debate.formats import FORMATS, Phase, Turn
from backend.debate.parsing import citations, clean_speech, find_quote, unsourced_figures
from backend.schemas import Analysis, Ballot, Brief, DebateRequest, FactCheck, StanceCheck

SPEECHES = {"constructive", "rebuttal", "closing"}


class Debate:
    def __init__(self, request: DebateRequest, runtime, research) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.request = request
        self.format = FORMATS[request.format]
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
            styles={"pro": self.request.pro_style, "con": self.request.con_style},
            rigor=self.request.rigor,
            model=settings.model.split("/", 1)[-1],
        )
        await self._prepare()
        for phase in self.format.phases:
            await self.emit("phase", id=phase.id, title=phase.title)
            await self._run_phase(phase)
        await self._judge()

    async def _prepare(self) -> None:
        await self.emit("status", text="The moderator is framing the motion")
        brief = await self.runtime.structured(
            "moderator", prompts.MODERATOR, prompts.moderator_prompt(self.request.topic), Brief
        )
        self.brief = brief.model_dump()
        self.motion = brief.motion.strip().rstrip("?") or self.request.topic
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
        if turn.kind in SPEECHES and self.request.rigor == "full" and self.evidence:
            await self._check_facts(turn_id, side, text)
        return text

    def _count(self, side: str, key: str, amount: int) -> None:
        self.records[side][key] = self.records[side].get(key, 0) + amount

    async def _speak(self, turn_id: str, turn: Turn, question: str) -> str:
        correction = ""
        system = prompts.speaker_system(
            turn.side, self.request.pro_style if turn.side == "pro" else self.request.con_style
        )
        checkable = turn.kind in SPEECHES and self.request.rigor == "full"
        for attempt in range(2):
            prompt = prompts.speaker_prompt(
                motion=self.motion, brief=self.brief, side=turn.side, turn=turn,
                evidence=self.evidence, transcript=self.transcript(),
                open_points=self.flow.unanswered(turn.side), question=question, correction=correction,
            )
            raw = ""
            async for piece in self.runtime.stream(
                f"{turn.side}_{turn.kind}", system, prompt,
                max_tokens=int(turn.words * 2.6) + 60, temperature=0.7 if not attempt else 0.4,
            ):
                raw += piece
                await self.emit("delta", id=turn_id, text=piece)
            text = clean_speech(raw)
            if not text:
                correction = "Your last reply was empty. Give the speech."
                continue
            if attempt or not checkable:
                return text
            verdict = await self.runtime.structured(
                "stance_check", prompts.STANCE_SYSTEM,
                prompts.stance_prompt(self.motion, text), StanceCheck, max_tokens=60,
            )
            wanted = "for" if turn.side == "pro" else "against"
            if verdict.stance == wanted:
                return text
            correction = (
                f"Your last draft did not clearly argue {wanted.upper()} the motion. "
                f"Every point and the final sentence must argue {wanted.upper()} it."
            )
            await self.emit("turn_reset", id=turn_id, reason="The first draft drifted off its side, so it is being redone.")
        if not text:
            raise AgentError("The model returned an empty speech.", "Try again, or use a larger model.")
        return text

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
        await self.emit("await_human", id=turn_id, kind="floor", title=turn.title, side="floor",
                        words=turn.words, question="", seconds=settings.floor_question_seconds, open_points=[])
        try:
            text = (await self._wait(turn_id, settings.floor_question_seconds)).strip()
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
        """The debate as text. `order` puts one side first within each round of speeches."""
        turns = self.turns
        if order:
            turns = []
            for phase in self.format.phases:
                group = [t for t in self.turns if t["phase"] == phase.id]
                if all(t["kind"] in SPEECHES for t in group):
                    group.sort(key=lambda t: order.index(t["side"]))
                turns += group
        name = {"pro": "PRO", "con": "CON", "floor": "AUDIENCE"}
        blocks = []
        for turn in turns:
            text = turn["text"]
            if turn["kind"] == "constructive":
                text = self._number_points(turn["id"], text)
            blocks.append(f"{name[turn['side']]} ({turn['title'].lower()}):\n{text}")
        return "\n\n".join(blocks)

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
        ballots = []
        for key, judge in panel.items():
            await self.emit("status", text=f"{judge['name']} is reading the debate in both orders")
            readings = await asyncio.gather(
                *(self._read(judge, order, notes) for order in (("pro", "con"), ("con", "pro")))
            )
            ballots.append(scoring.merge_orders(key, judge, *readings))
        decision = scoring.decide(ballots, self.records)
        for ballot in ballots:
            await self.emit("ballot", **ballot)
        await self.emit("status", text="Writing the decision")
        analysis = await self._analyse(decision)
        self.verdict = {**decision, "analysis": analysis}
        await self.emit("verdict", **self.verdict, records=self.records, flow=self.flow.snapshot())

    async def _read(self, judge: dict, order: tuple[str, str], notes: str) -> dict:
        ballot = await self.runtime.structured(
            judge["name"], prompts.judge_system(judge),
            prompts.judge_prompt(self.motion, order, self.transcript(order), notes), Ballot,
        )
        reason = ballot.reason
        for word, side in (("first", order[0]), ("second", order[1])):
            reason = re.sub(rf"\b(?:the\s+)?{word}(?:\s+side|\s+speaker)\b", prompts.NAME[side], reason, flags=re.I)
        return {order[0]: ballot.first.model_dump(), order[1]: ballot.second.model_dump(), "reason": reason}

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
                    prompts.analyst_prompt(self.motion, self.transcript(), result), Analysis, max_tokens=1200,
                )
            ).model_dump()
        except AgentError:
            analysis = Analysis(summary=result, decisive_issue="").model_dump()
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
        }


__all__ = ["Debate"]
