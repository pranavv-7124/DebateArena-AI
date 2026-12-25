// Lists every line spoken in the sample debate and on the home page, as JSON,
// for backend/samples/record.py to turn into audio.
import { readFileSync } from "node:fs"
import { fold } from "../src/lib/debate.js"
import { announcement, chunks, handover, opening, welcome } from "../src/lib/lines.js"

const read = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url)))
const debate = fold(read("../src/data/sample.json"))
const { people } = debate.setup
const lines = [...welcome(people), ...opening(debate.brief.motion, people)].map((say) => ["moderator", say])
for (const turn of debate.turns) {
  if (handover(turn, people)) lines.push(["moderator", handover(turn, people)])
  const person = turn.side === "floor" ? "audience" : people[turn.side].id
  for (const { say } of chunks(turn.text)) if (say) lines.push([person, say])
  if (turn.reaction) lines.push([people[turn.reaction.side].id, turn.reaction.line])
}
lines.push(["moderator", announcement(debate.verdict, people)])
for (const side of ["pro", "con"]) lines.push([people[side].id, debate.farewell[side]])
for (const person of read("../../backend/debate/people.json")) lines.push([person.id, person.hello])
console.log(JSON.stringify([...new Map(lines.map((l) => [l.join("|"), l])).values()]))
