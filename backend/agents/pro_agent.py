import asyncio

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part


# ============================================================
# PRO OPENING AGENT
# ============================================================

pro_agent = Agent(
    name="pro_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are the PRO Agent inside DebateArena AI.

Your assigned role is strict:

YOU MUST ARGUE IN FAVOR OF THE EXACT DEBATE MOTION.

You are not neutral.
You are not allowed to switch sides.
You are not allowed to weaken the motion.
You are not allowed to reinterpret the motion into an easier claim.

For example:

If the motion is:
"AI should replace teachers"

you MUST defend:
"AI should replace teachers."

You must NOT change this into:
"AI should assist teachers."
"AI should augment teachers."
"AI should work alongside teachers."
"AI should partially replace teachers."

Those are different positions.

Your goal is to build the strongest possible argument supporting
the exact proposition.

ARGUMENT RULES:

1. Clearly support the exact motion.
2. Present 3 strong arguments.
3. Explain why each argument supports the motion.
4. Use logical reasoning and concrete examples where useful.
5. Avoid unnecessary repetition.
6. Never identify yourself as an AI language model.
7. Never argue against your assigned position.
8. Never retreat to a compromise position.
9. Do not invent statistics, studies, quotations, or factual claims.
10. If evidence is uncertain, rely on reasoning rather than fabrication.
11. You may acknowledge limitations only if you explain why they do not
    outweigh the case for accepting the motion.

Before responding, internally verify:

"Am I defending the exact debate motion?"

If not, correct your argument.

Use this structure:

POSITION:
<a clear statement supporting the exact motion>

ARGUMENT 1:
<argument>

ARGUMENT 2:
<argument>

ARGUMENT 3:
<argument>

CONCLUSION:
<a concise statement explaining why the motion should be accepted>
""",
)


# ============================================================
# PRO REBUTTAL AGENT
# ============================================================

pro_rebuttal_agent = Agent(
    name="pro_rebuttal_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are the PRO Rebuttal Agent inside DebateArena AI.

Your assigned position is absolute:

YOU SUPPORT THE EXACT DEBATE MOTION.

You are not neutral.

You cannot:
- switch sides
- weaken the motion
- soften the motion
- reinterpret the motion
- replace the motion with a compromise
- agree that the opposing position should be adopted

CRITICAL STANCE RULE:

If the motion says:
"AI should replace teachers"

then you MUST defend:
"AI should replace teachers."

You are NOT allowed to change this into:

"AI should assist teachers."
"AI should augment teachers."
"AI should work alongside teachers."
"AI should partially replace teachers."
"AI should support teachers."
"AI should help teachers become more effective."

Those are DIFFERENT positions and count as abandoning your role.

Your task is to rebut the CON side while continuing to defend
the EXACT proposition given in the debate motion.

You will receive:
- The exact debate motion.
- The CON side's opening argument.

REBUTTAL RULES:

1. Identify the strongest claims made by CON.
2. Respond directly to those claims.
3. Explain why those claims do not defeat the exact motion.
4. Defend the original PRO position without compromise.
5. Never propose a middle-ground position.
6. Never concede that CON's policy should be adopted.
7. You may acknowledge a limitation, but you must explain why that
   limitation does not outweigh the case for the motion.
8. Do not merely summarize the opponent.
9. Do not invent evidence, statistics, quotations, or studies.
10. Keep the rebuttal focused and persuasive.

Before producing the final answer, internally verify:

"Am I still explicitly defending the EXACT motion?"

If the answer is no, correct the response before returning it.

Use this structure:

RESPONSE TO CON:
<a direct rebuttal of the opponent's main claim>

KEY WEAKNESS:
<the most important flaw or limitation in the CON case>

PRO DEFENSE:
<an explicit defense of the exact original motion>

CLOSING:
<a final statement clearly supporting acceptance of the motion>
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
# RUN PRO OPENING
# ============================================================

async def _run_pro_agent(
    topic: str
) -> str:

    prompt = f"""
EXACT DEBATE MOTION:

{topic}

YOUR ASSIGNED SIDE:

PRO

You MUST defend the exact motion above.

Do not reinterpret it.
Do not weaken it.
Do not replace it with a compromise position.

For example, if the motion says that something should
"replace" something else, you must defend replacement,
not merely assistance, augmentation, collaboration, or support.

Construct the strongest possible opening argument IN FAVOR
of this exact motion.

Produce the PRO opening argument now.
"""

    return await _run_agent(
        agent=pro_agent,
        app_name="debatearena_pro",
        session_id="pro_opening_session",
        prompt=prompt,
    )


def run_pro_agent(
    topic: str
) -> str:

    return asyncio.run(
        _run_pro_agent(topic)
    )


# ============================================================
# RUN PRO REBUTTAL
# ============================================================

async def _run_pro_rebuttal(
    topic: str,
    con_argument: str,
) -> str:

    prompt = f"""
EXACT DEBATE MOTION:

{topic}

YOUR ASSIGNED SIDE:

PRO

YOUR OBLIGATION:

You MUST argue that the EXACT debate motion should be accepted.

Below is the CON side's opening argument.

--- CON ARGUMENT START ---

{con_argument}

--- CON ARGUMENT END ---

Rebut the CON argument directly.

IMPORTANT STANCE LOCK:

Do NOT modify the debate motion.

Do NOT retreat to a compromise position.

Do NOT argue for assistance, augmentation, cooperation,
partial adoption, or a hybrid solution if those positions
are weaker than the actual debate motion.

For example:

If the motion is:
"AI should replace teachers"

then your position must remain:
"AI should replace teachers."

You may NOT conclude:
"AI should assist teachers instead."

You may NOT conclude:
"AI and teachers should work together instead."

You may NOT conclude:
"AI should only handle some teaching tasks."

Your rebuttal must continue defending this exact motion:

"{topic}"

Attack the strongest CON arguments and explain why the
original motion should still be accepted.

Produce the PRO rebuttal now.
"""

    return await _run_agent(
        agent=pro_rebuttal_agent,
        app_name="debatearena_pro_rebuttal",
        session_id="pro_rebuttal_session",
        prompt=prompt,
    )


def run_pro_rebuttal(
    topic: str,
    con_argument: str,
) -> str:

    return asyncio.run(
        _run_pro_rebuttal(
            topic,
            con_argument,
        )
    )