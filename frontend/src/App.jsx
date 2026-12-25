import { useCallback, useEffect, useState } from "react"
import { AnimatePresence, MotionConfig } from "framer-motion"
import Home from "./components/Home.jsx"
import Arena from "./components/Arena.jsx"
import History from "./components/History.jsx"
import Curtain from "./components/Curtain.jsx"
import { stopReading } from "./lib/browser.js"

const route = () => {
  const [, page, id] = window.location.hash.split("/")
  return page === "debate" && id ? { page, id } : { page: page === "history" ? "history" : "home" }
}

export default function App() {
  const [at, setAt] = useState(route)
  const [curtain, setCurtain] = useState(null)

  useEffect(() => {
    const change = () => {
      stopReading()
      setAt(route())
      window.scrollTo(0, 0)
    }
    window.addEventListener("hashchange", change)
    return () => window.removeEventListener("hashchange", change)
  }, [])

  // The two halves of the page close over the motion, then fold up into the floor bar.
  const enter = useCallback((id, motion) => setCurtain({ id, motion }), [])

  return (
    <MotionConfig reducedMotion="user">
      {at.page === "home" && <Home onEnter={enter} />}
      {at.page === "history" && <History onEnter={enter} />}
      {at.page === "debate" && <Arena key={at.id} id={at.id} onEnter={enter} held={Boolean(curtain)} />}
      <AnimatePresence>
        {curtain && (
          <Curtain
            key={curtain.id}
            motion={curtain.motion}
            onClosed={() => { window.location.hash = `/debate/${curtain.id}` }}
            onDone={() => setCurtain(null)}
          />
        )}
      </AnimatePresence>
    </MotionConfig>
  )
}
