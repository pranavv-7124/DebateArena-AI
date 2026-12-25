import { useCallback, useEffect, useRef, useState } from "react"
import { AnimatePresence, motion } from "framer-motion"
import { ArrowDown, FastForward, Pause, Play, SkipForward } from "lucide-react"
import { api } from "../lib/api.js"
import { soundOn } from "../lib/browser.js"
import { nameOf, peopleOf } from "../lib/people.js"
import { useDebate } from "../lib/useDebate.js"
import Face from "./Face.jsx"
import TopBar from "./TopBar.jsx"
import Speech from "./Speech.jsx"
import SidePanel from "./SidePanel.jsx"
import Desk from "./Desk.jsx"
import Verdict, { VoteCard } from "./Verdict.jsx"

function FloorBar({ share, setup }) {
  return (
    <div className="floorbar" style={{ "--share": share }} role="img" aria-label={`${nameOf(setup, "pro")} holds ${share}% of the floor`}
      title="Who is ahead so far, counted from sources cited, points answered and mistakes. The judges decide separately.">
      <span>{nameOf(setup, "pro")} {share}%</span><span className="floor-name">Floor</span><span>{100 - share}% {nameOf(setup, "con")}</span>
    </div>
  )
}

function Track({ setup, phase, turns }) {
  const at = setup.phases.findIndex((p) => p.id === phase)
  return (
    <ol className="track">
      {setup.phases.map((p, i) => {
        const done = turns.filter((t) => t.phase === p.id && !t.speaking).length
        const state = phase === "verdict" || i < at ? "past" : i === at ? "now" : ""
        return <li key={p.id} className={state} aria-current={i === at ? "step" : undefined}><span>{p.title}</span><i><b style={{ width: `${(done / p.turns) * 100}%` }} /></i></li>
      })}
      <li className={phase === "verdict" ? "now" : ""}><span>Verdict</span><i /></li>
    </ol>
  )
}

export default function Arena({ id, held }) {
  const debate = useDebate(id)
  const { state, mode, votes, vote, playing, setPlaying, speed, setSpeed, skip, reveal } = debate
  const [tab, setTab] = useState("flow")
  const [open, setOpen] = useState(false) // small screens only: the panel drops down on demand
  const [focus, setFocus] = useState(null)
  const [follow, setFollow] = useState(true)
  const [skippedBefore, setSkippedBefore] = useState(false)
  const [revealed, setRevealed] = useState(false)
  const end = useRef(null)
  const { setup, brief, turns, verdict, waiting, ballots } = state
  const motionText = brief?.motion ?? setup?.topic ?? ""
  const showVerdict = verdict && (revealed || votes.after || setup.human)

  const people = peopleOf(setup)
  const last = turns[turns.length - 1]
  const talking = (side) => state.talking === side || (!state.talking && mode === "live" && last?.speaking && last.side === side && last.text !== "")
  const pondering = (side) => last?.speaking && last.side === side && !state.talking && !waiting
  const mood = (side) => (showVerdict ? (verdict.winner === side ? "happy" : "sad") : pondering(side) ? "thinking" : state.moods[side])

  // Nobody speaks until the curtain is up.
  useEffect(() => { setPlaying(!held) }, [held, setPlaying])
  useEffect(() => { if (showVerdict) reveal() }, [showVerdict, reveal])

  // Keep the newest words in view until the reader scrolls away.
  useEffect(() => {
    const onScroll = () => { if (end.current) setFollow(end.current.getBoundingClientRect().top < innerHeight + 160) }
    const release = (e) => { if (e.deltaY < 0) setFollow(false) }
    addEventListener("wheel", release, { passive: true })
    addEventListener("scroll", onScroll, { passive: true })
    return () => { removeEventListener("wheel", release); removeEventListener("scroll", onScroll) }
  }, [])
  const length = turns.length && turns[turns.length - 1].text.length
  useEffect(() => {
    if (follow && turns.length && !showVerdict) end.current?.scrollIntoView({ block: "end" })
  }, [length, turns.length, state.judging, verdict, waiting, follow, showVerdict])
  useEffect(() => {
    if (!showVerdict) return
    const timer = setTimeout(() => document.getElementById("verdict")?.scrollIntoView({ behavior: "smooth", block: "start" }), 80)
    return () => clearTimeout(timer)
  }, [showVerdict])

  useEffect(() => {
    if (mode !== "replay") return
    const key = (e) => {
      if (e.target.closest("input, textarea, select, button, a, summary")) return
      if (e.key === " ") { e.preventDefault(); setPlaying((p) => !p) }
      if (e.key === "ArrowRight") skip("turn")
    }
    addEventListener("keydown", key)
    return () => removeEventListener("keydown", key)
  }, [mode, setPlaying, skip])

  const cite = useCallback((source) => { setTab("sources"); setOpen(true); setFocus({ id: source }) }, [])
  const jump = useCallback((turnId) => {
    setOpen(false)
    setFollow(false)
    const el = document.getElementById(turnId)
    el?.scrollIntoView({ behavior: "smooth", block: "center" })
    el?.animate([{ outline: "3px solid currentColor", outlineOffset: "10px" }, { outline: "3px solid transparent", outlineOffset: "18px" }], 1100)
  }, [])
  const home = () => { window.location.hash = "/" }

  if (mode === "missing") {
    return (
      <div className="arena"><TopBar /><div className="gone"><h1>This debate is not here</h1><p>It may have been deleted, or DebateArena is not running on this computer.</p><button className="start" onClick={home}>Start a debate</button></div></div>
    )
  }

  const askBefore = brief && !setup.human && !votes.before && !skippedBefore && turns.length < 2 && !verdict
  return (
    <div className={`arena ${waiting && mode === "live" ? "has-desk" : ""}`}>
      <div className="arena-head">
        <FloorBar share={state.floor} setup={setup} />
        <TopBar>
          {mode === "live" && !state.done && !state.error && <button className="link" onClick={() => api.remove(id).catch(() => {})}>Stop the debate</button>}
        </TopBar>
        {setup && (
          <div className="podiums">
            {["pro", "con"].map((side) => (
              <div key={side} className={`podium ${side} ${talking(side) ? "live" : ""}`}>
                <div className="tile"><Face who={people[side].id} mood={mood(side)} talking={talking(side)} flip={side === "con"} /></div>
                <p><b>{people[side].full}</b><span>{side === "pro" ? "For" : "Against"}</span></p>
              </div>
            ))}
            <Track setup={setup} phase={state.phase} turns={turns} />
          </div>
        )}
      </div>

      <main className="stage">
        <div className="transcript">
          <div className="opening">
            <h1>{motionText || "Opening the debate"}</h1>
            {brief && <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }}>{brief.key_question}</motion.p>}
            {id === "sample" && <p className="sample-note">This sample was written by hand to show how a debate works. The people are invented. The sources are real.</p>}
          </div>
          <AnimatePresence>
            {askBefore && <VoteCard key="before" people={people} title="Where do you stand right now?" note="You will be asked again at the end." onVote={(s) => vote("before", s)} onSkip={() => setSkippedBefore(true)} skip="I would rather not say" />}
          </AnimatePresence>

          {state.evidence?.searched && !state.evidence.items.length && (
            <p className="notice no-sources">No sources could be reached, so both sides argue from reasoning alone.</p>
          )}
          {turns.map((turn, i) => (
            <div key={turn.id} className="slot">
              {(i === 0 || turns[i - 1].phase !== turn.phase) && <h2 className="phase">{setup.phases.find((p) => p.id === turn.phase)?.title}</h2>}
              {!(waiting?.id === turn.id) && <Speech turn={turn} person={turn.side === "floor" ? null : people[turn.side]} listener={turn.reaction && people[turn.reaction.side]} talking={turn === last && talking(turn.side)} pondering={turn === last && pondering(turn.side)} onCite={cite} />}
            </div>
          ))}

          {state.status && !verdict && <p className="status" role="status"><i />{state.status}</p>}
          {state.judging && !showVerdict && (
            <section className="chamber">
              <div className="envelopes">
                {Array.from({ length: setup.rigor === "full" ? 3 : 1 }, (_, i) => (
                  <motion.span key={i} className={i < ballots.length ? "in" : ""} animate={i < ballots.length ? { y: 0, rotate: (i - 1) * 4 } : { y: 14, rotate: 0 }} />
                ))}
              </div>
              {verdict
                ? <VoteCard people={people} title="The judges have decided. Who convinced you?" onVote={(s) => vote("after", s)} onSkip={() => setRevealed(true)} skip="Just show me the verdict" />
                : <p>The judges are reading the whole debate.</p>}
            </section>
          )}
          {state.error && (
            <section className="failure" role="alert"><h3>{state.error.message}</h3>{state.error.hint && <p>{state.error.hint}</p>}<button className="start" onClick={home}>Back to the start</button></section>
          )}
          <div ref={end} className="end" />
        </div>
        <SidePanel state={state} tab={tab} setTab={setTab} open={open} setOpen={setOpen} focus={focus} onJump={jump} />
      </main>

      {showVerdict && <Verdict state={state} votes={votes} onAgain={home} />}

      <AnimatePresence mode="wait">
        {waiting && mode === "live" && <Desk key={waiting.id} id={id} waiting={waiting} />}
      </AnimatePresence>
      <AnimatePresence>
        {(mode === "replay" || (mode === "live" && soundOn())) && !showVerdict && !held && !waiting && !state.error && (
          <motion.div className="controls" initial={{ y: 90 }} animate={{ y: 0 }} exit={{ y: 90 }}>
            <button onClick={() => setPlaying(!playing)} aria-label={playing ? "Pause" : "Play"}>{playing ? <Pause size={20} /> : <Play size={20} />}</button>
            <button onClick={() => setSpeed(speed === 1 ? 2 : speed === 2 ? 4 : 1)} aria-label={`Speed ${speed} times. Change speed`}>{speed}×</button>
            <button onClick={() => { setFollow(true); skip("turn") }}><SkipForward size={18} /> Next</button>
            {mode === "replay" && <button onClick={() => { setFollow(true); skip("end") }}><FastForward size={18} /> Verdict</button>}
          </motion.div>
        )}
        {!follow && !showVerdict && !state.error && turns.length > 0 && (
          <motion.button className="follow" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }}
            onClick={() => setFollow(true)}><ArrowDown size={17} /> Follow the debate</motion.button>
        )}
      </AnimatePresence>
    </div>
  )
}
