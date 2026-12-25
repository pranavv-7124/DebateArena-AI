// The bell, dictation and small stored choices. Each one is optional: a browser that
// lacks it, or blocks it, leaves the debate working.

export function remember(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(`debatearena.${key}`))
    localStorage.setItem(`debatearena.${key}`, JSON.stringify(value))
  } catch {
    /* private window or blocked storage */
  }
  return value ?? null
}

export const soundOn = () => remember("sound") ?? true

let audio
/** A small chamber bell: two struck partials that fade. */
export function bell(strikes = 1) {
  if (!soundOn()) return
  try {
    audio ??= new AudioContext()
    audio.resume()
    for (let i = 0; i < strikes; i++) {
      for (const [ratio, level] of [[1, 0.16], [2.76, 0.07], [5.4, 0.03]]) {
        const at = audio.currentTime + i * 0.34
        const tone = audio.createOscillator()
        const gain = audio.createGain()
        tone.frequency.value = 660 * ratio
        gain.gain.setValueAtTime(level, at)
        gain.gain.exponentialRampToValueAtTime(0.0001, at + 1.5 / ratio + 0.3)
        tone.connect(gain).connect(audio.destination)
        tone.start(at)
        tone.stop(at + 2)
      }
    }
  } catch {
    /* no audio device */
  }
}

const Recognition = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition)
export const canListen = Boolean(Recognition)
export function listen(onText, onEnd) {
  const ear = new Recognition()
  ear.continuous = true
  ear.lang = "en-IN"
  ear.onresult = (event) => {
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (event.results[i].isFinal) onText(event.results[i][0].transcript.trim())
    }
  }
  ear.onend = ear.onerror = onEnd
  ear.start()
  return () => ear.stop()
}

export function download(name, content, type) {
  const url = URL.createObjectURL(content instanceof Blob ? content : new Blob([content], { type }))
  const link = Object.assign(document.createElement("a"), { href: url, download: name })
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}
