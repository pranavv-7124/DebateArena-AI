import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { fold } from "./debate.js"
import { announcement, chunks, handover, opening, welcome } from "./lines.js"
import { blocks, inline, sentences } from "./text.js"

const sample = JSON.parse(readFileSync(new URL("../data/sample.json", import.meta.url)))
const debate = fold(sample)

test("splitting a speech for the voice loses nothing and says no markup", () => {
  for (const turn of debate.turns) {
    const parts = chunks(turn.text)
    assert.equal(parts.map((p) => p.raw).join(""), turn.text)
    assert.ok(!parts.some((p) => /[#*[\]]|\bE\d/.test(p.say)))
  }
  assert.deepEqual(chunks("## C1: Title\nNo. Not at all, and I will tell you exactly why that is.").map((p) => Boolean(p.say)), [false, true])
})

test("the moderator introduces both people and announces the result", () => {
  const people = debate.setup.people
  assert.match(welcome(people).join(" "), /left, Arjun Rao, startup founder\. On my right, Meera Kulkarni/)
  assert.equal(opening(debate.brief.motion, people).at(-1), "Arjun speaks for it, Meera against.")
  assert.equal(handover({ kind: "rebuttal", side: "con" }, people), "Meera, your reply.")
  assert.equal(handover({ kind: "answer", side: "con" }, people), "")
  assert.equal(announcement(debate.verdict, people), "The judges have decided, two to one. Meera wins.")
})

test("reactions change the listener's mood and are kept with the speech", () => {
  assert.equal(debate.turns[1].reaction.side, "pro")
  assert.equal(debate.turns.filter((t) => t.reaction).length, 4)
  assert.ok(debate.farewell.con)
})

test("every line of the sample has a recording", () => {
  const recorded = JSON.parse(readFileSync(new URL("../../public/voice/manifest.json", import.meta.url)))
  for (const turn of debate.turns) {
    const person = turn.side === "floor" ? "audience" : debate.setup.people[turn.side].id
    for (const { say } of chunks(turn.text)) if (say) assert.ok(recorded[`${person}|${say}`], say)
  }
})

test("every checked claim in the sample can be found in its speech", () => {
  for (const turn of debate.turns) {
    for (const claim of turn.checks ?? []) {
      const hit = blocks(turn.text).some((b) => sentences(b.text, [claim]).some((s) => s.mark))
      assert.ok(hit, claim.quote)
    }
  }
})

test("headings keep their reference and citations become tags", () => {
  assert.deepEqual(blocks("## C2: Costs fall\nText"), [
    { heading: true, ref: "C2", text: "Costs fall" }, { heading: false, text: "Text" }])
  assert.deepEqual(inline("Up [E1, E2]."), [{ text: "Up" }, { cite: "E1" }, { cite: "E2" }, { text: "." }])
})

test("sentences survive decimals and lose nothing", () => {
  const text = "Output rose 0.66 points. Then it fell! Really?"
  const parts = sentences(text)
  assert.equal(parts.map((p) => p.text).join(""), text)
  assert.equal(parts.length, 3)
})
