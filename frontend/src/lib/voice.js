// Plays the cast's voices and moves their lips. Order of preference:
// a recorded clip (sample debate), the local voice model, the browser's own voices.
import { HALL, personById } from "./people.js"

let recorded // promise of { "person|text": file }
let model = false // is the local voice model installed?
let context, analyser, player
const clips = new Map()

export const useModel = (ready) => { model = ready }
const mouth = (open) => document.documentElement.style.setProperty("--mouth", open.toFixed(2))
export const flap = () => mouth(0.15 + Math.random() * 0.75)
export const shut = () => mouth(0)

export function unlock() {
  // Browsers only allow sound after a click, so this runs inside one.
  try {
    context ??= new AudioContext()
    context.resume()
    if (!player) {
      player = new Audio()
      analyser = context.createAnalyser()
      analyser.fftSize = 512
      context.createMediaElementSource(player).connect(analyser).connect(context.destination)
    }
  } catch {
    /* no audio device */
  }
}

/** Fetches a line ahead of time. Resolves to a playable address, or null. */
export function prepare(person, text) {
  const key = `${person}|${text}`
  if (!clips.has(key)) {
    clips.set(key, (async () => {
      recorded ??= fetch("./voice/manifest.json").then((r) => r.json()).catch(() => ({}))
      const file = (await recorded)[key]
      if (file) return `./voice/${file}`
      if (!model) return null
      const reply = await fetch("/api/voice", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ person, text }) })
      if (!reply.ok) return null
      return URL.createObjectURL(await reply.blob())
    })().catch(() => null))
    if (clips.size > 160) {
      const [oldest, address] = clips.entries().next().value
      clips.delete(oldest)
      address.then((url) => url?.startsWith("blob:") && URL.revokeObjectURL(url))
    }
  }
  return clips.get(key)
}

/** Says one line. Calls onProgress(0..1) along the way. Resolves false if it could not be said. */
export async function say(person, text, control, onProgress = () => {}) {
  const url = await prepare(person, text)
  if (control.stopped()) return true
  if (url) {
    unlock()
    if (player && context.state !== "closed" && await playClip(url, control, onProgress)) return true
  }
  return browserSay(person, text, control, onProgress)
}

function playClip(url, control, onProgress) {
  return new Promise((resolve) => {
    const levels = new Uint8Array(analyser.fftSize)
    let frame, started = false
    const finish = (ok) => {
      cancelAnimationFrame(frame)
      clearTimeout(giveUp)
      player.onended = player.onerror = null
      player.pause()
      shut()
      resolve(ok)
    }
    const giveUp = setTimeout(() => !started && finish(false), 4000)
    const watch = () => {
      if (control.stopped()) return finish(true)
      if (started && !player.ended && control.paused() !== player.paused) {
        if (control.paused()) player.pause()
        else player.play().catch(() => {})
      }
      player.playbackRate = control.speed()
      analyser.getByteTimeDomainData(levels)
      let sum = 0
      for (const v of levels) sum += (v - 128) ** 2
      mouth(control.paused() ? 0 : Math.min(1, Math.sqrt(sum / levels.length) / 20))
      if (player.duration) onProgress(player.currentTime / player.duration)
      frame = requestAnimationFrame(watch)
    }
    player.onended = () => finish(true)
    player.onerror = () => finish(false)
    player.src = url
    player.play().then(() => { started = true; watch() }).catch(() => finish(false))
  })
}

const GENDER = {
  female: /female|zira|heera|neerja|samantha|susan|hazel|karen|moira|tessa|veena|aria|jenny|sonia|libby/i,
  male: /\bmale|david|ravi|prabhat|mark|george|daniel|rishi|james|guy|ryan/i,
}
function browserSay(person, text, control, onProgress) {
  const manner = (personById(person) ?? HALL[person])?.browser
  if (!manner || !("speechSynthesis" in window) || !speechSynthesis.getVoices().length) return false
  return new Promise((resolve) => {
    const english = speechSynthesis.getVoices().filter((v) => /^en/i.test(v.lang))
    const right = english.filter((v) => GENDER[manner.gender].test(v.name))
    const words = new SpeechSynthesisUtterance(text)
    words.voice = right.find((v) => /IN/.test(v.lang)) ?? right[0] ?? english[0] ?? null
    words.pitch = manner.pitch
    words.rate = Math.min(2, manner.rate * control.speed())
    const expected = (text.length * 62) / words.rate
    let elapsed = 0, last = performance.now(), begun = false
    const finish = (ok) => { clearInterval(timer); speechSynthesis.cancel(); shut(); resolve(ok) }
    const timer = setInterval(() => {
      const now = performance.now()
      if (control.stopped()) return finish(true)
      if (control.paused()) { speechSynthesis.pause(); shut(); last = now; return }
      if (speechSynthesis.paused) speechSynthesis.resume()
      elapsed += now - last
      last = now
      if (begun) { flap(); onProgress(Math.min(0.98, elapsed / expected)) }
      if (!begun && elapsed > 3000) finish(false) // some browsers accept the text and stay silent
      if (elapsed > expected * 2.5 + 4000) finish(true)
    }, 90)
    words.onstart = () => { begun = true; elapsed = 0 }
    words.onend = () => finish(begun)
    words.onerror = () => finish(false)
    speechSynthesis.cancel()
    speechSynthesis.speak(words)
  })
}
