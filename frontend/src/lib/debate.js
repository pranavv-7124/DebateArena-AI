// The whole debate screen is a fold over the event list. Live debates, saved
// debates and the sample all go through this one function.

export const emptyDebate = {
  setup: null, brief: null, evidence: null, phase: null, turns: [], flow: [], floor: 50,
  status: "", waiting: null, judging: false, ballots: [], verdict: null, done: false, error: null,
}

const update = (turns, id, change) =>
  turns.map((turn) => (turn.id === id ? { ...turn, ...(typeof change === "function" ? change(turn) : change) } : turn))

export function step(state, event) {
  const { type, ...data } = event
  switch (type) {
    case "reset":
      return emptyDebate
    case "setup":
      return { ...state, setup: data }
    case "status":
      return { ...state, status: data.text }
    case "brief":
      return { ...state, brief: data, status: "" }
    case "evidence":
      return { ...state, evidence: data, status: "" }
    case "phase":
      return { ...state, phase: data.id }
    case "turn_start":
      return { ...state, status: "", turns: [...state.turns, { ...data, text: "", speaking: true }] }
    case "delta":
      return { ...state, turns: update(state.turns, data.id, (t) => ({ text: t.text + data.text })) }
    case "turn_reset":
      return { ...state, turns: update(state.turns, data.id, { text: "", redone: data.reason }) }
    case "await_human":
      return { ...state, waiting: data }
    case "turn_end": {
      const { flow, floor, ...turn } = data
      return { ...state, flow, floor, waiting: null, status: "", turns: update(state.turns, data.id, { ...turn, speaking: false }) }
    }
    case "check":
      return { ...state, floor: data.floor, status: "", turns: update(state.turns, data.id, { checks: data.claims }) }
    case "judging":
      return { ...state, judging: true, phase: "verdict", flow: data.flow }
    case "ballot":
      return { ...state, ballots: [...state.ballots, data] }
    case "verdict":
      return { ...state, verdict: data, flow: data.flow, status: "" }
    case "done":
      return { ...state, done: true, status: "" }
    case "error":
      return { ...state, error: data, status: "", waiting: null }
    default:
      return state
  }
}

export const fold = (events) => events.reduce(step, emptyDebate)

/** Expands a saved event list back into a performance: [event, pause before it in ms]. */
export function script(events) {
  const out = []
  for (const event of events) {
    if (event.type === "await_human" || event.type === "turn_reset") continue
    if (event.type === "turn_end") {
      for (const word of event.text.match(/\S+\s*/g) ?? []) {
        out.push([{ type: "delta", id: event.id, text: word }, /[.?!:]\s*$/.test(word) ? 190 : 42])
      }
    }
    const pause = { brief: 700, evidence: 1400, phase: 900, turn_start: 500, turn_end: 250, check: 700, judging: 900, ballot: 700, verdict: 900 }
    out.push([event, pause[event.type] ?? 0])
  }
  return out
}

export const other = (side) => (side === "pro" ? "con" : "pro")
export const label = { pro: "Pro", con: "Con", floor: "Audience" }
