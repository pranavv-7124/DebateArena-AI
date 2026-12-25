import { useEffect, useRef, useState } from "react"
import { AnimatePresence, motion, useReducedMotion } from "framer-motion"
import { ChevronLeft, ChevronRight, Dices, SlidersHorizontal, Volume2 } from "lucide-react"
import { api } from "../lib/api.js"
import { remember, soundOn } from "../lib/browser.js"
import { FORMATS, MOTIONS } from "../data/motions.js"
import { PEOPLE, lower, personById } from "../lib/people.js"
import { say, unlock, useModel as setVoiceModel } from "../lib/voice.js"
import Face from "./Face.jsx"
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

/** Moves the dividing line towards the pointer, and everyone's eyes with it. */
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
    const move = (e) => {
      aim(50 - (e.clientX / innerWidth - 0.5) * 20)
      el.style.setProperty("--look-x", ((e.clientX / innerWidth - 0.5) * 2).toFixed(2))
      el.style.setProperty("--look-y", ((e.clientY / innerHeight - 0.6) * 2).toFixed(2))
    }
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
    format: "oxford", human: null, rigor: "full", research: true, pro_person: "arjun", con_person: "meera", your_name: "", ...remember("options"),
  }))
  const [more, setMore] = useState(false)
  const [health, setHealth] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  useDivide(hero)

  const [speaker, setSpeaker] = useState(null)
  const hush = useRef(false)
  useEffect(() => () => { hush.current = true }, [])

  const check = () => api.health().then((h) => {
    setHealth(h)
    setVoiceModel(Boolean(h.voice))
    // Without a graphics card, start on the quick settings unless someone chose otherwise.
    if (h.slow && !remember("options")) setOptions((o) => ({ ...o, rigor: "fast", format: "quickfire" }))
    return h
  }).catch(() => setHealth({ ready: false, offline: true }))
  // Load the model while the motion is still being chosen, so the debate starts sooner.
  useEffect(() => {
    const model = remember("options")?.model ?? ""
    check().then((h) => h?.ready && api.warm(h.models?.some((m) => m.id === model) ? model : "").catch(() => {}))
  }, [])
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
  const models = health?.models ?? []
  const running = models.find((m) => m.id === options.model) ?? models.find((m) => m.id === health?.default)
  const slow = health?.slow && running && !running.id.startsWith("gemini")
  const format = FORMATS.find((f) => f.id === options.format) ?? FORMATS[1]

  const seat = (side, id) => {
    const across = side === "pro" ? "con" : "pro"
    // Choosing someone who is already standing opposite swaps the two of them.
    set(options[`${across}_person`] === id
      ? { [`${side}_person`]: id, [`${across}_person`]: options[`${side}_person`] }
      : { [`${side}_person`]: id })
  }
  const next = (side, move) => {
    const free = PEOPLE.filter((p) => p.id !== options[`${side === "pro" ? "con" : "pro"}_person`])
    const at = free.findIndex((p) => p.id === options[`${side}_person`])
    seat(side, free[(at + move + free.length) % free.length].id)
  }
  const hear = async (person) => {
    if (speaker) return
    unlock()
    setSpeaker(person.id)
    await say(person.id, person.hello, { stopped: () => hush.current, paused: () => false, speed: () => 1 })
    if (!hush.current) setSpeaker(null)
  }

  const shuffle = () => {
    const next = (pick + 1) % MOTIONS.length
    setPick(next)
    setTopic(MOTIONS[next].motion)
  }
  const start = async (event) => {
    event.preventDefault()
    const motionText = topic.trim() || idea.motion
    unlock()
    setError("")
    setBusy(true)
    try {
      const { id } = await api.start({ topic: motionText, ...options, model: models.some((m) => m.id === options.model) ? options.model : health.default ?? "", voice: soundOn() })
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
        <h1 className="sr">DebateArena: two people argue your motion, a panel of judges decides</h1>
        {["pro", "con"].map((side) => {
          const you = options.human === side
          const person = you ? { id: "you", name: options.your_name.trim() || "You", role: "Challenger" } : personById(options[`${side}_person`]) ?? PEOPLE[side === "pro" ? 0 : 1]
          return (
            <div key={side} className={`corner ${side}`}>
              <AnimatePresence mode="wait" initial={false}>
                <motion.div key={person.id} initial={{ opacity: 0, x: side === "pro" ? -60 : 60 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: side === "pro" ? -40 : 40 }} transition={{ duration: 0.24 }}>
                  <span className="giant" style={{ "--letters": person.name.length }}>{person.name}</span>
                </motion.div>
              </AnimatePresence>
              <p className="stand">
                {!you && <button type="button" className="icon" onClick={() => next(side, -1)} aria-label={`Previous person ${side === "pro" ? "for" : "against"}`}><ChevronLeft size={22} /></button>}
                <span>{person.role}, {side === "pro" ? "for" : "against"}</span>
                {!you && <button type="button" className="icon" onClick={() => next(side, 1)} aria-label={`Next person ${side === "pro" ? "for" : "against"}`}><ChevronRight size={22} /></button>}
              </p>
              <AnimatePresence mode="wait">
                {lines && <motion.p className="quip" key={lines[side]} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.28 }}>{lines[side]}</motion.p>}
              </AnimatePresence>
              <AnimatePresence mode="wait" initial={false}>
                <motion.div className="bust" key={person.id} initial={{ y: "70%" }} animate={{ y: 0 }} exit={{ y: "100%" }} transition={{ type: "spring", stiffness: 170, damping: 21 }}>
                  <Face who={person.id} mood={side === "pro" ? "amused" : "unmoved"} flip={side === "con"} talking={speaker === person.id} />
                </motion.div>
              </AnimatePresence>
            </div>
          )
        })}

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
              options={[[null, "Watching"], ["pro", "Arguing for"], ["con", "Arguing against"]]} />
            {options.human && (
              <label className="field your-name">Your name
                <input value={options.your_name} maxLength={24} placeholder="You" onChange={(e) => set({ your_name: e.target.value })} />
              </label>
            )}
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
                  {models.length > 1 && (
                    <label className="field">Model
                      <select value={running?.id} onChange={(e) => set({ model: e.target.value })}>
                        {models.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                      </select>
                    </label>
                  )}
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
              {health.offline ? <>Live debates run on your own computer. <a className="link" href="https://github.com/pranavv-7124/DebateArena-AI#run-it" target="_blank" rel="noreferrer">Get DebateArena</a>, or watch the recorded one below.</> : health.message}{" "}
              {!health.offline && <button type="button" className="link" onClick={check}>Check again</button>}
            </p>
          )}
          {health?.ready && slow && (
            <p className="notice">
              {running.name} is running on your processor, not a graphics card, so people keep their speeches short and may take a few seconds before they start.
            </p>
          )}
          <p className="aside">
            <button type="button" className="link" onClick={() => { unlock(); onEnter("sample", MOTIONS[0].motion) }}>Watch Arjun and Meera debate</button>
            {health?.ready && <span>Running on {running?.name ?? health.model}{health.voice ? "" : ", using your browser's voices"}</span>}
          </p>
        </form>
      </section>

      <section className="cast">
        <h2>Meet the speakers</h2>
        <p className="lead">Everyone has their own temper, blind spots and voice. Put any two of them on stage.</p>
        <ul>
          {PEOPLE.map((person) => {
            const side = ["pro", "con"].find((s) => options.human !== s && options[`${s}_person`] === person.id)
            return (
              <li key={person.id} className={side ?? ""}>
                <button className="tile" onClick={() => hear(person)} aria-label={`Hear ${person.name}`}>
                  <Face who={person.id} talking={speaker === person.id} mood={speaker === person.id ? "amused" : "unmoved"} />
                  <span className="hear"><Volume2 size={17} /></span>
                </button>
                <h3>{person.full}</h3>
                <p className="role">{person.age}, {lower(person.role)}, {person.city}</p>
                <p>{person.bio}</p>
                <div>
                  <button className="chip-button pro" aria-pressed={side === "pro"} disabled={options.human === "pro"} onClick={() => seat("pro", person.id)}>For</button>
                  <button className="chip-button con" aria-pressed={side === "con"} disabled={options.human === "con"} onClick={() => seat("con", person.id)}>Against</button>
                </div>
              </li>
            )
          })}
        </ul>
      </section>

      <section className="patterns">
        <h2>Six ways to argue</h2>
        <p className="lead">Each block is a turn: <b className="ink-pro">for</b>, <b className="ink-con">against</b> or <b>the audience</b>.</p>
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
          <div><dt>Sources come first</dt><dd>Both people argue from the same numbered passages. A citation to a source that does not exist, or a figure found in none of them, is marked on the page.</dd></div>
          <div><dt>The debate is scored twice</dt><dd>AI judges tend to favour whoever comes first. So each side takes a turn at being first, the scores are averaged, and a judge who changes sides is marked.</dd></div>
          <div><dt>Quotes must be real</dt><dd>When a judge quotes a speaker, the sentence is looked up in the transcript. If nobody said it, it is thrown away.</dd></div>
          <div><dt>Silence is recorded</dt><dd>The flow sheet follows every point. If one side never answers an argument, everyone can see it, and it costs them.</dd></div>
        </dl>
      </section>
    </div>
  )
}
