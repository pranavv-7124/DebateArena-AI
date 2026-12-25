import { useEffect, useRef, useState } from "react"
import { animate, motion, useReducedMotion } from "framer-motion"
import { other } from "../lib/debate.js"
import { peopleOf } from "../lib/people.js"
import Face from "./Face.jsx"
import { saveCard, saveTranscript } from "../lib/export.js"

const CONFIDENCE = {
  clear: "A clear win. The judges agreed whichever side they read first.",
  contested: "A contested win. The judges saw real strength on both sides.",
  "toss-up": "Close to a toss-up. A different panel could have gone the other way.",
}
const CRITERIA = [["reasoning", "Reasoning"], ["evidence", "Evidence"], ["rebuttal", "Rebuttal"], ["clarity", "Clarity"]]

function Count({ to }) {
  const el = useRef(null)
  const still = useReducedMotion()
  useEffect(() => {
    if (still) { el.current.textContent = to.toFixed(1); return }
    const run = animate(0, to, { duration: 1.3, delay: 0.5, ease: [0.2, 0.8, 0.2, 1], onUpdate: (v) => { if (el.current) el.current.textContent = v.toFixed(1) } })
    return () => run.stop()
  }, [to, still])
  return <span ref={el}>{to.toFixed(1)}</span>
}

function moved({ before, after }, winner, names) {
  if (!after) return null
  const side = (vote) => (vote === "undecided" ? "undecided" : `with ${names[vote]}`)
  const agree = after === winner ? "The judges agreed with you." : after === "undecided" ? "The judges had to choose." : "The judges disagreed with you."
  if (!before) return `You ended ${side(after)}. ${agree}`
  if (before === after) return `You started ${side(before)} and stayed there. ${agree}`
  return `You started ${side(before)} and ended ${side(after)}. ${agree}`
}

export function VoteCard({ title, note, people, onVote, onSkip, skip }) {
  return (
    <motion.section className="vote" initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.97 }}>
      <h3>{title}</h3>
      {note && <p>{note}</p>}
      <div>
        <button className="pro" onClick={() => onVote("pro")}>{people.pro.name}</button>
        <button onClick={() => onVote("undecided")}>Unsure</button>
        <button className="con" onClick={() => onVote("con")}>{people.con.name}</button>
      </div>
      <button className="link" onClick={onSkip}>{skip}</button>
    </motion.section>
  )
}

export default function Verdict({ state, votes, onAgain }) {
  const { verdict, ballots, setup } = state
  const { winner, score, penalties, criteria } = verdict
  const analysis = verdict.analysis ?? { fallacies: [] }
  const loser = other(winner)
  const people = peopleOf(setup)
  const label = { pro: people.pro.name, con: people.con.name }
  const own = (side) => (label[side] === "You" ? "Your" : `${label[side]}'s`)
  const [open, setOpen] = useState(null)
  const you = setup.human
  const shift = you ? (you === winner ? "You won the debate." : "You lost this one.") : moved(votes, winner, label)
  const lowPoint = score[winner] < score[loser]
  const deductions = ["pro", "con"].flatMap((side) => penalties[side].map((p) => ({ ...p, side })))
  const quotes = [["strongest_pro", "pro", `${own("pro")} best line`], ["strongest_con", "con", `${own("con")} best line`], ["weakest_pro", "pro", `${own("pro")} weakest line`], ["weakest_con", "con", `${own("con")} weakest line`]].filter(([key]) => analysis[key])
  const advice = [["pro", analysis.advice_pro], ["con", analysis.advice_con]].filter(([side, text]) => text && (!you || side === you))

  return (
    <section className="verdict" id="verdict">
      <motion.div className={`result ${winner}`} initial={{ clipPath: winner === "pro" ? "polygon(0 0, 0 0, 0 100%, 0 100%)" : "polygon(100% 0, 100% 0, 100% 100%, 100% 100%)" }}
        animate={{ clipPath: "polygon(0 0, 100% 0, 100% 100%, 0 100%)" }} transition={{ duration: 0.95, ease: [0.76, 0, 0.18, 1] }}>
        <motion.h2 style={{ "--letters": label[winner].length + 5 }} initial={{ fontStretch: "62%" }} animate={{ fontStretch: "125%" }} transition={{ delay: 0.5, duration: 1.1, ease: [0.2, 0.9, 0.2, 1] }}>
          {label[winner]} {label[winner] === "You" ? "win" : "wins"}
        </motion.h2>
        <div className="result-facts">
          <p className="score" aria-label={`Score: ${label.pro} ${score.pro}, ${label.con} ${score.con}`}>
            <span className={winner === "pro" ? "" : "lost"}>{label.pro} <b><Count to={score.pro} /></b></span>
            <span className={winner === "con" ? "" : "lost"}>{label.con} <b><Count to={score.con} /></b></span>
          </p>
          <div>
            <p>{CONFIDENCE[verdict.confidence]}</p>
            {lowPoint && <p>{label[loser]} scored more on average, but {label[winner]} won more judges, and judges decide.</p>}
            {shift && <p><strong>{shift}</strong></p>}
          </div>
        </div>
        <motion.div className="champion" initial={{ y: "60%" }} animate={{ y: 0 }} transition={{ delay: 0.75, type: "spring", stiffness: 90, damping: 14 }}>
          <Face who={people[winner].id} mood="happy" talking={state.talking === winner} flip />
        </motion.div>
      </motion.div>

      {state.farewell && (
        <div className="parting">
          {["pro", "con"].filter((side) => state.farewell[side]).map((side) => (
            <motion.figure key={side} className={side} initial={{ opacity: 0, x: side === "pro" ? -50 : 50 }} animate={{ opacity: 1, x: 0 }} transition={{ type: "spring", stiffness: 140, damping: 20 }}>
              <Face who={people[side].id} mood={side === winner ? "happy" : "sad"} talking={state.talking === side} flip={side === "con"} />
              <blockquote>{state.farewell[side]}</blockquote>
              <figcaption className="sr">{label[side]}</figcaption>
            </motion.figure>
          ))}
        </div>
      )}

      <div className="decision">
        <div className="decision-text">
          {analysis.decisive_issue && <h3>{analysis.decisive_issue}</h3>}
          <p className={analysis.summary ? "" : "writing"}>{analysis.summary ?? "The judges are writing down their reasons."}</p>
          {analysis.common_ground && <p className="ground">{analysis.common_ground}</p>}
        </div>
        <div className="bars" role="img" aria-label={CRITERIA.map(([k, n]) => `${n}: ${label.pro} ${criteria.pro[k]}, ${label.con} ${criteria.con[k]}`).join(". ")}>
          {CRITERIA.map(([key, name], i) => (
            <div key={key}>
              <b>{criteria.pro[key].toFixed(1)}</b>
              <span className="bar pro"><motion.i initial={{ width: 0 }} whileInView={{ width: `${criteria.pro[key] * 10}%` }} viewport={{ once: true }} transition={{ delay: i * 0.08, duration: 0.7 }} /></span>
              <em>{name}</em>
              <span className="bar con"><motion.i initial={{ width: 0 }} whileInView={{ width: `${criteria.con[key] * 10}%` }} viewport={{ once: true }} transition={{ delay: i * 0.08, duration: 0.7 }} /></span>
              <b>{criteria.con[key].toFixed(1)}</b>
            </div>
          ))}
        </div>
      </div>

      <h3 className="part">{ballots.length > 1 ? "How each judge voted" : "The judge's reasons"}</h3>
      <div className="ballots">
        {ballots.map((b, i) => (
          <motion.article key={b.judge} initial={{ rotateX: -80, opacity: 0 }} whileInView={{ rotateX: 0, opacity: 1 }} viewport={{ once: true }} transition={{ delay: i * 0.14, type: "spring", stiffness: 120, damping: 17 }}>
            <header className={b.winner}><span>{b.name}</span><b>{label[b.winner]} {b[`${b.winner}_total`].toFixed(1)}<small> to {b[`${other(b.winner)}_total`].toFixed(1)}</small></b></header>
            <p>{b.reason}</p>
            {b.order_sensitive && <p className="wobble">This judge changed sides depending on who came first, so read this ballot with care.</p>}
          </motion.article>
        ))}
      </div>

      {quotes.length > 0 && <>
        <h3 className="part">The lines that mattered</h3>
        <div className="quotes">
          {quotes.map(([key, side, name]) => (
            <figure key={key} className={`${side} ${key.startsWith("weak") ? "weak" : ""}`}><blockquote>{analysis[key].replace(/\s*\[E[^\]]*\]/g, "")}</blockquote><figcaption>{name}</figcaption></figure>
          ))}
        </div>
      </>}

      <div className="ledger">
        {setup.rigor === "full" && verdict.analysis?.fallacies && <section>
          <h3>Errors in reasoning</h3>
          {analysis.fallacies.length ? (
            <ul>{analysis.fallacies.map((f, i) => (
              <li key={i}>
                <button onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}><span className={`tag ${f.side}`}>{label[f.side]}</span>{f.name}</button>
                {open === i && <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}><q>{f.quote.replace(/\s*\[E[^\]]*\]/g, "")}</q><p>{f.why}</p></motion.div>}
              </li>))}</ul>
          ) : <p className="empty">The judges found none worth naming.</p>}
        </section>}
        <section>
          <h3>Points taken off</h3>
          {deductions.length ? <ul>{deductions.map((d, i) => <li key={i}><span className={`tag ${d.side}`}>{label[d.side]}</span><span>{d.label}{d.count > 1 ? `, ${d.count} times` : ""}</span><b>−{d.points.toFixed(1)}</b></li>)}</ul>
            : <p className="empty">Nothing: every point was answered and every citation was real.</p>}
        </section>
        {advice.length > 0 && <section>
          <h3>Next time</h3>
          <ul>{advice.map(([side, text]) => <li key={side}><span className={`tag ${side}`}>{label[side]}</span><span>{text}</span></li>)}</ul>
        </section>}
      </div>

      <div className="actions">
        <button className="start" onClick={onAgain}>Start another debate</button>
        <button className="chip-button" onClick={() => saveCard(state)}>Save as picture</button>
        <button className="chip-button" onClick={() => saveTranscript(state)}>Save transcript</button>
      </div>
    </section>
  )
}
