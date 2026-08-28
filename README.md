# DebateArena AI

DebateArena AI is a multi-agent AI debate platform where autonomous AI agents argue opposing sides of a topic, rebut each other, and are evaluated by an independent AI judge.

The system uses Google ADK for agent execution, Ollama for local model inference, Gemma 3 4B as the language model, FastAPI for the backend, and React for the interactive frontend.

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