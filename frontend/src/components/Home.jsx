import { useEffect, useRef, useState } from "react"
import { AnimatePresence, motion, useReducedMotion } from "framer-motion"
import { Dices, SlidersHorizontal } from "lucide-react"
import { api } from "../lib/api.js"
import { remember } from "../lib/browser.js"
import { FORMATS, MOTIONS, STYLES } from "../data/motions.js"
import TopBar from "./TopBar.jsx"

export function Shape({ shape }) {
  return (
    <span className="shape" aria-hidden="true">
      {shape.map((phase, i) => (
        <span key={i}>{phase.map((side, j) => <i key={j} className={side} />)}</span>
      ))}
    </span>
  )
}

function Choice({ legend, options, value, onChange }) {
  return (
    <fieldset className="choice">
      <legend>{legend}</legend>
      <div>
        {options.map(([id, name]) => (
          <label key={String(id)} className={value === id ? "on" : ""}>
            <input type="radio" name={legend} checked={value === id} onChange={() => onChange(id)} />
            {name}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

/** Moves the dividing line towards the pointer, giving that side more room. */
function useDivide(ref) {
  const still = useReducedMotion()
  useEffect(() => {
    const el = ref.current
    if (!el || still || !matchMedia("(hover: hover)").matches) return
    let goal = 50, now = 50, frame = 0
    const draw = () => {
      now += (goal - now) * 0.09
      el.style.setProperty("--split", now.toFixed(2))
      frame = Math.abs(goal - now) > 0.04 ? requestAnimationFrame(draw) : 0
    }
    const aim = (value) => { goal = value; frame ||= requestAnimationFrame(draw) }
    const move = (e) => aim(50 - (e.clientX / innerWidth - 0.5) * 26)
    const leave = () => aim(50)
    el.addEventListener("pointermove", move)
    el.addEventListener("pointerleave", leave)
    return () => {
      cancelAnimationFrame(frame)
      el.removeEventListener("pointermove", move)
      el.removeEventListener("pointerleave", leave)
    }
  }, [ref, still])
}

export default function Home({ onEnter }) {
  const hero = useRef(null)
  const box = useRef(null)
  const [pick, setPick] = useState(0)
  const [topic, setTopic] = useState("")
  const [options, setOptions] = useState(() => ({
    format: "oxford", human: null, rigor: "full", research: true, pro_style: "analyst", con_style: "analyst", ...remember("options"),
  }))
  const [more, setMore] = useState(false)
  const [health, setHealth] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  useDivide(hero)

  const check = () => api.health().then(setHealth).catch(() => setHealth({ ready: false, offline: true }))
  useEffect(() => { check() }, [])
  useEffect(() => {
    if (topic) return
    const timer = setInterval(() => setPick((p) => (p + 1) % MOTIONS.length), 5200)
    return () => clearInterval(timer)
  }, [topic])

  const set = (change) => setOptions((o) => {
    const next = { ...o, ...change }
    remember("options", next)
    return next
  })
  const idea = MOTIONS[pick]
  const known = MOTIONS.find((m) => m.motion === topic)
  const lines = topic ? known : idea
  const format = FORMATS.find((f) => f.id === options.format) ?? FORMATS[1]

  const shuffle = () => {
    const next = (pick + 1) % MOTIONS.length
    setPick(next)
    setTopic(MOTIONS[next].motion)
  }
  const start = async (event) => {
    event.preventDefault()
    const motionText = topic.trim() || idea.motion
    setError("")
    setBusy(true)
    try {
      const { id } = await api.start({ topic: motionText, ...options })
      onEnter(id, motionText)
    } catch (problem) {
      setError(problem.message)
      setBusy(false)
    }
  }
  const choose = (id) => {
    set({ format: id })
    hero.current.scrollIntoView({ behavior: "smooth" })
    setTimeout(() => box.current?.focus({ preventScroll: true }), 500)
  }

  return (
    <div className="home">
      <section className="hero" ref={hero}>
        <div className="half pro" /><div className="half con" />
        <TopBar />
        <h1 className="sr">DebateArena: two AI speakers argue your motion, a panel of judges decides</h1>
        {["pro", "con"].map((side) => (
          <div key={side} className={`corner ${side}`} aria-hidden="true">
            <span className="giant">{side === "pro" ? "Pro" : "Con"}</span>
            <AnimatePresence mode="wait">
              <motion.p key={lines ? lines[side] : "own"} initial={{ opacity: 0, x: side === "pro" ? -26 : 26 }}
                animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: side === "pro" ? -14 : 14 }} transition={{ duration: 0.32 }}>
                {lines ? lines[side] : side === "pro" ? "One speaker defends your motion." : "The other takes it apart."}
              </motion.p>
            </AnimatePresence>
          </div>
        ))}

        <form className="slab" onSubmit={start}>
          <label className="motion-field">
            <span>What should they debate?</span>
            <span className="motion-row">
              <textarea ref={box} rows={1} maxLength={240} value={topic} placeholder={idea.motion}
                onChange={(e) => setTopic(e.target.value.replace(/\n/g, ""))}
                onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); e.currentTarget.form.requestSubmit() } }} />
              <button type="button" className="icon" onClick={shuffle} aria-label="Suggest a motion" title="Suggest a motion"><Dices size={22} /></button>
            </span>
          </label>

          <div className="slab-row">
            <Choice legend="You are" value={options.human} onChange={(human) => set({ human })}
              options={[[null, "Watching"], ["pro", "Arguing pro"], ["con", "Arguing con"]]} />
            <button type="button" className={`chip-button ${more ? "on" : ""}`} onClick={() => setMore(!more)} aria-expanded={more}>
              <SlidersHorizontal size={16} /> {format.name}
            </button>
            <button className="start" disabled={busy || (health && !health.ready)}>{busy ? "Opening" : "Start the debate"}</button>
          </div>

          <AnimatePresence initial={false}>
            {more && (
              <motion.div className="more" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.28 }}>
                <div className="more-inner">
                  <label className="field">Format
                    <select value={options.format} onChange={(e) => set({ format: e.target.value })}>
                      {FORMATS.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
                    </select>
                  </label>
                  {["pro", "con"].map((side) => (
                    <label className="field" key={side}>{side === "pro" ? "Pro" : "Con"} speaks like a
                      <select value={options[`${side}_style`]} disabled={options.human === side} onChange={(e) => set({ [`${side}_style`]: e.target.value })}>
                        {STYLES.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
                      </select>
                    </label>
                  ))}
                  <label className="field">Judging
                    <select value={options.rigor} onChange={(e) => set({ rigor: e.target.value })}>
                      <option value="full">Thorough: three judges, facts checked</option>
                      <option value="fast">Fast: one judge, no fact check</option>
                    </select>
                  </label>
                  <label className="tick">
                    <input type="checkbox" checked={options.research} onChange={(e) => set({ research: e.target.checked })} />
                    Find sources on Wikipedia first
                  </label>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {error && <p className="notice" role="alert">{error}</p>}
          {health && !health.ready && (
            <p className="notice">
              {health.offline ? "Live debates need DebateArena running on your computer." : health.message}{" "}
              {!health.offline && <button type="button" className="link" onClick={check}>Check again</button>}
            </p>
          )}
          <p className="aside">
            <button type="button" className="link" onClick={() => onEnter("sample", MOTIONS[0].motion)}>Watch the sample debate</button>
            {health?.ready && <span>Running on {health.model}</span>}
          </p>
        </form>
      </section>

      <section className="patterns">
        <h2>Six ways to argue</h2>
        <p className="lead">Each block is a turn: <b className="ink-pro">pro</b>, <b className="ink-con">con</b> or <b>the audience</b>.</p>
        <ul>
          {FORMATS.map((f) => (
            <li key={f.id}>
              <button onClick={() => choose(f.id)} aria-pressed={options.format === f.id}>
                <span className="pattern-name">{f.name}</span>
                <Shape shape={f.shape} />
                <span className="pattern-text">{f.tagline}. <em>{f.best_for}.</em></span>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="fair">
        <h2>Why you can trust the result</h2>
        <dl>
          <div><dt>Sources come first</dt><dd>Both sides argue from the same numbered passages. A citation to a source that does not exist, or a figure found in none of them, is marked on the page.</dd></div>
          <div><dt>Judges read it twice</dt><dd>AI judges tend to favour whoever they read first. Each one reads pro first, then con first, and the scores are averaged.</dd></div>
          <div><dt>Quotes must be real</dt><dd>When a judge quotes a speaker, the sentence is looked up in the transcript. If nobody said it, it is thrown away.</dd></div>
          <div><dt>Silence is recorded</dt><dd>The flow sheet follows every point. If one side never answers an argument, everyone can see it, and it costs them.</dd></div>
        </dl>
      </section>
    </div>
  )
}
