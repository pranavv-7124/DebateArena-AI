async function call(path, options = {}) {
  const reply = await fetch(`/api${path}`, {
    ...options,
    headers: options.body ? { "Content-Type": "application/json" } : undefined,
  })
  const isJson = reply.headers.get("content-type")?.includes("json")
  const data = isJson ? await reply.json() : null
  if (!reply.ok || !isJson) {
    const detail = Array.isArray(data?.detail) ? data.detail[0]?.msg : data?.detail
    throw new Error(detail || "The debate server did not answer.")
  }
  return data
}
const post = (path, body) => call(path, { method: "POST", body: JSON.stringify(body) })

export const api = {
  health: () => call("/health"),
  start: (options) => post("/debates", options),
  warm: (model) => post("/warm", { model }),
  list: () => call("/debates"),
  read: (id) => call(`/debates/${id}`),
  remove: (id) => call(`/debates/${id}`, { method: "DELETE" }),
  speak: (id, turnId, text) => post(`/debates/${id}/turns/${turnId}`, { text }),
  vote: (id, when, side) => post(`/debates/${id}/votes`, { when, side }),
  follow(id, onEvent, onLost) {
    const source = new EventSource(`/api/debates/${id}/events`)
    let failures = 0
    source.onmessage = (message) => {
      failures = 0
      const event = JSON.parse(message.data)
      if (event.type === "done" || event.type === "error") source.close()
      onEvent(event)
    }
    source.onerror = () => {
      // The browser retries by itself and resumes from the last event.
      if (source.readyState === EventSource.CLOSED || ++failures > 4) {
        source.close()
        onLost()
      }
    }
    return () => source.close()
  },
}
