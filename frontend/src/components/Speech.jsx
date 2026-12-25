import { memo, useState } from "react"
import { motion } from "framer-motion"
import { Check, CircleHelp, Volume2, X } from "lucide-react"
import { label } from "../lib/debate.js"
import { blocks, inline, sentences, spoken } from "../lib/text.js"
import { canSpeak, readAloud, stopReading } from "../lib/browser.js"

const RULING = {
  supported: { word: "Confirmed", Icon: Check },
  contradicted: { word: "Contradicted", Icon: X },
  not_covered: { word: "Not settled by the sources", Icon: CircleHelp },
}

function Line({ text, marks, fake, onCite }) {
  return sentences(text, marks).map((sentence, i) => {
    const pieces = inline(sentence.text).map((piece, j) =>
      piece.cite ? (
        <button key={j} className={`cite ${fake?.includes(piece.cite) ? "fake" : ""}`} onClick={() => onCite(piece.cite)}
          title={fake?.includes(piece.cite) ? "This source does not exist" : `Show source ${piece.cite}`}>
          {piece.cite.slice(1)}
        </button>
      ) : piece.bold ? <strong key={j}>{piece.text}</strong> : <span key={j}>{piece.text}</span>)
    return sentence.mark
      ? <mark key={i} className={sentence.mark.status} title={sentence.mark.title}>{pieces}</mark>
      : <span key={i}>{pieces}</span>
  })
}

function Speech({ turn, onCite }) {
  const [reading, setReading] = useState(false)
  const small = ["question", "answer", "floor"].includes(turn.kind)
  const marks = [
    ...(turn.checks ?? []).filter((c) => c.status !== "not_covered").map((c) => ({ ...c, title: `${RULING[c.status].word}. ${c.note}` })),
    ...(turn.unsourced ?? []).map((u) => ({ quote: u.quote, status: "unsourced", title: "This figure is in none of the sources" })),
  ]
  const point = (ref, text) => turn.points?.find((p) => (ref ? p.ref === ref : p.title === text || text.startsWith(p.title)))
  const read = () => {
    if (reading) { stopReading(); setReading(false); return }
    setReading(true)
    readAloud(spoken(turn.text), turn.side, () => setReading(false))
  }

  return (
    <motion.article
      id={turn.id}
      className={`speech ${turn.side} ${small ? "small" : ""} ${turn.speaking ? "speaking" : ""}`}
      initial={{ opacity: 0, x: turn.side === "pro" ? -46 : turn.side === "con" ? 46 : 0, y: turn.side === "floor" ? 20 : 0 }}
      animate={{ opacity: 1, x: 0, y: 0 }}
      transition={{ type: "spring", stiffness: 210, damping: 28 }}
    >
      <header>
        <span className="who">{label[turn.side]}</span>
        <h3>{turn.title}{turn.human && turn.side !== "floor" ? ", by you" : ""}</h3>
        {canSpeak && !turn.speaking && !small && (
          <button className="icon" onClick={read} aria-label={reading ? "Stop reading" : "Read this speech aloud"} title={reading ? "Stop" : "Read aloud"}>
            {reading ? <X size={17} /> : <Volume2 size={17} />}
          </button>
        )}
      </header>
      {turn.redone && turn.speaking && <p className="redone">{turn.redone}</p>}
      <div className="words">
        {blocks(turn.text).map((block, i) => {
          if (!block.heading) return <p key={i}><Line text={block.text} marks={marks} fake={turn.fake_citations} onCite={onCite} /></p>
          const hit = point(block.ref, block.text)
          const ref = block.ref ?? hit?.ref
          return (
            <h4 key={i}>
              {ref && <span className={`ref ${ref[0] === "P" ? "pro" : "con"}`} title={hit?.role === "new" || !hit ? `Point ${ref}` : hit.role === "answer" ? `Answers ${ref}` : `Defends ${ref}`}>{ref}</span>}
              {block.text}
            </h4>
          )
        })}
        {turn.speaking && !turn.text && <p className="thinking"><i /><i /><i /><span className="sr">Preparing</span></p>}
      </div>
      {turn.checks?.length > 0 && (
        <details className="checks">
          <summary>
            {Object.entries(RULING).map(([status, { word, Icon }]) => {
              const count = turn.checks.filter((c) => c.status === status).length
              return count > 0 && <span key={status} className={status}><Icon size={15} strokeWidth={3} /> {count} {word.toLowerCase()}</span>
            })}
          </summary>
          <ul>
            {turn.checks.map((c, i) => (
              <li key={i} className={c.status}>
                <q>{c.quote.replace(/\s*\[E[^\]]*\]/g, "")}</q>
                <span>{RULING[c.status].word}. {c.note} {c.evidence_id && <button className="cite" onClick={() => onCite(c.evidence_id)}>{c.evidence_id.slice(1)}</button>}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </motion.article>
  )
}

export default memo(Speech)
