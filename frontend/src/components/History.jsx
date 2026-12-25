import { useEffect, useState } from "react"
import { AnimatePresence, motion } from "framer-motion"
import { Trash2 } from "lucide-react"
import { api } from "../lib/api.js"
import { peopleOf } from "../lib/people.js"
import TopBar from "./TopBar.jsx"

const names = (d) => d.names ?? { pro: peopleOf().pro.name, con: peopleOf().con.name }

export default function History({ onEnter }) {
  const [items, setItems] = useState(null)
  const [find, setFind] = useState("")
  const [asking, setAsking] = useState(null)
  const [error, setError] = useState("")
  useEffect(() => { api.list().then(setItems).catch(() => { setItems([]); setError("Saved debates appear here when DebateArena is running on your computer.") }) }, [])

  const remove = async (id) => {
    try {
      await api.remove(id)
      setItems((all) => all.filter((d) => d.id !== id))
    } catch (problem) { setError(problem.message) }
    setAsking(null)
  }
  const all = items ?? []
  const shown = all.filter((d) => d.motion.toLowerCase().includes(find.toLowerCase()))
  const pro = all.filter((d) => d.winner === "pro").length
  const voted = all.filter((d) => d.votes.before && d.votes.after)
  const changed = voted.filter((d) => d.votes.before !== d.votes.after).length
  const yours = all.filter((d) => d.human)

  return (
    <div className="history">
      <TopBar />
      <main>
        <h1>Past debates</h1>
        {all.length > 0 && (
          <>
            <div className="tally" style={{ "--share": Math.round((pro / all.length) * 100) }} role="img" aria-label={`The side in favour won ${pro}, the side against won ${all.length - pro}`}>
              <span>For won {pro}</span><span>Against won {all.length - pro}</span>
            </div>
            <p className="lead">
              {voted.length > 0 && `You changed your mind in ${changed} of ${voted.length} debates you voted on. `}
              {yours.length > 0 && `You argued ${yours.length} and won ${yours.filter((d) => d.human === d.winner).length}.`}
            </p>
            {all.length > 5 && <input className="find" type="search" placeholder="Find a motion" aria-label="Find a motion" value={find} onChange={(e) => setFind(e.target.value)} />}
          </>
        )}
        {error && <p className="notice">{error}</p>}
        {items && !all.length && (
          <div className="nothing"><p>{error ? "The sample debate works without it." : "Finished debates are saved here so you can watch them again."}</p>
            <button className="start" onClick={() => onEnter("sample", "AI should replace human teachers")}>Watch the sample debate</button></div>
        )}
        <ul className="records">
          <AnimatePresence>
            {shown.map((d) => (
              <motion.li key={d.id} layout exit={{ opacity: 0, x: 40 }}>
                <button className="record" onClick={() => onEnter(d.id, d.motion)}>
                  <span className={`tag ${d.winner}`}>{names(d)[d.winner]}</span>
                  <span className="record-motion">{d.motion}</span>
                  <span className="record-meta">{names(d).pro} {d.score.pro.toFixed(1)}, {names(d).con} {d.score.con.toFixed(1)}. {d.format_name}{d.human ? `, you argued ${d.human === "pro" ? "for" : "against"}` : ""}</span>
                  <time>{new Date(d.created_at * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}</time>
                </button>
                {asking === d.id
                  ? <span className="confirm"><button className="chip-button" onClick={() => remove(d.id)}>Delete</button><button className="link" onClick={() => setAsking(null)}>Keep</button></span>
                  : <button className="icon" onClick={() => setAsking(d.id)} aria-label={`Delete ${d.motion}`}><Trash2 size={17} /></button>}
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
        {all.length > 0 && !shown.length && <p className="empty">No motion matches “{find}”.</p>}
      </main>
    </div>
  )
}
