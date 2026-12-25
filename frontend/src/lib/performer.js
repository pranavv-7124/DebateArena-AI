// Turns a stream of events into a performance. Events wait in a queue while
// someone is talking, so the next speech is often written before it is needed.
import { HESITATIONS, announcement, chunks, handover, opening, welcome } from "./lines.js"
import { flap, prepare, say, shut } from "./voice.js"

const PAUSE = { brief: 500, evidence: 900, phase: 700, turn_start: 450, turn_end: 150, say: 0, reaction: 250, check: 500, judging: 700, ballot: 600, verdict: 500 }
const AHEAD = 2 // sentences to have in hand before a speech starts, and while it runs
const STOPS = ["turn_end", "ballot", "evidence", "verdict"]

export function createPerformer({ live, dispatch, ring, voiced, onEnd }) {
  const queue = []
  let paused = false, speed = 1, skip = null, closed = false, wake = () => {}, reveal = () => {}
  let people = null
  let open = null, hesitated = 0 // whose turn is waiting for words
  let talked = false // everything has been said, only the judges are left
  const performed = new Set() // turns whose words were already spoken as they arrived
  const revealed = new Promise((resolve) => { reveal = resolve })
  const silent = () => !voiced()

  /** True while people speak almost as fast as the model writes. */
  const tight = () => live && !talked && !queue.some((e) => e.type === "judging") && queue.filter((e) => e.type === "say").length < AHEAD
  // Playing faster than the model writes only buys silence, so the pace drops back to normal near the live edge.
  const pace = () => (tight() ? Math.min(speed, 1) : speed)
  const control = { stopped: () => closed || Boolean(skip) || silent(), paused: () => paused, speed: pace }

  const rest = async (ms) => {
    let left = ms, last = performance.now()
    while (left > 0 && !closed && !skip) {
      await new Promise((r) => setTimeout(r, Math.min(left, 50)))
      const now = performance.now()
      if (!paused) left -= (now - last) * pace()
      last = now
    }
  }

  const line = async (person, side, text) => {
    if (!text || control.stopped()) return
    dispatch({ type: "talking", side })
    await say(person, text, control)
    dispatch({ type: "talking", side: null })
    await rest(160)
  }

  async function speech(event) {
    const person = event.side === "floor" ? "audience" : people?.[event.side].id
    const streamed = event.type === "say"
    const parts = chunks(event.text)
    const aloud = person && person !== "you" && (event.side !== "floor" || !event.human || !live)
    const show = (text) => text && dispatch({ type: "delta", id: event.id, text })
    if (!streamed) dispatch({ type: "clear", id: event.id })
    if (live && event.human) return
    for (let i = 0; i < parts.length; i++) {
      const { raw, say: words } = parts[i]
      if (closed) return
      if (skip || !words) { show(raw); continue }
      const pieces = raw.match(/\s*\S+\s*/g) ?? [raw]
      let shown = 0
      const upTo = (count) => { if (count > shown) { show(pieces.slice(shown, count).join("")); shown = count } }
      dispatch({ type: "talking", side: event.side })
      let said = false
      if (aloud && !silent()) {
        parts.slice(i + 1).filter((p) => p.say).slice(0, 2).forEach((p) => prepare(person, p.say))
        if (parts.length - i < 3) lookAhead()
        said = await say(person, words, control, (p) => upTo(Math.ceil(Math.min(1, p * 1.04) * pieces.length)))
      }
      if (!said) {
        while (shown < pieces.length && !skip && !closed) {
          upTo(shown + 1)
          flap()
          await rest(/[.?!:]\s*$/.test(pieces[shown - 1]) ? (tight() ? 420 : 190) : tight() ? 260 : 42)
        }
      }
      upTo(pieces.length)
      if (said) await rest(/\n\n/.test(raw) ? 420 : 90)
    }
    shut()
    dispatch({ type: "talking", side: null })
  }

  /** Has the next person's first words ready before this one finishes. */
  function lookAhead() {
    const next = queue.find((e) => e.type === "say" || (!live && e.type === "turn_end" && !e.human) || e.type === "reaction")
    if (!next || !people) return
    const words = next.type === "reaction" ? next.line : chunks(next.text).find((p) => p.say)?.say
    const person = next.side === "floor" ? "audience" : people[next.side].id
    if (words && person !== "you") prepare(person, words)
  }

  async function play(event) {
    // Written answers from people and the audience question arrive whole; everything else is performed.
    const instant = live && silent() && event.type !== "say"
    if (event.type === "setup") people = event.people
    if (!live && ["await_human", "turn_reset", "delta"].includes(event.type)) return
    if (live && !instant && ["delta", "turn_reset"].includes(event.type)) return
    if (instant) {
      if (event.type === "delta") flap()
      if (event.type === "turn_end") shut()
    } else {
      await rest(PAUSE[event.type] ?? 0)
      if (event.type === "say" || (event.type === "turn_end" && !performed.has(event.id))) await speech(event)
      if (event.type === "say") { performed.add(event.id); open = null; return }
    }
    if (closed) return
    if (!skip) ring(event)
    dispatch(event)
    if (skip === "turn" && STOPS.includes(event.type)) skip = null
    if (event.type === "verdict") {
      skip = null
      if (people) announcementReady(event)
      await revealed
      if (!instant && people) { await rest(1500); await line("moderator", null, announcement(event, people)) }
    }
    if (event.type === "turn_start") open = event.human || !live ? null : event
    if (event.type === "turn_end") open = null
    if (instant || !people) return
    if (event.type === "setup") for (const words of welcome(people)) await line("moderator", null, words)
    if (event.type === "brief") for (const words of opening(event, people)) await line("moderator", null, words)
    if (event.type === "turn_start" && !event.human) await line("moderator", null, handover(event, people))
    if (event.type === "reaction") await line(people[event.side].id, event.side, event.line)
    if (event.type === "farewell") for (const side of ["pro", "con"]) if (people[side].id !== "you") await line(people[side].id, side, event[side])
  }
  const announcementReady = (event) => { if (!silent()) prepare("moderator", announcement(event, people)) }

  /** A speech begins once its next sentences are there too, so it does not stop halfway. */
  async function gather(event) {
    const ready = () => queue.filter((e) => e.type === "say" && e.id === event.id).length >= AHEAD - 1 || queue.some((e) => e.type === "turn_end" && e.id === event.id)
    const until = performance.now() + 7000
    while (!ready() && !skip && !closed && performance.now() < until) await new Promise((r) => setTimeout(r, 60))
  }

  async function run() {
    while (!closed) {
      const event = queue.shift()
      if (!event) {
        const thinking = open && !silent() && !skip
        const words = HESITATIONS[hesitated % HESITATIONS.length]
        if (thinking) prepare(people[open.side].id, words)
        let timer
        const waited = await new Promise((resolve) => {
          wake = () => resolve(false)
          if (thinking) timer = setTimeout(() => resolve(true), 1800)
        })
        clearTimeout(timer)
        if (waited && open && !paused) {
          const { side } = open
          open = null
          hesitated += 1
          await line(people[side].id, side, words)
        }
        continue
      }
      if (event.type === "judging") talked = true
      if (live && event.type === "say" && !performed.has(event.id)) await gather(event)
      await play(event)
      if (event.type === "done" || event.type === "error") { onEnd(); return }
    }
  }
  run()

  return {
    push(...events) {
      queue.push(...events)
      wake()
      // Speech is made while earlier lines are still being spoken.
      if (live && !silent() && people) {
        for (const e of events) if (e.type === "say") chunks(e.text).filter((p) => p.say).forEach((p) => prepare(people[e.side].id, p.say))
      }
    },
    pause(value) { paused = value },
    speed(value) { speed = value },
    skip(until) { skip = until },
    reveal() { reveal() },
    /** A stopped debate should not finish its sentence first. */
    interrupt(event) { queue.length = 0; skip = "end"; queue.push(event); reveal(); wake() },
    close() { closed = true; reveal(); wake(); shut() },
  }
}
