import { useState } from "react"
import { Volume2, VolumeX } from "lucide-react"
import { bell, remember, soundOn } from "../lib/browser.js"

export default function TopBar({ children }) {
  const [sound, setSound] = useState(() => soundOn())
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
        <button className="icon" onClick={toggle} aria-pressed={sound} aria-label={sound ? "Turn voices and sound off" : "Turn voices and sound on"} title={sound ? "Voices on" : "Voices off"}>
          {sound ? <Volume2 size={19} /> : <VolumeX size={19} />}
        </button>
      </nav>
    </header>
  )
}
