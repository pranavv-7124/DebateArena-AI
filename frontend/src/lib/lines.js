// What gets said out loud. Shared by the player and by the script that
// records the sample debate, so both split every speech at the same places.
import { sentences, spoken } from "./text.js"

/** Cuts a speech into pieces: the raw text to reveal, and the words to say with it. */
export function chunks(text) {
  const out = []
  for (const line of text.match(/[^\n]+\n*|\n+/g) ?? []) {
    const body = line.trimEnd()
    if (!body || /^#{1,6}(\s|$)/.test(body) || /^(?:\d+[.)]\s*)?\*\*.+\*\*[:.]?$/.test(body)) {
      out.push({ raw: line, say: "" })
      continue
    }
    // Very short sentences are said together with the next one, or they sound clipped.
    let raw = ""
    const parts = sentences(line)
    parts.forEach((part, i) => {
      raw += part.text
      if (raw.trim().length >= 55 || i === parts.length - 1) {
        out.push({ raw, say: spoken(raw).replace(/\s+/g, " ").trim().slice(0, 680) })
        raw = ""
      }
    })
  }
  return out
}

const intro = (p, how) => `${how} it, ${p.full}${p.role && p.id !== "you" ? `, ${p.role[0].toLowerCase()}${p.role.slice(1)}` : ""}.`
export const opening = (motion, people) => [`Good evening. Tonight's motion: ${motion.replace(/[.?!]$/, "")}.`, `${intro(people.pro, "Speaking for")} ${intro(people.con, "And against")}`]
const NUMBER = ["zero", "one", "two", "three"]
export const announcement = ({ winner, votes }, people) => {
  const [most, least] = [Math.max(votes.pro, votes.con), Math.min(votes.pro, votes.con)]
  const name = people[winner].name
  return `The judges have decided${most > 1 ? `, ${NUMBER[most]} to ${NUMBER[least]}` : ""}. ${name === "You" ? "You win" : `${name} wins`}.`
}
