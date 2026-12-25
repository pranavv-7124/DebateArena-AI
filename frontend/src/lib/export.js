import { nameOf } from "./people.js"
import { download } from "./browser.js"

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "debate"

export function saveTranscript({ setup, brief, evidence, turns, ballots, verdict, farewell }) {
  const label = { pro: nameOf(setup, "pro"), con: nameOf(setup, "con"), floor: "Audience" }
  const motion = brief.motion
  const lines = [`# ${motion}`, "", `${setup.format.name} debate, ${setup.model}`, "", brief.context, ""]
  for (const turn of turns) {
    lines.push(`## ${label[turn.side]}: ${turn.title}`, "", turn.text.replace(/^#+\s/gm, "### "), "")
    for (const c of turn.checks ?? []) {
      lines.push(`- ${{ supported: "Matches the source", contradicted: "Contradicted", not_covered: "Not settled by the sources" }[c.status]}: "${c.quote}"${c.evidence_id ? ` [${c.evidence_id}]` : ""} ${c.note}`)
    }
    if (turn.checks?.length) lines.push("")
    if (turn.reaction) lines.push(`_${label[turn.reaction.side]}: "${turn.reaction.line}"_`, "")
  }
  if (verdict) {
    lines.push(`## Verdict: ${label[verdict.winner]} wins ${verdict.votes[verdict.winner]} to ${Math.min(...Object.values(verdict.votes))}`, "",
      `Score: ${label.pro} ${verdict.score.pro}, ${label.con} ${verdict.score.con}`, "", verdict.analysis?.summary ?? "", "")
    for (const b of ballots) lines.push(`- ${b.name}: ${label[b.winner]} (${b.pro_total} to ${b.con_total}). ${b.reason}`)
    lines.push("")
    for (const side of ["pro", "con"]) if (farewell?.[side]) lines.push(`${label[side]}: "${farewell[side]}"`, "")
  }
  if (evidence?.items.length) {
    lines.push("## Sources", "")
    for (const e of evidence.items) lines.push(`- [${e.id}] ${e.title}: ${e.url}`)
  }
  download(`${slug(motion)}.md`, lines.join("\n") + "\n", "text/markdown")
}

/** Draws the result as a 1200 x 630 picture for sharing. */
export async function saveCard({ brief, setup, verdict }) {
  await document.fonts.ready
  const canvas = Object.assign(document.createElement("canvas"), { width: 1200, height: 630 })
  const c = canvas.getContext("2d")
  const { winner, score, votes } = verdict
  const label = { pro: nameOf(setup, "pro"), con: nameOf(setup, "con") }
  const total = score.pro + score.con || 1
  const split = 1200 * Math.max(0.42, Math.min(0.58, 0.5 + ((score.pro - score.con) / total) * 1.6))
  c.fillStyle = "#ffc02e"
  c.fillRect(0, 0, 1200, 630)
  c.fillStyle = "#6fc8ff"
  c.beginPath()
  c.moveTo(split + 50, 0); c.lineTo(1200, 0); c.lineTo(1200, 630); c.lineTo(split - 50, 630)
  c.fill()
  c.fillStyle = "#1b1430"
  c.fillRect(0, 0, 1200, 262)
  const face = (size, weight, stretch = "normal") => {
    c.font = `${weight} ${size}px "Archivo Variable", sans-serif`
    if ("fontStretch" in c) c.fontStretch = stretch
  }
  c.fillStyle = "#f4f1fb"
  face(50, 800)
  let line = "", y = 88
  for (const word of brief.motion.split(" ")) {
    if (c.measureText(`${line} ${word}`).width > 1080 && line) {
      c.fillText(line, 60, y); y += 58; line = word
      if (y > 210) break
    } else line = line ? `${line} ${word}` : word
  }
  c.fillText(line, 60, y)
  c.fillStyle = "#1b1430"
  const size = Math.min(150, 540 / Math.max(label.pro.length, label.con.length))
  face(size, 900, "expanded")
  c.fillText(label.pro, 55, 430)
  c.textAlign = "right"
  c.fillText(label.con, 1145, 430)
  face(64, 800)
  c.fillText(score.con.toFixed(1), 1140, 520)
  c.textAlign = "left"
  c.fillText(score.pro.toFixed(1), 60, 520)
  face(28, 700)
  c.fillText(`${label[winner]} wins, judges ${votes[winner]} to ${Math.min(votes.pro, votes.con)}`, 60, 590)
  c.textAlign = "right"
  c.fillText(`DebateArena, ${setup.format.name}`, 1140, 590)
  canvas.toBlob((blob) => blob && download(`${slug(brief.motion)}.png`, blob))
}
