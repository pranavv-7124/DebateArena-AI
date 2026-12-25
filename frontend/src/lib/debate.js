// The whole debate screen is a fold over the event list. Live debates, saved
// debates and the sample all go through this one function.

export const emptyDebate = {
  setup: null, brief: null, evidence: null, phase: null, turns: [], flow: [], floor: 50,
  status: "", waiting: null, judging: false, ballots: [], verdict: null, farewell: null, done: false, error: null,
  talking: null, moods: { pro: "unmoved", con: "unmoved" },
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
      return { ...state, status: "", moods: { ...state.moods, [data.side]: "unmoved" }, turns: [...state.turns, { ...data, text: "", speaking: true }] }
    case "delta":
      return { ...state, turns: update(state.turns, data.id, (t) => ({ text: t.text + data.text })) }
    case "clear":
      return { ...state, turns: update(state.turns, data.id, { text: "" }) }
    case "talking":
      return { ...state, talking: data.side }
    case "reaction":
      return { ...state, moods: { ...state.moods, [data.side]: data.mood }, turns: update(state.turns, data.id, { reaction: data }) }
    case "farewell":
      return { ...state, farewell: data }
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
    case "analysis":
      return { ...state, verdict: { ...state.verdict, analysis: data }, status: "" }
    case "done":
      return { ...state, done: true, status: "" }
    case "error":
      return { ...state, error: data, status: "", waiting: null }
    default:
      return state
  }
}

export const fold = (events) => events.reduce(step, emptyDebate)

export const other = (side) => (side === "pro" ? "con" : "pro")
