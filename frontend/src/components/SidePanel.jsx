import { useEffect, useRef } from "react"
import { AnimatePresence, motion } from "framer-motion"
import { ExternalLink } from "lucide-react"
import { nameOf } from "../lib/people.js"

const STATUS = { open: "No reply yet", answered: "Answered", defended: "Answered, then defended", dropped: "Never answered" }

export function FlowSheet({ flow, setup, onJump }) {
  if (!flow.length) return <p className="empty">Each point appears here as it is made, followed by every reply to it.</p>
  return (
    <div className="flow">
      {["pro", "con"].map((side) => {
        const threads = flow.filter((t) => t.side === side)
        return threads.length > 0 && (
          <section key={side}>
            <h4>{nameOf(setup, side)}: points made {side === "pro" ? "for" : "against"}</h4>
            <ol>
              <AnimatePresence initial={false}>
                {threads.map((thread) => (
                  <motion.li key={thread.id} layout initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} className={`thread ${thread.status}`}>
                    <button className={`node ${side}`} onClick={() => onJump(thread.turn_id)}><b>{thread.id}</b>{thread.title}</button>
                    {thread.replies.map((reply, i) => (
                      <motion.button key={i} className={`node reply ${reply.side}`} onClick={() => onJump(reply.turn_id)}
                        initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }}>{reply.title}</motion.button>
                    ))}
                    <span className="thread-status">{STATUS[thread.status]}</span>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ol>
          </section>
        )
      })}
    </div>
  )
}

function Sources({ evidence, focus }) {
  const list = useRef(null)
  useEffect(() => {
    if (focus) list.current?.querySelector(`[data-id="${focus.id}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" })
  }, [focus])
  if (!evidence) return <p className="empty">Sources appear here once they have been found.</p>
  if (!evidence.items.length) {
    return <p className="empty">{evidence.searched ? "No sources could be reached, so both sides argue from reasoning alone." : "Source search was turned off, so both sides argue from reasoning alone."}</p>
  }
  return (
    <ol className="sources" ref={list}>
      {evidence.items.map((e) => (
        <li key={e.id} data-id={e.id} className={focus?.id === e.id ? "lit" : ""}>
          <span className="cite">{e.id.slice(1)}</span>
          <div><a href={e.url} target="_blank" rel="noreferrer">{e.title} <ExternalLink size={13} /></a><p>{e.text}</p></div>
        </li>
      ))}
    </ol>
  )
}

function Brief({ brief, setup }) {
  if (!brief) return <p className="empty">The moderator is still framing the motion.</p>
  return (
    <div className="brief-panel">
      <p>{brief.context}</p>
      {brief.definitions.length > 0 && <><h4>Terms</h4><ul>{brief.definitions.map((d) => <li key={d}>{d}</li>)}</ul></>}
      {brief.pro_burden && <><h4>{nameOf(setup, "pro")}'s side of it</h4><p>{brief.pro_burden}</p></>}
      {brief.con_burden && <><h4>{nameOf(setup, "con")}'s side of it</h4><p>{brief.con_burden}</p></>}
      <h4>The question</h4><p>{brief.key_question}</p>
    </div>
  )
}

const TABS = [["flow", "Flow sheet"], ["sources", "Sources"], ["brief", "Briefing"]]

export default function SidePanel({ state, tab, setTab, open, setOpen, focus, onJump }) {
  return (
    <aside className={`panel ${open ? "open" : ""}`}>
      <div className="tabs" role="tablist">
        {TABS.map(([id, name]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => { setOpen(tab !== id || !open); setTab(id) }}>
            {name}
            {tab === id && <motion.span layoutId="tab" className="tab-line" transition={{ type: "spring", stiffness: 420, damping: 36 }} />}
          </button>
        ))}
      </div>
      <div className="panel-body" role="tabpanel">
        {tab === "flow" && <FlowSheet flow={state.flow} setup={state.setup} onJump={onJump} />}
        {tab === "sources" && <Sources evidence={state.evidence} focus={focus} />}
        {tab === "brief" && <Brief brief={state.brief} setup={state.setup} />}
      </div>
    </aside>
  )
}
