"""Runs agents through Google ADK: streamed speech, or validated JSON."""

import json
import re
import uuid
from collections.abc import AsyncIterator
from typing import TypeVar

from google.adk.agents import LlmAgent
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, GenerateContentConfig, Part
from pydantic import BaseModel, ValidationError

from backend.config import settings

T = TypeVar("T", bound=BaseModel)


class AgentError(RuntimeError):
    """A failure worth showing to the person, with something they can do about it."""

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.hint = hint


def _model(name: str) -> LiteLlm:
    if name.startswith("ollama"):
        # Without num_ctx Ollama falls back to a small window and drops the
        # start of the prompt, so judges would score speeches they never read.
        return LiteLlm(model=name, api_base=settings.ollama_host, num_ctx=settings.context_tokens)
    return LiteLlm(model=name)


def _explain(error: Exception) -> AgentError:
    text = str(error)
    low = text.lower()
    if "not found" in low and "model" in low:
        name = settings.model.split("/", 1)[-1]
        return AgentError(f"The model {name} is not installed.", f"Run: ollama pull {name}")
    if any(k in low for k in ("connect", "refused", "unreachable")):
        return AgentError("The language model is not reachable.", "Start Ollama, then try again.")
    if any(k in low for k in ("api key", "api_key", "unauthorized", "authentication")):
        return AgentError("The model provider rejected the key.", "Check the key in your .env file.")
    if "rate limit" in low or "429" in low:
        return AgentError("The model provider is rate limiting requests.", "Wait a minute, then try again.")
    return AgentError("The model stopped with an error.", text[:240])


class AdkRuntime:
    """One fresh session per call, so no agent sees another's private prompt."""

    async def _events(self, name, model, system, prompt, *, temperature, max_tokens, schema=None, stream=False):
        agent = LlmAgent(
            name=re.sub(r"\W", "_", name),
            model=_model(model),
            # A callable, so braces in the text are not read as ADK state variables.
            instruction=lambda _ctx: system,
            generate_content_config=GenerateContentConfig(
                temperature=temperature, max_output_tokens=max_tokens
            ),
            output_schema=schema,
        )
        sessions = InMemorySessionService()
        session = await sessions.create_session(
            app_name="debatearena", user_id="arena", session_id=uuid.uuid4().hex
        )
        runner = Runner(agent=agent, app_name="debatearena", session_service=sessions)
        config = RunConfig(streaming_mode=StreamingMode.SSE if stream else StreamingMode.NONE)
        async for event in runner.run_async(
            user_id="arena",
            session_id=session.id,
            new_message=Content(role="user", parts=[Part(text=prompt)]),
            run_config=config,
        ):
            if getattr(event, "error_message", None):
                raise RuntimeError(event.error_message)
            if event.content and event.content.parts:
                text = "".join(p.text for p in event.content.parts if p.text and not p.thought)
                if text:
                    yield bool(event.partial), text

    async def stream(self, name: str, system: str, prompt: str, *, max_tokens: int = 700,
                     temperature: float = 0.7) -> AsyncIterator[str]:
        streamed = False
        try:
            async for partial, text in self._events(
                name, settings.model, system, prompt,
                temperature=temperature, max_tokens=max_tokens, stream=True,
            ):
                if partial:
                    streamed = True
                    yield text
                elif not streamed:  # provider without streaming: one final block
                    yield text
        except AgentError:
            raise
        except Exception as error:
            raise _explain(error) from error

    async def structured(self, name: str, system: str, prompt: str, schema: type[T], *,
                         max_tokens: int = 900, temperature: float = 0.1) -> T:
        """Asks for JSON, validates it, and gives the model one chance to fix mistakes."""
        ask = prompt
        for attempt in range(2):
            raw = ""
            try:
                async for partial, text in self._events(
                    name, settings.judge_model, system, ask,
                    temperature=temperature, max_tokens=max_tokens, schema=schema,
                ):
                    if not partial:
                        raw += text
                return schema.model_validate(extract_json(raw))
            except (ValueError, ValidationError) as error:
                if attempt:
                    raise AgentError(f"The {name.replace('_', ' ')} gave an unreadable answer twice.",
                                     "Try again, or use a larger model.") from error
                ask = f"{prompt}\n\nYour last reply was not valid: {str(error)[:300]}\nReply with only the JSON object."
            except Exception as error:
                raise _explain(error) from error
        raise AssertionError("unreachable")


def extract_json(raw: str) -> dict:
    raw = re.sub(r"^\s*```(?:json)?|```\s*$", "", raw.strip(), flags=re.I)
    start = raw.find("{")
    if start < 0:
        raise ValueError("no JSON object found")
    value, _ = json.JSONDecoder().raw_decode(raw[start:])
    return value
