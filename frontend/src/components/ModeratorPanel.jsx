import { motion } from "framer-motion"
import { Mic2 } from "lucide-react"

function ModeratorPanel({ text }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      animate={{ opacity: 1, y: 0 }}
      className="mt-8 rounded-[26px] border border-violet-400/15 bg-violet-400/[0.035] p-6"
    >
      <div className="flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-violet-400/20 bg-violet-400/10">
          <Mic2 size={20} className="text-violet-300" />
        </div>

        <div>
          <p className="text-[10px] font-semibold tracking-[0.25em] text-violet-300">
            MODERATOR AGENT
          </p>

          <h3 className="mt-1 text-xl font-black">
            Debate briefing
          </h3>
        </div>
      </div>

      <p className="mt-5 whitespace-pre-line text-sm leading-7 text-white/45">
        {text}
      </p>
    </motion.div>
  )
}

export default ModeratorPanel