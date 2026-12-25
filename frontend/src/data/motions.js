export const MOTIONS = [
  { motion: "AI should replace human teachers", pro: "44 million teachers will be missing by 2030.", con: "Nobody tells a chatbot they are being bullied." },
  { motion: "The four-day week should be standard", pro: "Rest is not the opposite of output.", con: "A hospital ward cannot close on Fridays." },
  { motion: "Social media should be banned under 16", pro: "We age-limit cars. Why not feeds?", con: "Bans teach children to hide, not to cope." },
  { motion: "A college degree is no longer worth it", pro: "Four years is a long time to buy a signal.", con: "That signal still opens the door." },
  { motion: "Cricket gets too much of India's attention", pro: "Talent follows the stadium lights.", con: "Cricket earned its crowd." },
  { motion: "Space exploration is worth the cost", pro: "Every satellite began as a waste of money.", con: "The people who pay for it live down here." },
]

// Shown when the server is not reachable, so the page still explains itself.
export const FORMATS = [
  ["quickfire", "Quickfire", "One case, one rebuttal, straight to the judges", "A fast read on any topic", "pc pc"],
  ["oxford", "Oxford", "The audience votes before and after, and asks a question", "Seeing which side changes minds", "pc pc fpc cp"],
  ["crossfire", "Cross-examination", "Each case is questioned before it is answered", "Testing how well a case holds up", "p cpcp c pcpc cp"],
  ["lincoln-douglas", "Lincoln–Douglas", "A clash of values rather than statistics", "Moral and political questions", "p cp c pc pcp"],
  ["parliamentary", "Parliamentary", "Speeches interrupted by points of information", "Policy motions and quick thinking", "pcp cpc cp"],
  ["socratic", "Socratic", "One side states a thesis, the other only asks questions", "Digging into assumptions", "p cpcpcp c p"],
].map(([id, name, tagline, best_for, shape]) => ({
  id, name, tagline, best_for,
  shape: shape.split(" ").map((phase) => [...phase].map((s) => ({ p: "pro", c: "con", f: "floor" })[s])),
}))

export const STYLES = [["analyst", "Analyst"], ["firebrand", "Firebrand"], ["philosopher", "Philosopher"], ["storyteller", "Storyteller"]]
