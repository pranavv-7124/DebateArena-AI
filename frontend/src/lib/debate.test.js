import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { fold, script, step, emptyDebate } from "./debate.js"
import { blocks, inline, sentences } from "./text.js"

const sample = JSON.parse(readFileSync(new URL("../data/sample.json", import.meta.url)))

test("the performed sample ends in the same state as the saved one", () => {
  const played = script(sample).reduce((s, [event]) => step(s, event), emptyDebate)
  const strip = (s) => JSON.stringify(s)
  assert.equal(strip(played), strip(fold(sample)))
  assert.equal(played.verdict.winner, "con")
})

test("a person's desk never opens in a replay", () => {
  assert.ok(!script(sample).some(([e]) => e.type === "await_human"))
})

test("every checked claim in the sample can be found in its speech", () => {
  for (const turn of fold(sample).turns) {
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
