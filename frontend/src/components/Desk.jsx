import { useEffect, useRef, useState } from "react"
import { motion } from "framer-motion"
import { Mic, Square } from "lucide-react"
import { api } from "../lib/api.js"
import { canListen, listen } from "../lib/browser.js"
import { wordCount } from "../lib/text.js"

const TASK = {
  constructive: "Make about three points. Leave a blank line between them.",
  rebuttal: "Answer the other side's points. Tap one to reply to it by number.",
  closing: "No new arguments. Say why your side won.",
  question: "Ask one question about what they just said.",
  answer: "Answer the question directly.",
  floor: "You are the audience. Ask both sides one question.",
}

const OFFER = 20

/** Where a person writes their speech, or asks the audience question. */
export default function Desk({ id, waiting }) {
  const [text, setText] = useState("")
  const [left, setLeft] = useState(waiting.seconds)
  const [error, setError] = useState("")
  const [sending, setSending] = useState(false)
  const [stopListening, setStopListening] = useState(null)
  const area = useRef(null)
  const floor = waiting.kind === "floor"
  const words = wordCount(text)
  const [spare, setSpare] = useState(OFFER) // seconds before the moderator asks instead

  useEffect(() => {
    area.current?.focus({ preventScroll: true })
    const ends = Date.now() + waiting.seconds * 1000
    const timer = setInterval(() => setLeft(Math.max(0, Math.round((ends - Date.now()) / 1000))), 500)
    return () => clearInterval(timer)
  }, [waiting])
  useEffect(() => () => stopListening?.(), [stopListening])

  const send = async (words_) => {
    setSending(true)
    setError("")
    stopListening?.()
    try {
      await api.speak(id, waiting.id, words_)
    } catch (problem) {
      setError(problem.message)
      setSending(false)
    }
  }
  // An audience question is an offer. If nobody takes it up, the debate goes on.
  const quiet = floor && !text && !stopListening && !sending
  useEffect(() => {
    if (!quiet) return
    const timer = setTimeout(() => {
      if (spare > 1) setSpare(spare - 1)
      else api.speak(id, waiting.id, "").catch(() => {}) // someone answered a moment earlier
    }, 1000)
    return () => clearTimeout(timer)
  }, [quiet, spare, id, waiting.id])
  const reply = (point) => {
    setText((t) => `${t.trimEnd()}${t.trim() ? "\n\n" : ""}## ${point.id}: `)
    area.current?.focus()
  }
  const dictate = () => {
    if (stopListening) { stopListening(); return }
    const stop = listen((said) => setText((t) => `${t}${t && !/\s$/.test(t) ? " " : ""}${said}`), () => setStopListening(null))
    setStopListening(() => stop)
  }

  return (
    <motion.form className={`desk ${waiting.side}`} initial={{ y: "105%" }} animate={{ y: 0 }} exit={{ y: "105%" }}
      transition={{ type: "spring", stiffness: 230, damping: 30 }} onSubmit={(e) => { e.preventDefault(); send(text) }}>
      <div className="desk-head">
        <span className="who">{floor ? "Your question" : `Your ${waiting.title.toLowerCase()}, ${waiting.side === "pro" ? "for" : "against"} the motion`}</span>
        <span className="desk-task">{TASK[waiting.kind]}</span>
        {left < 300 && <time>{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</time>}
      </div>
      {waiting.question && <p className="desk-question">{waiting.question}</p>}
      {waiting.kind === "rebuttal" && waiting.open_points.length > 0 && (
        <div className="desk-points">
          {waiting.open_points.map((p) => <button type="button" key={p.id} onClick={() => reply(p)}><b>{p.id}</b> {p.title}</button>)}
        </div>
      )}
      <textarea ref={area} value={text} maxLength={6000} rows={floor || waiting.kind === "question" ? 2 : 6}
        aria-label={floor ? "Your question" : "Your speech"} onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && words >= 3) send(text) }} />
      {error && <p className="notice" role="alert">{error}</p>}
      <div className="desk-foot">
        <span className={words > waiting.words * 1.5 ? "over" : ""}>{words} of about {waiting.words} words</span>
        {canListen && (
          <button type="button" className="chip-button" onClick={dictate}>
            {stopListening ? <><Square size={14} /> Stop dictating</> : <><Mic size={16} /> Dictate</>}
          </button>
        )}
        {floor && <button type="button" className="chip-button" disabled={sending} onClick={() => send("")}>{quiet ? `Someone else asks in ${spare}` : "Let someone else ask"}</button>}
        <button className="start" disabled={sending || words < 3}>{floor ? "Ask it" : "Deliver it"}</button>
      </div>
    </motion.form>
  )
}
