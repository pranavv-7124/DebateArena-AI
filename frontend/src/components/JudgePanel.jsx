import { motion } from "framer-motion"
import { Gavel, LoaderCircle } from "lucide-react"

function JudgePanel() {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      className="mt-10 rounded-[28px] border border-violet-400/15 bg-violet-400/[0.035] p-8 text-center"
    >
      <motion.div
        animate={{ rotate: 360 }}
        transition={{
          duration: 1.3,
          repeat: Infinity,
          ease: "linear",
        }}
        className="mx-auto flex h-16 w-16 items-center justify-center rounded-full border border-violet-400/20 bg-violet-500/10"
      >
        <LoaderCircle
          size={26}
          className="text-violet-300"
        />
      </motion.div>

      <div className="mt-6 flex items-center justify-center gap-2 text-violet-300">
        <Gavel size={16} />

        <span className="text-[10px] font-semibold tracking-[0.25em]">
          JUDGE ANALYZING
        </span>
      </div>

      <h3 className="mt-3 text-2xl font-black">
        Evaluating argument quality
      </h3>

      <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-white/35">
        Comparing logic, relevance, rebuttal strength and persuasiveness.
      </p>
    </motion.div>
  )
}

export default JudgePanel