from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm


root_agent = Agent(
    name="debate_test_agent",

    model=LiteLlm(
        model="ollama/gemma3:4b"
    ),

    instruction="""
You are a test agent for DebateArena AI.

Your job is only to confirm that Google ADK can successfully
communicate with the local Ollama Gemma model.

When the user sends a message:
1. Answer clearly.
2. Keep the response under 4 sentences.
3. Mention that you are running through the DebateArena ADK test.
""",
)