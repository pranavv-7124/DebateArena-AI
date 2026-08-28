import { motion } from "framer-motion"
import { Bot, ShieldCheck, Zap } from "lucide-react"

function AgentCard({ side }) {
  const isPro = side === "pro"

  return (
    <motion.div
      initial={{
        opacity: 0,
        x: isPro ? -40 : 40,
      }}
      animate={{
        opacity: 1,
        x: 0,
      }}
      transition={{
        duration: 0.8,
        delay: 0.6,
      }}
      className={`relative overflow-hidden rounded-[28px] border p-6 backdrop-blur-xl ${
        isPro
          ? "border-emerald-400/15 bg-emerald-400/[0.035]"
          : "border-rose-400/15 bg-rose-400/[0.035]"
      }`}
    >
      <div
        className={`absolute -top-20 h-40 w-40 rounded-full blur-[80px] ${
          isPro
            ? "-left-10 bg-emerald-500/20"
            : "-right-10 bg-rose-500/20"
        }`}
      />

      <div className="relative">
        <div className="flex items-center justify-between">
          <div
            className={`flex h-12 w-12 items-center justify-center rounded-2xl border ${
              isPro
                ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-300"
                : "border-rose-400/20 bg-rose-400/10 text-rose-300"
            }`}
          >
            <Bot size={22} />
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isPro ? "bg-emerald-400" : "bg-rose-400"
              }`}
            />

            <span className="text-[10px] tracking-[0.22em] text-white/30">
              READY
            </span>
          </div>
        </div>

        <div className="mt-8">
          <p
            className={`text-[10px] font-semibold tracking-[0.3em] ${
              isPro ? "text-emerald-300" : "text-rose-300"
            }`}
          >
            {isPro ? "PRO AGENT" : "CON AGENT"}
          </p>

          <h3 className="mt-2 text-3xl font-black tracking-tight">
            {isPro ? "AI-01" : "AI-02"}
          </h3>

          <p className="mt-3 max-w-xs text-sm leading-6 text-white/35">
            {isPro
              ? "Constructs the strongest possible case in support of the proposition."
              : "Challenges the proposition through counterarguments and critical reasoning."}
          </p>
        </div>

        <div className="mt-7 flex gap-2">
          <div className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.03] px-3 py-2">
            <Zap size={12} className="text-white/40" />
            <span className="text-[9px] tracking-wider text-white/30">
              GEMMA 3
            </span>
          </div>

          <div className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.03] px-3 py-2">
            <ShieldCheck size={12} className="text-white/40" />
            <span className="text-[9px] tracking-wider text-white/30">
              ACTIVE
            </span>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

export default AgentCard