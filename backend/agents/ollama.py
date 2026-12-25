"""Connects Google ADK straight to Ollama.

ADK usually reaches Ollama through LiteLLM, which ships an unsigned binary that
Windows Smart App Control refuses to load. This needs nothing but httpx.
"""

import json
from collections.abc import AsyncGenerator

import httpx
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai.types import Content, Part


speeds: dict[str, float] = {}  # tokens per second, as last measured for each model


def plain_schema(schema) -> dict:
    """A JSON schema with its references written out in full."""
    root = schema if isinstance(schema, dict) else schema.model_json_schema()
    shared = root.get("$defs", {})

    def walk(node):
        if isinstance(node, list):
            return [walk(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return walk(shared[node["$ref"].rsplit("/", 1)[-1]])
        return {k: walk(v) for k, v in node.items() if k not in ("$defs", "title", "default")}

    return walk(root)


class OllamaLlm(BaseLlm):
    host: str
    context_tokens: int = 8192

    def _body(self, request: LlmRequest, stream: bool) -> dict:
        config = request.config
        messages = []
        if config.system_instruction:
            messages.append({"role": "system", "content": str(config.system_instruction)})
        for content in request.contents:
            text = "".join(p.text or "" for p in content.parts or [])
            messages.append({"role": "assistant" if content.role == "model" else "user", "content": text})
        options = {
            # Without this Ollama falls back to a small window and drops the start of the prompt.
            "num_ctx": self.context_tokens,
            "temperature": config.temperature if config.temperature is not None else 0.7,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
        }
        if config.max_output_tokens:
            options["num_predict"] = config.max_output_tokens
        body = {"model": self.model, "messages": messages, "stream": stream, "options": options, "keep_alive": "30m"}
        if config.response_schema:
            body["format"] = plain_schema(config.response_schema)
        return body

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        def reply(text: str, partial: bool) -> LlmResponse:
            return LlmResponse(content=Content(role="model", parts=[Part(text=text)]), partial=partial)

        body = self._body(llm_request, stream)
        limits = httpx.Timeout(900, connect=5)
        async with httpx.AsyncClient(timeout=limits) as client:
            async with client.stream("POST", f"{self.host}/api/chat", json=body) as response:
                if response.status_code >= 400:
                    detail = (await response.aread()).decode(errors="replace")
                    raise RuntimeError(f"Ollama error {response.status_code}: {detail[:300]}")
                whole = ""
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise RuntimeError(data["error"])
                    piece = data.get("message", {}).get("content", "")
                    whole += piece
                    if data.get("eval_count", 0) >= 12 and data.get("eval_duration"):
                        speeds[self.model] = data["eval_count"] / data["eval_duration"] * 1e9
                    if stream and piece:
                        yield reply(piece, True)
                yield reply(whole, False)
