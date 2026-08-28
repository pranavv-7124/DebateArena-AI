import { motion } from "framer-motion"
import { ArrowRight, Sparkles } from "lucide-react"
import { useState } from "react"

function TopicInput({ onStart }) {
  const [topic, setTopic] = useState("")

  const handleSubmit = () => {
    const cleaned = topic.trim()

    if (!cleaned) return

    onStart(cleaned)
  }

  const handleKeyDown = (event) => {
    if (event.key === "Enter") {
      handleSubmit()
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 25 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.7, delay: 0.35 }}
      className="mx-auto mt-10 w-full max-w-3xl"
    >
      <div className="rounded-[26px] border border-white/10 bg-white/[0.04] p-2 shadow-[0_30px_100px_rgba(0,0,0,0.5)] backdrop-blur-2xl">
        <div className="flex flex-col gap-2 rounded-[20px] border border-white/[0.04] bg-black/30 p-2 sm:flex-row">

          <div className="flex flex-1 items-center">
            <Sparkles
              size={17}
              className="ml-4 shrink-0 text-violet-400"
            />

            <input
              type="text"
              value={topic}
              onChange={(event) => setTopic(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Enter a motion worth debating..."
              className="h-14 w-full bg-transparent px-4 text-sm text-white outline-none placeholder:text-white/20 sm:text-base"
            />
          </div>

          <button
            type="button"
            onClick={handleSubmit}
            className="group flex h-14 items-center justify-center gap-3 rounded-2xl bg-white px-6 text-sm font-bold text-black transition-all duration-300 hover:scale-[1.02] hover:bg-violet-100"
          >
            ENTER ARENA

            <ArrowRight
              size={17}
              className="transition-transform group-hover:translate-x-1"
            />
          </button>

        </div>
      </div>

      <div className="mt-4 flex flex-wrap justify-center gap-x-5 gap-y-2 text-[10px] tracking-[0.15em] text-white/20">
        <span>NO SIGN-UP</span>
        <span>•</span>
        <span>LOCAL AI</span>
        <span>•</span>
        <span>MULTI-AGENT DEBATE</span>
      </div>
    </motion.div>
  )
}

export default TopicInput