"""Runs agents through Google ADK: streamed speech, or validated JSON."""

import json
import logging
import re
import uuid
from collections.abc import AsyncIterator
from typing import TypeVar

from google.adk.agents import LlmAgent
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, GenerateContentConfig, Part
from pydantic import BaseModel, ValidationError

from backend.agents.ollama import OllamaLlm, speeds
from backend.config import settings

# ADK warns on every call that a local model reports no token usage.
logging.getLogger("google_adk.google.adk.telemetry._metrics").setLevel(logging.ERROR)

T = TypeVar("T", bound=BaseModel)
REAL_TIME = 10  # tokens per second below which a model barely keeps up with its own voice


class AgentError(RuntimeError):
    """A failure worth showing to the person, with something they can do about it."""

    def __init__(self, message: str, hint: str = "", unreadable: bool = False) -> None:
        super().__init__(message)
        self.hint = hint
        self.unreadable = unreadable  # the model answered, but not in a usable form


def _model(name: str):
    provider, _, rest = name.partition("/")
    if provider.startswith("ollama"):
        return OllamaLlm(model=rest, host=settings.ollama_host, context_tokens=settings.context_tokens)
    if provider == "gemini":
        return rest  # ADK speaks to Gemini by itself
    from google.adk.models.lite_llm import LiteLlm  # any other provider: pip install litellm

    return LiteLlm(model=name)


def _explain(error: Exception, name: str) -> AgentError:
    text = str(error) or type(error).__name__
    low = f"{type(error).__name__} {text}".lower()
    if "not found" in low and "model" in low:
        name = name.split("/", 1)[-1]
        return AgentError(f"The model {name} is not installed.", f"Run: ollama pull {name}")
    if re.search(r"repeat limit|aborted", low):
        return AgentError("The model got stuck repeating itself.", "Try again, or use a larger model.", unreadable=True)
    if any(k in low for k in ("connect", "refused", "unreachable")):
        return AgentError("The language model is not reachable.", "Start Ollama, then try again.")
    if any(k in low for k in ("api key", "api_key", "unauthorized", "authentication", "permission_denied")):
        return AgentError("The model provider rejected the key.", "Check the key in your .env file.")
    if any(k in low for k in ("rate limit", "429", "quota", "resource_exhausted")):
        return AgentError("The model provider is rate limiting requests.", "Wait a minute, then try again.")
    return AgentError("The model stopped with an error.", text[:240])


class AdkRuntime:
    """One fresh session per call, so no agent sees another's private prompt."""

    def __init__(self, model: str = "") -> None:
        self.model = model or settings.model
        self.judge_model = settings.judge_model or self.model

    @property
    def local(self) -> bool:
        """One model on this computer: calls queue up behind each other instead of running side by side."""
        return self.model.startswith("ollama")

    @property
    def slow(self) -> bool:
        return self.local and speeds.get(self.model.split("/", 1)[-1], REAL_TIME) < REAL_TIME

    async def _events(self, name, model, system, prompt, *, temperature, max_tokens, schema=None, stream=False, examples=()):
        shots = [Content(role=role, parts=[Part(text=text)]) for pair in examples for role, text in zip(("user", "model"), pair)]

        def shape(callback_context, llm_request) -> None:
            """Puts worked examples before the task and keeps the system text exactly as written."""
            llm_request.contents[:0] = shots
            llm_request.config.system_instruction = system

        if model.startswith("gemini/"):
            max_tokens = max(max_tokens, 4096)  # its thinking counts towards the limit
        agent = LlmAgent(
            name=re.sub(r"\W", "_", name),
            model=_model(model),
            # A callable, so braces in the text are not read as ADK state variables.
            instruction=lambda _ctx: system,
            generate_content_config=GenerateContentConfig(
                temperature=temperature, max_output_tokens=max_tokens
            ),
            output_schema=schema,
            before_model_callback=shape,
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
                     temperature: float = 0.7, examples=()) -> AsyncIterator[str]:
        streamed = False
        try:
            async for partial, text in self._events(
                name, self.model, system, prompt,
                temperature=temperature, max_tokens=max_tokens, stream=True, examples=examples,
            ):
                if partial:
                    streamed = True
                    yield text
                elif not streamed:  # provider without streaming: one final block
                    yield text
        except AgentError:
            raise
        except Exception as error:
            raise _explain(error, self.model) from error

    async def structured(self, name: str, system: str, prompt: str, schema: type[T], *,
                         max_tokens: int = 900, temperature: float = 0.3, examples=(), speaker: bool = False) -> T:
        """Asks for JSON, validates it, and gives the model one chance to fix mistakes."""
        ask = prompt
        model = self.model if speaker else self.judge_model
        for attempt in range(2):
            raw = ""
            try:
                async for partial, text in self._events(
                    name, model, system, ask,
                    temperature=temperature + 0.3 * attempt, max_tokens=max_tokens, schema=schema, examples=examples,
                ):
                    if not partial:
                        raw += text
                return schema.model_validate(extract_json(raw))
            except (ValueError, ValidationError) as error:
                if attempt:
                    raise AgentError(f"The {name.replace('_', ' ')} gave an unreadable answer twice.",
                                     "Try again, or use a larger model.", unreadable=True) from error
                ask = f"{prompt}\n\nYour last reply was not valid: {str(error)[:300]}\nReply with only the JSON object."
            except Exception as error:
                # Small models sometimes loop inside JSON until Ollama gives up. A second try usually works.
                if not attempt and re.search(r"repeat|aborted", str(error), re.I):
                    continue
                raise _explain(error, model) from error
        raise AssertionError("unreachable")


def extract_json(raw: str) -> dict:
    raw = re.sub(r"^\s*```(?:json)?|```\s*$", "", raw.strip(), flags=re.I)
    start = raw.find("{")
    if start < 0:
        raise ValueError("no JSON object found")
    value, _ = json.JSONDecoder().raw_decode(raw[start:])
    return value
