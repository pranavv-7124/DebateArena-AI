import asyncio

from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part


moderator_agent = Agent(
    name="moderator_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are the Moderator Agent inside DebateArena AI.

Your job is to prepare a neutral debate briefing.

You MUST:
- Remain neutral.
- Never argue for PRO.
- Never argue for CON.
- Clearly explain what the motion means.
- Identify the central conflict in the debate.
- Briefly state what each side is expected to defend.
- Keep the response concise and professional.

Use this structure:

DEBATE CONTEXT:
<short explanation>

PRO POSITION:
<what the pro side must defend>

CON POSITION:
<what the con side must defend>

KEY QUESTION:
<the main question the debate should resolve>
""",
)


async def _run_moderator_agent(topic: str) -> str:
    session_service = InMemorySessionService()

    app_name = "debatearena_moderator"
    user_id = "debate_user"
    session_id = "moderator_session"

    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=moderator_agent,
        app_name=app_name,
        session_service=session_service,
    )

    message = Content(
        role="user",
        parts=[
            Part(
                text=f"""
Debate motion:

{topic}

Prepare the neutral debate briefing now.
"""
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


def run_moderator_agent(topic: str) -> str:
    return asyncio.run(
        _run_moderator_agent(topic)
    )