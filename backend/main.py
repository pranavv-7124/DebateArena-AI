from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.orchestration.debate_coordinator import run_debate_async


# ============================================================
# FASTAPI APP
# ============================================================

app = FastAPI(
    title="DebateArena AI API",
    description="Multi-agent AI debate system powered by Google ADK and Ollama.",
    version="1.0.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# REQUEST MODEL
# ============================================================

class DebateRequest(BaseModel):
    topic: str


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/")
async def root():
    return {
        "status": "online",
        "service": "DebateArena AI",
        "engine": "Google ADK + Ollama + Gemma 3 4B",
    }


# ============================================================
# DEBATE ENDPOINT
# ============================================================

@app.post("/debate")
async def debate(request: DebateRequest):

    topic = request.topic.strip()

    if not topic:
        raise HTTPException(
            status_code=400,
            detail="Debate topic cannot be empty.",
        )

    try:
        result = await run_debate_async(
            topic
        )

        return result

    except Exception as error:
        print(
            "\nDEBATE ERROR:",
            repr(error),
        )

        raise HTTPException(
            status_code=500,
            detail=f"Debate generation failed: {str(error)}",
        )