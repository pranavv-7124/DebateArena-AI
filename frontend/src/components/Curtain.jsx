import { useEffect, useRef } from "react"
import { motion } from "framer-motion"

const EASE = [0.76, 0, 0.18, 1]

export default function Curtain({ motion: text, onClosed, onDone }) {
  const calls = useRef({ onClosed, onDone })
  useEffect(() => { calls.current = { onClosed, onDone } })
  useEffect(() => {
    const timers = [
      setTimeout(() => calls.current.onClosed(), 900),
      setTimeout(() => calls.current.onDone(), 1850),
    ]
    return () => timers.forEach(clearTimeout)
  }, [])

  return (
    <motion.div className="curtain" exit={{ height: "12px" }} transition={{ duration: 0.75, ease: EASE }}>
      <motion.div className="curtain-half pro" initial={{ x: "-104%" }} animate={{ x: 0 }} transition={{ duration: 0.6, ease: EASE }} />
      <motion.div className="curtain-half con" initial={{ x: "104%" }} animate={{ x: 0 }} transition={{ duration: 0.6, ease: EASE }} />
      <motion.p
        className="curtain-motion"
        initial={{ opacity: 0, fontStretch: "70%" }}
        animate={{ opacity: 1, fontStretch: "112%" }}
        exit={{ opacity: 0, transition: { duration: 0.2 } }}
        transition={{ delay: 0.45, duration: 0.9, ease: [0.2, 0.8, 0.2, 1] }}
      >
        {text}
      </motion.p>
    </motion.div>
  )
}
