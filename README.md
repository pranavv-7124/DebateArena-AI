# DebateArena AI

DebateArena AI is a multi-agent AI debate platform where autonomous AI agents argue opposing sides of a topic, rebut each other, and are evaluated by an independent AI judge.

The system uses Google ADK for agent execution, Ollama for local model inference, Gemma 3 4B as the language model, FastAPI for the backend, and React for the interactive frontend.

---

## 🎬 DebateArena in Action

### 🏠 Start a Debate

Enter any motion and let autonomous AI agents take opposing sides.

<p align="center">
  <img src="docs/screenshots/home.png" width="900" alt="DebateArena AI Home Screen">
</p>

### ⚔️ Multi-Agent Debate

PRO and CON agents independently construct arguments and directly rebut each other's claims.

<p align="center">
  <img src="docs/screenshots/debate.png" width="900" alt="DebateArena AI Live Debate">
</p>

### 🏆 AI Judge Verdict

An independent Judge Agent evaluates both sides and selects the winner based on argument quality.

<p align="center">
  <img src="docs/screenshots/verdict.png" width="900" alt="DebateArena AI Verdict">
</p>

### 🧠 Argument Analysis

DebateArena identifies the strongest and weakest arguments along with logical fallacies detected during the debate.

<p align="center">
  <img src="docs/screenshots/conclusion.png" width="900" alt="DebateArena AI Argument Analysis">
</p>

---

---

## Overview

Enter any debate motion such as:

> Should AI replace teachers?

DebateArena AI automatically runs a structured debate between multiple AI agents.

The system includes:

- Moderator Agent
- PRO Agent
- CON Agent
- PRO Rebuttal Agent
- CON Rebuttal Agent
- Judge Agent

Each agent has a specialized role and operates under strict prompting rules.

---

## Debate Pipeline

```text
User Topic
    │
    ▼
Moderator Agent
    │
    ▼
┌───────────────┐
│               │
▼               ▼
PRO Opening   CON Opening
│               │
└───────┬───────┘
        │
        ▼
┌───────────────┐
│               │
▼               ▼
PRO Rebuttal  CON Rebuttal
│               │
└───────┬───────┘
        │
        ▼
     Judge Agent
        │
        ▼
Structured Verdict
        │
        ▼
React Verdict UI