import { useState } from "react"
import { Volume2, VolumeX } from "lucide-react"
import { bell, remember } from "../lib/browser.js"

export default function TopBar({ children }) {
  const [sound, setSound] = useState(() => Boolean(remember("sound")))
  const toggle = () => {
    remember("sound", !sound)
    setSound(!sound)
    if (!sound) bell(1)
  }
  return (
    <header className="topbar">
      <a className="wordmark" href="#/">DebateArena</a>
      <nav>
        {children}
        <a href="#/history">Past debates</a>
        <button className="icon" onClick={toggle} aria-pressed={sound} aria-label={sound ? "Turn the bell off" : "Turn the bell on"} title={sound ? "Bell on" : "Bell off"}>
          {sound ? <Volume2 size={19} /> : <VolumeX size={19} />}
        </button>
      </nav>
    </header>
  )
}
