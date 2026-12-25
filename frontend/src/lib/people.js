import cast from "../../../backend/debate/people.json"

export const PEOPLE = cast
export const personById = (id) => cast.find((p) => p.id === id)
export const HALL = {
  moderator: { browser: { gender: "female", pitch: 1, rate: 1 } },
  audience: { browser: { gender: "male", pitch: 1.05, rate: 1.05 } },
}

/** Who stood on each side. Debates saved before there was a cast get plain names. */
export const peopleOf = (setup) => setup?.people ?? { pro: { id: "you", name: "Pro", full: "Pro", role: "" }, con: { id: "you", name: "Con", full: "Con", role: "" } }
export const nameOf = (setup, side) => (side === "floor" ? "Audience" : peopleOf(setup)[side].name)
export const lower = (text) => (text ? text[0].toLowerCase() + text.slice(1) : "")
