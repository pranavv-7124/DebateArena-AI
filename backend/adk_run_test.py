import asyncio

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part

from backend.adk_test import root_agent


APP_NAME = "debatearena_test"
USER_ID = "test_user"
SESSION_ID = "test_session"


async def main():
    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    message = Content(
        role="user",
        parts=[
            Part(
                text="Explain in 2 sentences why debates are useful."
            )
        ],
    )

    print("\nSending prompt through Google ADK...\n")

    final_text = ""

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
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

    print("ADK RESPONSE:")
    print("-" * 60)
    print(final_text)
    print("-" * 60)


if __name__ == "__main__":
    asyncio.run(main())