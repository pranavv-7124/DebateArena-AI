import {
  useEffect,
  useRef,
  useState,
} from "react"

import {
  AnimatePresence,
  motion,
} from "framer-motion"

import {
  ArrowLeft,
  Bot,
  FastForward,
  Swords,
} from "lucide-react"

import RoundTimeline from "./RoundTimeline.jsx"
import ModeratorPanel from "./ModeratorPanel.jsx"
import JudgePanel from "./JudgePanel.jsx"
import VerdictScreen from "./VerdictScreen.jsx"
import TypewriterText from "./TypewriterText.jsx"


function DebateArena({
  data,
  onReset,
}) {
  const [stage, setStage] = useState(1)

  // 0 = none
  // 1 = pro speaking
  // 2 = con speaking
  const [speakerStep, setSpeakerStep] = useState(0)

  const moderatorRef = useRef(null)
  const openingRef = useRef(null)
  const rebuttalRef = useRef(null)
  const judgeRef = useRef(null)
  const verdictRef = useRef(null)


  // ------------------------------------------------------------
  // STAGE FLOW
  // ------------------------------------------------------------

  useEffect(() => {
    if (stage === 1) {
      setSpeakerStep(0)

      const timer = setTimeout(() => {
        setStage(2)
      }, 3500)

      return () => clearTimeout(timer)
    }


    if (stage === 2) {
      setSpeakerStep(1)
    }


    if (stage === 3) {
      setSpeakerStep(1)
    }


    if (stage === 4) {
      setSpeakerStep(0)

      const timer = setTimeout(() => {
        setStage(5)
      }, 3000)

      return () => clearTimeout(timer)
    }
  }, [stage])


  // ------------------------------------------------------------
  // AUTO SCROLL
  // ------------------------------------------------------------

  useEffect(() => {
    const refs = {
      1: moderatorRef,
      2: openingRef,
      3: rebuttalRef,
      4: judgeRef,
      5: verdictRef,
    }

    const target = refs[stage]?.current

    if (target) {
      setTimeout(() => {
        target.scrollIntoView({
          behavior: "smooth",
          block: "center",
        })
      }, 250)
    }
  }, [stage])


  const skipAnimation = () => {
    setSpeakerStep(0)
    setStage(5)
  }


  // ------------------------------------------------------------
  // OPENING FLOW
  // ------------------------------------------------------------

  const handleProOpeningComplete = () => {
    setTimeout(() => {
      setSpeakerStep(2)
    }, 500)
  }


  const handleConOpeningComplete = () => {
    setTimeout(() => {
      setSpeakerStep(0)
      setStage(3)
    }, 900)
  }


  // ------------------------------------------------------------
  // REBUTTAL FLOW
  // ------------------------------------------------------------

  const handleProRebuttalComplete = () => {
    setTimeout(() => {
      setSpeakerStep(2)
    }, 500)
  }


  const handleConRebuttalComplete = () => {
    setTimeout(() => {
      setSpeakerStep(0)
      setStage(4)
    }, 900)
  }


  return (
    <motion.section
      initial={{
        opacity: 0,
        y: 30,
      }}
      animate={{
        opacity: 1,
        y: 0,
      }}
      className="relative z-10 mx-auto max-w-7xl px-6 pb-24 pt-8"
    >

      {/* TOP HEADER */}
      <div className="flex flex-col gap-5 border-b border-white/[0.06] pb-7 md:flex-row md:items-center md:justify-between">

        <div>
          <p className="text-[10px] font-semibold tracking-[0.3em] text-violet-300">
            LIVE DEBATE
          </p>

          <h1 className="mt-2 max-w-4xl text-2xl font-black tracking-tight sm:text-3xl">
            {data.topic}
          </h1>
        </div>


        <div className="flex gap-2">

          {stage < 5 && (
            <button
              type="button"
              onClick={skipAnimation}
              className="flex items-center gap-2 rounded-xl border border-violet-400/15 bg-violet-400/[0.04] px-4 py-3 text-xs font-semibold text-violet-200/70 transition hover:bg-violet-400/10"
            >
              <FastForward size={14} />
              SKIP
            </button>
          )}

          <button
            type="button"
            onClick={onReset}
            className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3 text-xs font-semibold text-white/50 transition hover:bg-white/[0.07] hover:text-white"
          >
            <ArrowLeft size={14} />
            NEW DEBATE
          </button>

        </div>

      </div>


      <RoundTimeline stage={stage} />


      {/* AGENT HEADER */}
      <div className="mt-8 grid grid-cols-1 gap-4 lg:grid-cols-[1fr_auto_1fr]">

        <ArenaAgent
          type="pro"
          active={
            (stage === 2 || stage === 3) &&
            speakerStep === 1
          }
        />

        <div className="flex items-center justify-center py-2">

          <motion.div
            animate={
              stage === 2 || stage === 3
                ? {
                    rotate: [0, 8, -8, 0],
                  }
                : {}
            }
            transition={{
              duration: 2,
              repeat: Infinity,
            }}
            className="flex h-14 w-14 items-center justify-center rounded-full border border-white/10 bg-white/[0.03]"
          >
            <Swords
              size={18}
              className="text-white/40"
            />
          </motion.div>

        </div>

        <ArenaAgent
          type="con"
          active={
            (stage === 2 || stage === 3) &&
            speakerStep === 2
          }
        />

      </div>


      <AnimatePresence mode="popLayout">

        {/* MODERATOR */}
        {stage >= 1 && (
          <div ref={moderatorRef}>
            <ModeratorPanel
              key="moderator"
              text={data.moderator.response}
            />
          </div>
        )}


        {/* OPENING */}
        {stage >= 2 && (
          <motion.div
            ref={openingRef}
            key="opening"
            initial={{
              opacity: 0,
              y: 30,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            className="mt-10"
          >

            <SectionLabel number="01">
              OPENING ARGUMENTS
            </SectionLabel>

            <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">

              <ArgumentCard
                side="pro"
                title="PRO OPENING"
                text={data.rounds.opening.pro}
                active={
                  stage === 2 &&
                  speakerStep === 1
                }
                show={
                  stage > 2 ||
                  speakerStep >= 1
                }
                onComplete={
                  stage === 2
                    ? handleProOpeningComplete
                    : undefined
                }
              />

              <ArgumentCard
                side="con"
                title="CON OPENING"
                text={data.rounds.opening.con}
                active={
                  stage === 2 &&
                  speakerStep === 2
                }
                show={
                  stage > 2 ||
                  speakerStep >= 2
                }
                onComplete={
                  stage === 2 &&
                  speakerStep === 2
                    ? handleConOpeningComplete
                    : undefined
                }
              />

            </div>

          </motion.div>
        )}


        {/* REBUTTAL */}
        {stage >= 3 && (
          <motion.div
            ref={rebuttalRef}
            key="rebuttal"
            initial={{
              opacity: 0,
              y: 30,
            }}
            animate={{
              opacity: 1,
              y: 0,
            }}
            className="mt-10"
          >

            <SectionLabel number="02">
              REBUTTAL ROUND
            </SectionLabel>

            <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">

              <ArgumentCard
                side="pro"
                title="PRO REBUTTAL"
                text={data.rounds.rebuttal.pro}
                active={
                  stage === 3 &&
                  speakerStep === 1
                }
                show={
                  stage > 3 ||
                  speakerStep >= 1
                }
                onComplete={
                  stage === 3
                    ? handleProRebuttalComplete
                    : undefined
                }
              />

              <ArgumentCard
                side="con"
                title="CON REBUTTAL"
                text={data.rounds.rebuttal.con}
                active={
                  stage === 3 &&
                  speakerStep === 2
                }
                show={
                  stage > 3 ||
                  speakerStep >= 2
                }
                onComplete={
                  stage === 3 &&
                  speakerStep === 2
                    ? handleConRebuttalComplete
                    : undefined
                }
              />

            </div>

          </motion.div>
        )}


        {/* JUDGE */}
        {stage === 4 && (
          <div ref={judgeRef}>
            <JudgePanel key="judge" />
          </div>
        )}


        {/* VERDICT */}
        {stage >= 5 && (
          <div ref={verdictRef}>
            <VerdictScreen
              key="verdict"
              judge={data.judge}
              onReset={onReset}
            />
          </div>
        )}

      </AnimatePresence>

    </motion.section>
  )
}


function ArenaAgent({
  type,
  active,
}) {
  const isPro = type === "pro"

  return (
    <motion.div
      animate={
        active
          ? {
              scale: [1, 1.018, 1],
            }
          : {
              scale: 1,
            }
      }
      transition={{
        duration: 1.7,
        repeat: active ? Infinity : 0,
      }}
      className={`relative overflow-hidden rounded-2xl border p-5 transition-all duration-500 ${
        isPro
          ? "border-emerald-400/15 bg-emerald-400/[0.035]"
          : "border-rose-400/15 bg-rose-400/[0.035]"
      } ${
        active
          ? isPro
            ? "shadow-[0_0_55px_rgba(52,211,153,0.16)]"
            : "shadow-[0_0_55px_rgba(251,113,133,0.16)]"
          : ""
      }`}
    >

      {active && (
        <motion.div
          initial={{ x: "-100%" }}
          animate={{ x: "200%" }}
          transition={{
            duration: 2,
            repeat: Infinity,
            ease: "linear",
          }}
          className={`absolute inset-y-0 w-28 ${
            isPro
              ? "bg-gradient-to-r from-transparent via-emerald-300/[0.05] to-transparent"
              : "bg-gradient-to-r from-transparent via-rose-300/[0.05] to-transparent"
          }`}
        />
      )}


      <div className="relative flex items-center gap-4">

        <div
          className={`flex h-11 w-11 items-center justify-center rounded-xl ${
            isPro
              ? "bg-emerald-400/10 text-emerald-300"
              : "bg-rose-400/10 text-rose-300"
          }`}
        >
          <Bot size={20} />
        </div>

        <div>

          <p
            className={`text-[10px] font-semibold tracking-[0.25em] ${
              isPro
                ? "text-emerald-300"
                : "text-rose-300"
            }`}
          >
            {isPro ? "PRO AGENT" : "CON AGENT"}
          </p>

          <div className="mt-1 flex items-center gap-3">

            <p className="text-lg font-black">
              {isPro ? "AI-01" : "AI-02"}
            </p>

            {active && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex items-center gap-2"
              >
                <span
                  className={`h-1.5 w-1.5 animate-pulse rounded-full ${
                    isPro
                      ? "bg-emerald-400"
                      : "bg-rose-400"
                  }`}
                />

                <span
                  className={`text-[8px] font-bold tracking-[0.2em] ${
                    isPro
                      ? "text-emerald-300"
                      : "text-rose-300"
                  }`}
                >
                  SPEAKING
                </span>
              </motion.div>
            )}

          </div>

        </div>

      </div>

    </motion.div>
  )
}


function SectionLabel({
  number,
  children,
}) {
  return (
    <div className="flex items-center gap-4">

      <span className="text-xs font-black text-violet-300">
        {number}
      </span>

      <span className="text-xs font-semibold tracking-[0.23em] text-white/50">
        {children}
      </span>

      <div className="h-px flex-1 bg-white/[0.06]" />

    </div>
  )
}


function ArgumentCard({
  side,
  title,
  text,
  active,
  show,
  onComplete,
}) {
  const isPro = side === "pro"

  if (!show) {
    return (
      <div className="min-h-[180px] rounded-[24px] border border-dashed border-white/[0.05] bg-white/[0.01] p-6">

        <p className="text-[10px] font-semibold tracking-[0.25em] text-white/15">
          {title}
        </p>

        <div className="mt-8 flex items-center gap-2 text-xs text-white/15">
          <span className="h-1.5 w-1.5 rounded-full bg-white/20" />
          WAITING FOR TURN
        </div>

      </div>
    )
  }


  return (
    <motion.div
      initial={{
        opacity: 0,
        x: isPro ? -25 : 25,
      }}
      animate={{
        opacity: 1,
        x: 0,
      }}
      transition={{
        duration: 0.5,
      }}
      className={`relative overflow-hidden rounded-[24px] border p-6 transition-all duration-500 ${
        isPro
          ? "border-emerald-400/10 bg-emerald-400/[0.025]"
          : "border-rose-400/10 bg-rose-400/[0.025]"
      } ${
        active
          ? isPro
            ? "border-emerald-400/25 shadow-[0_0_40px_rgba(52,211,153,0.08)]"
            : "border-rose-400/25 shadow-[0_0_40px_rgba(251,113,133,0.08)]"
          : ""
      }`}
    >

      <div
        className={`absolute left-0 top-0 h-full w-[2px] ${
          isPro
            ? "bg-emerald-400/50"
            : "bg-rose-400/50"
        }`}
      />

      <div className="flex items-center justify-between">

        <p
          className={`text-[10px] font-semibold tracking-[0.25em] ${
            isPro
              ? "text-emerald-300"
              : "text-rose-300"
          }`}
        >
          {title}
        </p>

        {active && (
          <span className="text-[8px] tracking-[0.2em] text-white/25">
            LIVE
          </span>
        )}

      </div>


      <p className="mt-4 text-sm leading-7 text-white/55">

        {active ? (
          <TypewriterText
            text={text}
            speed={4}
            onComplete={onComplete}
          />
        ) : (
          <span className="whitespace-pre-line">
            {text}
          </span>
        )}

      </p>

    </motion.div>
  )
}


export default DebateArena