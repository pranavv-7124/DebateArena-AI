// Splits a speech into blocks and inline pieces so citations and checked
// sentences can be marked without ever injecting HTML.

const CITATION = /\[\s*(E\d{1,2}(?:\s*[,;&]\s*E\d{1,2})*)\s*\]/i
const plain = (s) => s.toLowerCase().replace(/\[\s*E[^\]]*\]/gi, "").replace(/[^a-z0-9]+/g, "")

export function blocks(text) {
  const out = []
  for (const chunk of text.split(/\n+/)) {
    const line = chunk.trim()
    if (!line || /^#+$/.test(line)) continue // blank, or a heading still being typed
    const heading = line.match(/^#{1,6}\s+(.*)$/) || line.match(/^(?:\d+[.)]\s*)?\*\*(.+?)\*\*[:.]?$/)
    if (heading) {
      const title = heading[1].replace(/\*\*/g, "").replace(/\s*#+$/, "")
      const ref = title.match(/^(?:answering\s+)?\[?([PC]\d{1,2})\]?\s*[:.,)–—-]*\s*(.*)$/i)
      out.push({ heading: true, ref: ref?.[1].toUpperCase() ?? null, text: ref ? ref[2] : title })
    } else {
      out.push({ heading: false, text: line })
    }
  }
  return out
}

/** Cuts a paragraph into sentences, each carrying the mark that applies to it. */
export function sentences(text, marks = []) {
  const parts = text.match(/[^.!?]+(?:[.!?]+["'”’)]*(?=\s|$)|[.!?]+(?=\S)[^.!?]*)*[.!?]*["'”’)]*\s*/g) ?? [text]
  return parts.map((part) => {
    const have = plain(part)
    const mark = have.length > 12 && marks.find((m) => {
      const want = plain(m.quote)
      return want && (want.includes(have) || have.includes(want))
    })
    return { text: part, mark: mark || null }
  })
}

/** Cuts a sentence into plain text, bold text and citation tags. */
export function inline(text) {
  const out = []
  let rest = text
  while (rest) {
    const cite = rest.match(CITATION)
    const bold = rest.match(/\*\*(.+?)\*\*/)
    const next = [cite, bold].filter(Boolean).sort((a, b) => a.index - b.index)[0]
    if (!next) {
      out.push({ text: rest })
      break
    }
    if (next.index) out.push({ text: next === cite ? rest.slice(0, next.index).trimEnd() : rest.slice(0, next.index) })
    if (next === cite) next[1].match(/E\d+/gi).forEach((id) => out.push({ cite: id.toUpperCase() }))
    else out.push({ text: next[1], bold: true })
    rest = rest.slice(next.index + next[0].length)
  }
  return out
}

export const wordCount = (text) => (text.trim() ? text.trim().split(/\s+/).length : 0)

export const spoken = (text) => text.replace(/\[\s*E[^\]]*\]/gi, "").replace(/^#+\s*(?:[PC]\d+:\s*)?/gm, "").replace(/\*\*/g, "")
