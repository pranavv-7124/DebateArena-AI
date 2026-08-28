import { useEffect, useMemo, useState } from "react"
import { motion } from "framer-motion"
import {
  AlertTriangle,
  Brain,
  Crown,
  RefreshCcw,
  Sparkles,
} from "lucide-react"


function VerdictScreen({
  judge,
  onReset,
}) {
  const [proDisplay, setProDisplay] = useState(0)
  const [conDisplay, setConDisplay] = useState(0)


  // ============================================================
  // SAFE SCORE NORMALIZATION
  // ============================================================

  const proScore = Number(judge?.pro_score ?? 0)
  const conScore = Number(judge?.con_score ?? 0)


  // ============================================================
  // WINNER CALCULATION
  //
  // Scores are the primary source of truth.
  //
  // Example:
  // PRO = 8.5
  // CON = 8.0
  // => PRO ALWAYS WINS
  //
  // Exact score tie:
  // 1. Respect backend PRO/CON winner if supplied.
  // 2. Never display TIE.
  // ============================================================

  const finalWinner = useMemo(() => {
    if (proScore > conScore) {
      return "PRO"
    }

    if (conScore > proScore) {
      return "CON"
    }

    const backendWinner = String(
      judge?.winner ?? ""
    )
      .trim()
      .toUpperCase()

    if (backendWinner === "PRO") {
      return "PRO"
    }

    if (backendWinner === "CON") {
      return "CON"
    }

    // Absolute fallback:
    // DebateArena always produces a winner.
    return "PRO"
  }, [
    proScore,
    conScore,
    judge?.winner,
  ])


  const winnerIsPro =
    finalWinner === "PRO"


  // ============================================================
  // SCORE ANIMATION
  // ============================================================

  useEffect(() => {
    animateScore(
      proScore,
      setProDisplay
    )

    animateScore(
      conScore,
      setConDisplay
    )
  }, [
    proScore,
    conScore,
  ])


  // ============================================================
  // RENDER
  // ============================================================

  return (
    <motion.div
      initial={{
        opacity: 0,
        y: 40,
      }}
      animate={{
        opacity: 1,
        y: 0,
      }}
      className="mt-10"
    >
      <div className="relative overflow-hidden rounded-[32px] border border-white/[0.08] bg-white/[0.025] p-6 sm:p-8">

        {/* ====================================================
            WINNER GLOW
        ==================================================== */}

        <motion.div
          initial={{
            opacity: 0,
          }}
          animate={{
            opacity: 1,
          }}
          transition={{
            duration: 1,
          }}
          className={`
            pointer-events-none
            absolute
            left-1/2
            top-0
            h-[350px]
            w-[650px]
            -translate-x-1/2
            -translate-y-1/2
            rounded-full
            blur-[140px]
            ${
              winnerIsPro
                ? "bg-emerald-500/10"
                : "bg-rose-500/10"
            }
          `}
        />


        {/* ====================================================
            FINAL VERDICT
        ==================================================== */}

        <div className="relative text-center">

          <motion.div
            initial={{
              scale: 0.2,
              opacity: 0,
              rotate: -20,
            }}
            animate={{
              scale: 1,
              opacity: 1,
              rotate: 0,
            }}
            transition={{
              type: "spring",
              stiffness: 180,
              damping: 12,
            }}
            className={`
              mx-auto
              flex
              h-24
              w-24
              items-center
              justify-center
              rounded-full
              border
              ${
                winnerIsPro
                  ? "border-emerald-400/30 bg-emerald-400/10"
                  : "border-rose-400/30 bg-rose-400/10"
              }
            `}
          >
            <Crown
              size={38}
              className={
                winnerIsPro
                  ? "text-emerald-300"
                  : "text-rose-300"
              }
            />
          </motion.div>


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
              delay: 0.3,
            }}
          >

            <p className="mt-6 text-[10px] tracking-[0.35em] text-white/30">
              FINAL VERDICT
            </p>


            <div className="mt-3 flex items-center justify-center gap-3">

              <Sparkles
                size={18}
                className={
                  winnerIsPro
                    ? "text-emerald-300"
                    : "text-rose-300"
                }
              />


              <h2
                className={`
                  text-5xl
                  font-black
                  tracking-tight
                  sm:text-7xl
                  ${
                    winnerIsPro
                      ? "text-emerald-200"
                      : "text-rose-200"
                  }
                `}
              >
                {finalWinner} WINS
              </h2>


              <Sparkles
                size={18}
                className={
                  winnerIsPro
                    ? "text-emerald-300"
                    : "text-rose-300"
                }
              />

            </div>


            <p className="mx-auto mt-6 max-w-3xl text-sm leading-7 text-white/45">
              {judge?.reason ||
                "The judge completed the debate evaluation."}
            </p>

          </motion.div>

        </div>


        {/* ====================================================
            SCORES
        ==================================================== */}

        <div className="relative mt-10 grid grid-cols-1 gap-4 md:grid-cols-2">

          <ScoreBox
            label="PRO"
            score={proDisplay}
            actualScore={proScore}
            type="pro"
            winner={finalWinner === "PRO"}
          />


          <ScoreBox
            label="CON"
            score={conDisplay}
            actualScore={conScore}
            type="con"
            winner={finalWinner === "CON"}
          />

        </div>


        {/* ====================================================
            ANALYSIS
        ==================================================== */}

        <div className="relative mt-8 grid grid-cols-1 gap-4 lg:grid-cols-2">

          <InsightCard
            icon={
              <Brain size={17} />
            }
            title="STRONGEST PRO ARGUMENT"
            text={
              judge?.strongest_pro_argument
            }
          />


          <InsightCard
            icon={
              <Brain size={17} />
            }
            title="STRONGEST CON ARGUMENT"
            text={
              judge?.strongest_con_argument
            }
          />


          <InsightCard
            icon={
              <AlertTriangle size={17} />
            }
            title="WEAKEST PRO ARGUMENT"
            text={
              judge?.weakest_pro_argument
            }
          />


          <InsightCard
            icon={
              <AlertTriangle size={17} />
            }
            title="WEAKEST CON ARGUMENT"
            text={
              judge?.weakest_con_argument
            }
          />

        </div>


        {/* ====================================================
            LOGICAL FALLACIES
        ==================================================== */}

        {judge?.logical_fallacies?.length > 0 && (

          <div className="relative mt-4 rounded-2xl border border-amber-400/10 bg-amber-400/[0.03] p-5">

            <div className="flex items-center gap-2 text-amber-300">

              <AlertTriangle
                size={16}
              />

              <span className="text-[10px] font-semibold tracking-[0.22em]">
                LOGICAL FALLACIES
              </span>

            </div>


            <div className="mt-4 flex flex-wrap gap-2">

              {judge.logical_fallacies.map(
                (
                  fallacy,
                  index
                ) => (

                  <motion.span
                    key={`${fallacy}-${index}`}
                    initial={{
                      opacity: 0,
                      scale: 0.8,
                    }}
                    animate={{
                      opacity: 1,
                      scale: 1,
                    }}
                    transition={{
                      delay:
                        0.5 +
                        index *
                          0.12,
                    }}
                    className="
                      rounded-full
                      border
                      border-amber-400/15
                      bg-amber-400/[0.05]
                      px-3
                      py-2
                      text-xs
                      text-amber-100/70
                    "
                  >
                    {fallacy}
                  </motion.span>

                )
              )}

            </div>

          </div>

        )}


        {/* ====================================================
            NEW DEBATE BUTTON
        ==================================================== */}

        <button
          type="button"
          onClick={onReset}
          className="
            relative
            mx-auto
            mt-9
            flex
            items-center
            gap-2
            rounded-xl
            bg-white
            px-6
            py-3
            text-sm
            font-bold
            text-black
            transition
            duration-300
            hover:scale-[1.03]
            hover:bg-violet-100
          "
        >
          <RefreshCcw
            size={16}
          />

          NEW DEBATE
        </button>

      </div>
    </motion.div>
  )
}


// ============================================================
// SCORE ANIMATION
// ============================================================

function animateScore(
  target,
  setter
) {
  const numericTarget =
    Number(target) || 0

  const duration = 1200

  const startTime =
    performance.now()


  const update = (
    time
  ) => {

    const progress =
      Math.min(
        (
          time -
          startTime
        ) /
          duration,
        1
      )


    const value =
      numericTarget *
      (
        1 -
        Math.pow(
          1 - progress,
          3
        )
      )


    setter(
      Number(
        value.toFixed(1)
      )
    )


    if (
      progress < 1
    ) {
      requestAnimationFrame(
        update
      )
    }
  }


  requestAnimationFrame(
    update
  )
}


// ============================================================
// SCORE BOX
// ============================================================

function ScoreBox({
  label,
  score,
  actualScore,
  type,
  winner,
}) {

  const isPro =
    type === "pro"


  const numericScore =
    Number(
      actualScore
    ) || 0


  const width =
    Math.min(
      100,
      Math.max(
        0,
        numericScore *
          10
      )
    )


  return (

    <motion.div
      animate={
        winner
          ? {
              scale: [
                1,
                1.02,
                1,
              ],
            }
          : {}
      }
      transition={{
        duration: 1.5,
        repeat:
          winner
            ? 1
            : 0,
      }}
      className={`
        rounded-2xl
        border
        bg-black/20
        p-5
        ${
          winner
            ? isPro
              ? "border-emerald-400/25"
              : "border-rose-400/25"
            : "border-white/[0.07]"
        }
      `}
    >

      <div className="flex items-end justify-between">

        <span
          className={`
            text-xs
            font-semibold
            tracking-[0.2em]
            ${
              isPro
                ? "text-emerald-300"
                : "text-rose-300"
            }
          `}
        >
          {label}
        </span>


        <span className="text-4xl font-black">
          {Number(
            score
          ).toFixed(1)}
        </span>

      </div>


      <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/[0.06]">

        <motion.div
          initial={{
            width: 0,
          }}
          animate={{
            width: `${width}%`,
          }}
          transition={{
            duration: 1.2,
            delay: 0.2,
          }}
          className={`
            h-full
            rounded-full
            ${
              isPro
                ? "bg-emerald-400"
                : "bg-rose-400"
            }
          `}
        />

      </div>

    </motion.div>

  )
}


// ============================================================
// INSIGHT CARD
// ============================================================

function InsightCard({
  icon,
  title,
  text,
}) {

  return (

    <div className="rounded-2xl border border-white/[0.07] bg-black/20 p-5">

      <div className="flex items-center gap-2 text-violet-300">

        {icon}

        <span className="text-[10px] font-semibold tracking-[0.2em]">
          {title}
        </span>

      </div>


      <p className="mt-4 text-sm leading-6 text-white/45">
        {text ||
          "No analysis returned."}
      </p>

    </div>

  )
}


export default VerdictScreen