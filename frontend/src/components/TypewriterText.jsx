import { useEffect, useState } from "react"

function TypewriterText({
  text = "",
  speed = 8,
  onComplete,
}) {
  const [visibleText, setVisibleText] = useState("")

  useEffect(() => {
    setVisibleText("")

    if (!text) {
      onComplete?.()
      return
    }

    let index = 0

    const interval = setInterval(() => {
      index += 1
      setVisibleText(text.slice(0, index))

      if (index >= text.length) {
        clearInterval(interval)
        onComplete?.()
      }
    }, speed)

    return () => clearInterval(interval)
  }, [text, speed, onComplete])

  return (
    <span className="whitespace-pre-line">
      {visibleText}

      <span className="ml-1 inline-block h-4 w-[2px] animate-pulse bg-white/40 align-middle" />
    </span>
  )
}

export default TypewriterText