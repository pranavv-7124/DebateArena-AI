import { useCallback, useEffect, useReducer, useRef, useState } from "react"
import { api } from "./api.js"
import { bell } from "./browser.js"
import { emptyDebate, script, step } from "./debate.js"

const ring = (event) => {
  if (event.type === "phase") bell(1)
  if (event.type === "await_human") bell(2)
  if (event.type === "verdict") bell(3)
}

/** Loads a debate by id and plays it: live from the server, or from its saved events. */
export function useDebate(id) {
  const [state, dispatch] = useReducer(step, emptyDebate)
  const [mode, setMode] = useState("loading") // loading | live | replay | missing
  const [votes, setVotes] = useState({})
  const [playing, setPlaying] = useState(true)
  const [speed, setSpeed] = useState(1)
  const lines = useRef([])
  const cursor = useRef(0)
  const [ended, setEnded] = useState(false)

  useEffect(() => {
    let stop = () => {}
    let gone = false
    dispatch({ type: "reset" })
    setMode("loading"); setVotes({}); setEnded(false); setPlaying(true)
    lines.current = []; cursor.current = 0

    const replay = (events) => {
      lines.current = script(events)
      setMode("replay")
    }
    const load = async () => {
      if (id === "sample") {
        const { default: events } = await import("../data/sample.json")
        if (!gone) replay(events)
        return
      }
      const debate = await api.read(id)
      if (gone) return
      setVotes(debate.votes)
      if (debate.live) {
        setMode("live")
        stop = api.follow(id, (event) => { ring(event); dispatch(event) }, () =>
          dispatch({ type: "error", message: "The connection to the debate was lost.", hint: "Check that DebateArena is still running." }))
      } else replay(debate.events)
    }
    load().catch(() => !gone && setMode("missing"))
    return () => { gone = true; stop() }
  }, [id])

  const advance = useCallback(() => {
    const next = lines.current[cursor.current]
    if (!next) { setEnded(true); return null }
    cursor.current += 1
    dispatch(next[0])
    return next[0]
  }, [])

  useEffect(() => {
    if (mode !== "replay" || !playing || ended) return
    let timer
    const tick = () => {
      const next = lines.current[cursor.current]
      if (!next) return setEnded(true)
      timer = setTimeout(() => { const event = advance(); if (event) ring(event); tick() }, next[1] / speed)
    }
    tick()
    return () => clearTimeout(timer)
  }, [mode, playing, speed, ended, advance])

  const skip = useCallback((until) => {
    let event
    while ((event = advance())) {
      if (until === "turn" && ["turn_end", "ballot", "evidence", "verdict"].includes(event.type)) break
    }
  }, [advance])

  const vote = useCallback((when, side) => {
    setVotes((v) => ({ ...v, [when]: side }))
    if (id !== "sample") api.vote(id, when, side).catch(() => {})
  }, [id])

  return { state, mode, votes, vote, playing, setPlaying, speed, setSpeed, ended, skip }
}
