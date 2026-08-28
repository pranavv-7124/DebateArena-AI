import { useState } from "react"

import {
  AnimatePresence,
  motion,
} from "framer-motion"

import {
  BrainCircuit,
  LoaderCircle,
  Scale,
} from "lucide-react"

import Navbar from "./components/Navbar.jsx"
import TopicInput from "./components/TopicInput.jsx"
import AgentCard from "./components/AgentCard.jsx"
import DebateArena from "./components/DebateArena.jsx"


function App() {
  const [screen, setScreen] = useState("landing")
  const [debateData, setDebateData] = useState(null)
  const [error, setError] = useState("")


  // ============================================================
  // START DEBATE
  // ============================================================

  const startDebate = async (topic) => {
    setScreen("loading")
    setError("")

    try {
      const response = await fetch(
        "http://127.0.0.1:8000/debate",
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            topic,
          }),
        }
      )


      if (!response.ok) {
        throw new Error(
          `Backend returned ${response.status}`
        )
      }


      const data = await response.json()

      setDebateData(data)

      setScreen("arena")
    }

    catch (err) {
      console.error(
        "DebateArena API error:",
        err
      )

      setError(
        "Could not connect to the DebateArena backend. Make sure FastAPI and Ollama are running."
      )

      setScreen("landing")
    }
  }


  // ============================================================
  // RESET
  // ============================================================

  const resetDebate = () => {
    setDebateData(null)
    setError("")
    setScreen("landing")

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    })
  }


  // ============================================================
  // APP
  // ============================================================

  return (
    <main className="relative min-h-screen overflow-x-hidden bg-[#050507] text-white">

      {/* ======================================================
          GRID BACKGROUND
      ====================================================== */}

      <div
        className="pointer-events-none fixed inset-0 opacity-[0.035]"
        style={{
          backgroundImage: `
            linear-gradient(
              rgba(255,255,255,0.5) 1px,
              transparent 1px
            ),
            linear-gradient(
              90deg,
              rgba(255,255,255,0.5) 1px,
              transparent 1px
            )
          `,
          backgroundSize: "60px 60px",
        }}
      />


      {/* ======================================================
          AMBIENT LIGHTS
      ====================================================== */}

      <div className="pointer-events-none fixed inset-0 overflow-hidden">

        <motion.div
          animate={{
            x: [0, 30, 0],
            y: [0, -20, 0],
          }}
          transition={{
            duration: 12,
            repeat: Infinity,
            ease: "easeInOut",
          }}
          className="absolute left-[5%] top-[30%] h-[420px] w-[420px] rounded-full bg-emerald-500/[0.07] blur-[150px]"
        />


        <motion.div
          animate={{
            x: [0, -30, 0],
            y: [0, 25, 0],
          }}
          transition={{
            duration: 14,
            repeat: Infinity,
            ease: "easeInOut",
          }}
          className="absolute right-[5%] top-[30%] h-[420px] w-[420px] rounded-full bg-rose-500/[0.07] blur-[150px]"
        />


        <motion.div
          animate={{
            scale: [1, 1.15, 1],
          }}
          transition={{
            duration: 10,
            repeat: Infinity,
            ease: "easeInOut",
          }}
          className="absolute left-1/2 top-[8%] h-[480px] w-[480px] -translate-x-1/2 rounded-full bg-violet-600/[0.08] blur-[160px]"
        />

      </div>


      {/* ======================================================
          NAVBAR
      ====================================================== */}

      <Navbar />


      {/* ======================================================
          SCREEN TRANSITIONS
      ====================================================== */}

      <AnimatePresence mode="wait">

        {/* LANDING */}
        {screen === "landing" && (
          <LandingScreen
            key="landing"
            onStart={startDebate}
            error={error}
          />
        )}


        {/* LOADING */}
        {screen === "loading" && (
          <LoadingScreen
            key="loading"
          />
        )}


        {/* ARENA */}
        {screen === "arena" && debateData && (
          <DebateArena
            key="arena"
            data={debateData}
            onReset={resetDebate}
          />
        )}

      </AnimatePresence>

    </main>
  )
}


// ============================================================
// LANDING SCREEN
// ============================================================

function LandingScreen({
  onStart,
  error,
}) {
  return (
    <motion.section
      initial={{
        opacity: 0,
      }}
      animate={{
        opacity: 1,
      }}
      exit={{
        opacity: 0,
        scale: 0.98,
        filter: "blur(10px)",
      }}
      transition={{
        duration: 0.45,
      }}
      className="relative z-10 mx-auto max-w-7xl px-6 pb-12 pt-16 lg:pt-20"
    >

      {/* AI LABEL */}
      <motion.div
        initial={{
          opacity: 0,
          y: 15,
        }}
        animate={{
          opacity: 1,
          y: 0,
        }}
        transition={{
          duration: 0.6,
        }}
        className="mx-auto flex w-fit items-center gap-2 rounded-full border border-violet-400/15 bg-violet-400/[0.05] px-4 py-2 backdrop-blur-xl"
      >

        <BrainCircuit
          size={14}
          className="text-violet-300"
        />

        <span className="text-[10px] font-semibold tracking-[0.22em] text-violet-200/70">
          AI VS AI · REASONING UNDER PRESSURE
        </span>

      </motion.div>


      {/* ======================================================
          HERO
      ====================================================== */}

      <motion.div
        initial={{
          opacity: 0,
          y: 25,
        }}
        animate={{
          opacity: 1,
          y: 0,
        }}
        transition={{
          duration: 0.8,
          delay: 0.1,
        }}
        className="mx-auto mt-8 max-w-5xl text-center"
      >

        <h1 className="text-5xl font-black leading-[0.95] tracking-[-0.055em] sm:text-7xl lg:text-[92px]">

          Two minds.

          <span className="block bg-gradient-to-r from-emerald-300 via-white to-rose-300 bg-clip-text text-transparent">
            One argument.
          </span>

          <span className="block text-white/90">
            No easy answers.
          </span>

        </h1>


        <p className="mx-auto mt-7 max-w-2xl text-sm leading-7 text-white/40 sm:text-base">

          Submit a controversial proposition and watch
          autonomous AI agents defend opposing positions,
          challenge each other's reasoning, and face an
          impartial final judgement.

        </p>

      </motion.div>


      {/* TOPIC INPUT */}
      <TopicInput
        onStart={onStart}
      />


      {/* ERROR */}
      {error && (
        <motion.div
          initial={{
            opacity: 0,
            y: -5,
          }}
          animate={{
            opacity: 1,
            y: 0,
          }}
          className="mx-auto mt-5 max-w-xl rounded-xl border border-rose-400/15 bg-rose-400/[0.05] px-4 py-3 text-center text-xs text-rose-200/80"
        >
          {error}
        </motion.div>
      )}


      {/* ======================================================
          AGENT PREVIEW
      ====================================================== */}

      <div className="mx-auto mt-16 grid max-w-5xl grid-cols-1 items-center gap-5 md:grid-cols-[1fr_auto_1fr]">

        <AgentCard side="pro" />


        {/* VS */}
        <motion.div
          initial={{
            opacity: 0,
            scale: 0.5,
          }}
          animate={{
            opacity: 1,
            scale: 1,
          }}
          transition={{
            delay: 0.9,
            type: "spring",
          }}
          className="relative mx-auto flex h-20 w-20 items-center justify-center"
        >

          <motion.div
            animate={{
              scale: [1, 1.15, 1],
              opacity: [0.4, 0.8, 0.4],
            }}
            transition={{
              duration: 2.2,
              repeat: Infinity,
            }}
            className="absolute inset-0 rounded-full bg-violet-500/10 blur-xl"
          />


          <div className="relative flex h-16 w-16 items-center justify-center rounded-full border border-white/10 bg-[#09090d] shadow-2xl">

            <span className="text-sm font-black tracking-[0.15em] text-white/50">
              VS
            </span>

          </div>

        </motion.div>


        <AgentCard side="con" />

      </div>


      {/* ======================================================
          PIPELINE
      ====================================================== */}

      <motion.div
        initial={{
          opacity: 0,
        }}
        animate={{
          opacity: 1,
        }}
        transition={{
          delay: 1.1,
        }}
        className="mx-auto mt-14 flex max-w-3xl flex-wrap items-center justify-center gap-3 text-[10px] tracking-[0.18em] text-white/20"
      >

        <span>
          MODERATOR
        </span>

        <span>
          →
        </span>

        <span>
          OPENING
        </span>

        <span>
          →
        </span>

        <span>
          REBUTTAL
        </span>

        <span>
          →
        </span>

        <span className="flex items-center gap-2 text-white/40">

          <Scale size={12} />

          VERDICT

        </span>

      </motion.div>


      {/* ======================================================
          TECH STACK FOOTER
      ====================================================== */}

      <motion.div
        initial={{
          opacity: 0,
          y: 10,
        }}
        animate={{
          opacity: 1,
          y: 0,
        }}
        transition={{
          delay: 1.3,
        }}
        className="mx-auto mt-16 max-w-5xl border-t border-white/[0.05] pt-8"
      >

        <div className="flex flex-col items-center justify-between gap-5 sm:flex-row">

          <div>
            <p className="text-center text-[8px] font-semibold tracking-[0.28em] text-white/15 sm:text-left">
              AI ENGINE
            </p>

            <p className="mt-2 text-center text-[9px] tracking-[0.18em] text-white/30 sm:text-left">
              GOOGLE ADK · OLLAMA · GEMMA 3 4B
            </p>
          </div>


          <div className="hidden h-8 w-px bg-white/[0.05] sm:block" />


          <div>
            <p className="text-center text-[8px] font-semibold tracking-[0.28em] text-white/15 sm:text-right">
              APPLICATION STACK
            </p>

            <p className="mt-2 text-center text-[9px] tracking-[0.18em] text-white/30 sm:text-right">
              FASTAPI · REACT · TAILWIND · FRAMER MOTION
            </p>
          </div>

        </div>


        <p className="mt-8 text-center text-[8px] tracking-[0.25em] text-white/10">
          DEBATEARENA AI · MULTI-AGENT DEBATE SYSTEM
        </p>

      </motion.div>

    </motion.section>
  )
}


// ============================================================
// LOADING SCREEN
// ============================================================

function LoadingScreen() {
  return (
    <motion.section
      initial={{
        opacity: 0,
      }}
      animate={{
        opacity: 1,
      }}
      exit={{
        opacity: 0,
        scale: 1.05,
        filter: "blur(10px)",
      }}
      transition={{
        duration: 0.5,
      }}
      className="relative z-10 flex min-h-[75vh] items-center justify-center px-6"
    >

      <div className="text-center">

        {/* LOADER */}
        <motion.div
          animate={{
            rotate: 360,
          }}
          transition={{
            duration: 1.2,
            repeat: Infinity,
            ease: "linear",
          }}
          className="relative mx-auto flex h-20 w-20 items-center justify-center rounded-full border border-violet-400/20 bg-violet-500/10"
        >

          <motion.div
            animate={{
              scale: [1, 1.5, 1],
              opacity: [0.2, 0, 0.2],
            }}
            transition={{
              duration: 1.8,
              repeat: Infinity,
            }}
            className="absolute inset-0 rounded-full border border-violet-400/20"
          />


          <LoaderCircle
            size={30}
            className="text-violet-300"
          />

        </motion.div>


        <motion.p
          animate={{
            opacity: [0.4, 1, 0.4],
          }}
          transition={{
            duration: 1.8,
            repeat: Infinity,
          }}
          className="mt-8 text-[10px] font-semibold tracking-[0.3em] text-violet-300"
        >
          INITIALIZING ARENA
        </motion.p>


        <h2 className="mt-4 text-3xl font-black tracking-tight">
          Agents are preparing their arguments.
        </h2>


        <p className="mx-auto mt-4 max-w-lg text-sm leading-6 text-white/35">

          Moderator briefing, opposing positions,
          rebuttal analysis and final judging are
          being generated locally.

        </p>


        {/* LOADING LINE */}
        <div className="mx-auto mt-9 h-[2px] w-64 overflow-hidden bg-white/[0.06]">

          <motion.div
            animate={{
              x: [
                "-100%",
                "200%",
              ],
            }}
            transition={{
              duration: 1.4,
              repeat: Infinity,
              ease: "easeInOut",
            }}
            className="h-full w-1/2 bg-gradient-to-r from-transparent via-violet-400 to-transparent"
          />

        </div>


        {/* AGENT STATUS */}
        <div className="mx-auto mt-10 flex max-w-sm justify-center gap-6">

          <Status label="MODERATOR" delay={0} />

          <Status label="PRO" delay={0.3} />

          <Status label="CON" delay={0.6} />

          <Status label="JUDGE" delay={0.9} />

        </div>

      </div>

    </motion.section>
  )
}


// ============================================================
// LOADING STATUS
// ============================================================

function Status({
  label,
  delay,
}) {
  return (
    <div className="text-center">

      <motion.div
        animate={{
          opacity: [
            0.2,
            1,
            0.2,
          ],
        }}
        transition={{
          duration: 1.6,
          repeat: Infinity,
          delay,
        }}
        className="mx-auto h-1.5 w-1.5 rounded-full bg-violet-300"
      />

      <p className="mt-2 text-[7px] tracking-[0.16em] text-white/20">
        {label}
      </p>

    </div>
  )
}


export default App