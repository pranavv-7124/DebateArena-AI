import { Check, Circle } from "lucide-react"

function RoundTimeline({ stage }) {
  const steps = [
    { key: 1, label: "MODERATOR" },
    { key: 2, label: "OPENING" },
    { key: 3, label: "REBUTTAL" },
    { key: 4, label: "JUDGE" },
    { key: 5, label: "VERDICT" },
  ]

  return (
    <div className="mx-auto mt-8 flex w-full max-w-5xl items-center justify-between gap-2">
      {steps.map((step, index) => {
        const active = stage === step.key
        const completed = stage > step.key

        return (
          <div
            key={step.key}
            className="flex flex-1 items-center"
          >
            <div className="flex items-center gap-2">
              <div
                className={`flex h-8 w-8 items-center justify-center rounded-full border ${
                  completed
                    ? "border-violet-400 bg-violet-400 text-black"
                    : active
                    ? "border-violet-400 bg-violet-400/10 text-violet-300"
                    : "border-white/10 bg-white/[0.03] text-white/20"
                }`}
              >
                {completed ? (
                  <Check size={14} />
                ) : (
                  <Circle size={10} />
                )}
              </div>

              <span
                className={`hidden text-[9px] font-semibold tracking-[0.18em] sm:block ${
                  active || completed
                    ? "text-white/70"
                    : "text-white/20"
                }`}
              >
                {step.label}
              </span>
            </div>

            {index !== steps.length - 1 && (
              <div
                className={`mx-2 h-px flex-1 ${
                  stage > step.key
                    ? "bg-violet-400/60"
                    : "bg-white/[0.06]"
                }`}
              />
            )}
          </div>
        )
      })}
    </div>
  )
}

export default RoundTimeline