import { Swords, Code2 } from "lucide-react"
import { motion } from "framer-motion"

function Navbar() {
  const openGitHub = () => {
    window.open(
      "https://github.com/",
      "_blank"
    )
  }

  return (
    <motion.nav
      initial={{ opacity: 0, y: -20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6 }}
      className="relative z-50 mx-auto flex w-full max-w-7xl items-center justify-between px-6 py-7"
    >
      {/* LEFT - BRAND */}
      <div className="flex items-center gap-3">

        <motion.div
          whileHover={{
            scale: 1.05,
            rotate: -3,
          }}
          className="flex h-11 w-11 items-center justify-center rounded-xl border border-violet-400/20 bg-violet-500/10 shadow-[0_0_30px_rgba(139,92,246,0.08)]"
        >
          <Swords
            size={21}
            className="text-violet-300"
          />
        </motion.div>


        <div>

          <div className="text-sm font-black tracking-[0.18em]">
            DEBATE
            <span className="text-violet-400">
              ARENA
            </span>
          </div>

          <div className="mt-1 text-[9px] tracking-[0.3em] text-white/30">
            MULTI-AGENT INTELLIGENCE
          </div>

        </div>

      </div>


      {/* RIGHT */}
      <div className="flex items-center gap-3">

        {/* SYSTEM STATUS */}
        <div className="hidden items-center gap-2 rounded-full border border-emerald-400/15 bg-emerald-400/[0.05] px-4 py-2 sm:flex">

          <motion.span
            animate={{
              opacity: [0.35, 1, 0.35],
              scale: [0.8, 1, 0.8],
            }}
            transition={{
              duration: 1.8,
              repeat: Infinity,
            }}
            className="h-1.5 w-1.5 rounded-full bg-emerald-400"
          />

          <span className="text-[10px] font-semibold tracking-[0.2em] text-emerald-300">
            SYSTEM ONLINE
          </span>

        </div>


        {/* GITHUB BUTTON */}
        <motion.button
          type="button"
          whileHover={{
            scale: 1.08,
          }}
          whileTap={{
            scale: 0.94,
          }}
          onClick={openGitHub}
          title="View project source"
          className="flex h-10 w-10 items-center justify-center rounded-full border border-white/10 bg-white/[0.03] text-white/50 transition-all duration-300 hover:border-violet-400/30 hover:bg-violet-400/10 hover:text-violet-300"
        >
          <Code2 size={17} />
        </motion.button>

      </div>

    </motion.nav>
  )
}

export default Navbar