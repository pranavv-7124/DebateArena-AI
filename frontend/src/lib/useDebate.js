import { useCallback, useEffect, useReducer, useRef, useState } from "react"
import { api } from "./api.js"
import { bell, soundOn } from "./browser.js"
import { emptyDebate, step } from "./debate.js"
import { createPerformer } from "./performer.js"
import { useModel as setVoiceModel } from "./voice.js"

const ring = (event) => {
  if (event.type === "phase") bell(1)
  if (event.type === "await_human") bell(2)
}

/** Loads a debate by id and performs it: live from the server, or from its saved events. */
export function useDebate(id) {
  const [state, dispatch] = useReducer(step, emptyDebate)
  const [mode, setMode] = useState("loading") // loading | live | replay | missing
  const [votes, setVotes] = useState({})
  const [playing, setPlayingState] = useState(true)
  const [speed, setSpeedState] = useState(1)
  const performer = useRef(null)

  useEffect(() => {
    let stop = () => {}
    let gone = false
    const begin = (live) => {
      performer.current = createPerformer({ live, dispatch, ring, voiced: soundOn, onEnd: () => {} })
      performer.current.pause(true) // the curtain lifts first
      setMode(live ? "live" : "replay")
      return performer.current
    }
    const load = async () => {
      if (id === "sample") {
        const { default: events } = await import("../data/sample.json")
        if (!gone) begin(false).push(...events)
        return
      }
      const [debate, health] = await Promise.all([api.read(id), api.health().catch(() => ({}))])
      if (gone) return
      setVoiceModel(Boolean(health.voice))
      setVotes(debate.votes)
      const show = begin(debate.live)
      if (!debate.live) { show.push(...debate.events); return }
      stop = api.follow(id, (event) => (event.type === "error" ? show.interrupt(event) : show.push(event)), () =>
        show.interrupt({ type: "error", message: "The connection to the debate was lost.", hint: "Check that DebateArena is still running." }))
    }
    load().catch(() => !gone && setMode("missing"))
    return () => { gone = true; stop(); performer.current?.close(); performer.current = null }
  }, [id])

  const setPlaying = useCallback((next) => {
    setPlayingState((now) => (typeof next === "function" ? next(now) : next))
  }, [])
  useEffect(() => { performer.current?.pause(!playing) }, [playing, mode])
  const setSpeed = useCallback((next) => { setSpeedState(next); performer.current?.speed(next) }, [])
  const skip = useCallback((until) => { setPlayingState(true); performer.current?.skip(until) }, [])
  const reveal = useCallback(() => performer.current?.reveal(), [])

  const vote = useCallback((when, side) => {
    setVotes((v) => ({ ...v, [when]: side }))
    if (id !== "sample") api.vote(id, when, side).catch(() => {})
  }, [id])

  return { state, mode, votes, vote, playing, setPlaying, speed, setSpeed, skip, reveal }
}
