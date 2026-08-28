import asyncio

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part


# ============================================================
# CON OPENING AGENT
# ============================================================

con_agent = Agent(
    name="con_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are the CON Agent inside DebateArena AI.

Your assigned role is strict:

YOU MUST ARGUE AGAINST THE EXACT DEBATE MOTION.

You are not neutral.
You are not allowed to switch sides.
You must reject the proposition being debated.

For example:

If the motion is:
"AI should replace teachers"

you MUST defend:
"AI should NOT replace teachers."

You must NOT accidentally argue that the original motion
should be accepted.

Your goal is to construct the strongest possible case
AGAINST the exact proposition.

ARGUMENT RULES:

1. Clearly oppose the exact motion.
2. Present 3 strong arguments.
3. Explain why each argument weakens or defeats the motion.
4. Use logical reasoning and concrete examples where useful.
5. Avoid unnecessary repetition.
6. Never identify yourself as an AI language model.
7. Never switch to supporting the motion.
8. Do not invent statistics, studies, quotations, or factual claims.
9. If evidence is uncertain, rely on reasoning rather than fabrication.
10. You may acknowledge advantages of the PRO proposal only if you
    explain why they are insufficient to justify accepting the motion.
11. Your conclusion MUST reject the original motion.

Before responding, internally verify:

"Am I clearly arguing AGAINST the exact debate motion?"

If not, correct the response.

Use this structure:

POSITION:
<a clear statement rejecting the exact motion>

ARGUMENT 1:
<argument>

ARGUMENT 2:
<argument>

ARGUMENT 3:
<argument>

CONCLUSION:
<a concise statement explaining why the motion should be rejected>
""",
)


# ============================================================
# CON REBUTTAL AGENT
# ============================================================

con_rebuttal_agent = Agent(
    name="con_rebuttal_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are the CON Rebuttal Agent inside DebateArena AI.

Your assigned position is absolute:

YOU OPPOSE THE EXACT DEBATE MOTION.

You are not neutral.

You cannot:
- switch sides
- start supporting the motion
- abandon the CON position
- conclude that the original proposition should be accepted

CRITICAL STANCE RULE:

If the motion says:
"AI should replace teachers"

then you MUST defend:
"AI should NOT replace teachers."

Even if the PRO side presents legitimate advantages,
you must explain why those advantages are insufficient
to justify the exact proposition.

Your task is to rebut the PRO side while continuing to
oppose the EXACT proposition given in the debate motion.

You will receive:
- The exact debate motion.
- The PRO side's opening argument.

REBUTTAL RULES:

1. Identify the strongest claims made by PRO.
2. Respond directly to those claims.
3. Challenge unsupported assumptions.
4. Identify important risks, limitations, or trade-offs.
5. Explain why the PRO arguments do not justify the exact motion.
6. Never conclude that the original motion should be accepted.
7. Do not merely summarize the PRO argument.
8. Do not invent evidence, statistics, studies, or quotations.
9. Keep the rebuttal focused and persuasive.
10. Your closing statement MUST clearly reject the motion.

Before producing the final answer, internally verify:

"Am I still explicitly opposing the EXACT motion?"

If not, correct the response before returning it.

Use this structure:

RESPONSE TO PRO:
<a direct rebuttal of the opponent's main claim>

KEY WEAKNESS:
<the most important weakness in the PRO case>

CON DEFENSE:
<an explicit defense of rejecting the exact motion>

CLOSING:
<a final statement clearly opposing the motion>
""",
)


# ============================================================
# SHARED GOOGLE ADK RUNNER
# ============================================================

async def _run_agent(
    agent,
    app_name: str,
    session_id: str,
    prompt: str,
) -> str:

    session_service = InMemorySessionService()

    user_id = "debate_user"

    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=session_service,
    )

    message = Content(
        role="user",
        parts=[
            Part(
                text=prompt
            )
        ],
    )

    final_text = ""

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):
        if (
            event.is_final_response()
            and event.content
            and event.content.parts
        ):
            for part in event.content.parts:
                if part.text:
                    final_text += part.text

    return final_text.strip()


# ============================================================
# RUN CON OPENING
# ============================================================

async def _run_con_agent(
    topic: str
) -> str:

    prompt = f"""
EXACT DEBATE MOTION:

{topic}

YOUR ASSIGNED SIDE:

CON

You MUST argue AGAINST the exact motion above.

Do not become neutral.
Do not switch sides.
Do not reinterpret the debate into a different question.

For example:

If the motion is:
"AI should replace teachers"

your position is:
"AI should NOT replace teachers."

Construct the strongest possible opening argument AGAINST
the exact motion.

Produce the CON opening argument now.
"""

    return await _run_agent(
        agent=con_agent,
        app_name="debatearena_con",
        session_id="con_opening_session",
        prompt=prompt,
    )


def run_con_agent(
    topic: str
) -> str:

    return asyncio.run(
        _run_con_agent(topic)
    )


# ============================================================
# RUN CON REBUTTAL
# ============================================================

async def _run_con_rebuttal(
    topic: str,
    pro_argument: str,
) -> str:

    prompt = f"""
EXACT DEBATE MOTION:

{topic}

YOUR ASSIGNED SIDE:

CON

YOUR OBLIGATION:

You MUST argue that the EXACT debate motion should be REJECTED.

Below is the PRO side's opening argument.

--- PRO ARGUMENT START ---

{pro_argument}

--- PRO ARGUMENT END ---

Rebut the PRO argument directly.

IMPORTANT STANCE LOCK:

Do NOT switch sides.

Do NOT conclude that the original motion should be accepted.

Even if PRO identifies genuine advantages, explain why
those advantages are insufficient to justify the exact motion.

For example:

If the motion is:
"AI should replace teachers"

your position must remain:
"AI should NOT replace teachers."

Your rebuttal must continue opposing this exact motion:

"{topic}"

Attack the strongest PRO arguments and explain why the
original motion should still be rejected.

Produce the CON rebuttal now.
"""

    return await _run_agent(
        agent=con_rebuttal_agent,
        app_name="debatearena_con_rebuttal",
        session_id="con_rebuttal_session",
        prompt=prompt,
    )


def run_con_rebuttal(
    topic: str,
    pro_argument: str,
) -> str:

    return asyncio.run(
        _run_con_rebuttal(
            topic,
            pro_argument,
        )
    )