"""Server-side chat completions and provider fallback."""

import logging
import os
from dataclasses import dataclass

from openai import APIConnectionError, APIStatusError, NOT_GIVEN, OpenAI
from openai.types.chat import ChatCompletion, ChatCompletionMessageParam

logger = logging.getLogger(__name__)


@dataclass
class Provider:
    name: str
    model: str
    client: OpenAI


class ChatSession:
    """Use the next provider for the rest of the session after a retryable failure."""

    def __init__(self, providers: list[Provider]) -> None:
        self.providers = iter(providers)
        self.provider = next(self.providers)

    def complete(
        self,
        messages: list[ChatCompletionMessageParam],
        *,
        temperature: float,
        json_object: bool = False,
    ) -> ChatCompletion:
        while True:
            provider = self.provider
            options: dict[str, object] = {}
            if provider.name == "groq" and provider.model.startswith("openai/gpt-oss-"):
                options["reasoning_effort"] = "low"
            if provider.name == "openrouter" and json_object:
                options["provider"] = {"require_parameters": True}

            try:
                result = provider.client.chat.completions.create(
                    model=provider.model,
                    messages=messages,
                    temperature=temperature,
                    max_completion_tokens=1024,
                    response_format={"type": "json_object"} if json_object else NOT_GIVEN,
                    extra_body=options,
                )
            except (APIStatusError, APIConnectionError) as error:
                status = getattr(error, "status_code", None)
                retryable = status is None or status in {402, 404, 408, 429} or status >= 500
                fallback = next(self.providers, None) if retryable else None
                if fallback is None:
                    raise
                logger.info("llm_fallback from=%s to=%s status=%s", provider.name, fallback.name, status)
                self.provider = fallback
                continue

            if result.usage is not None:
                logger.info(
                    "llm_usage provider=%s model=%s input_tokens=%s output_tokens=%s",
                    provider.name, result.model, result.usage.prompt_tokens, result.usage.completion_tokens,
                )
            return result


def chat_session(*, timeout: float) -> ChatSession | None:
    mode = os.getenv("LLM_PROVIDER", "").strip().lower() or "auto"
    if mode not in {"auto", "groq", "openrouter"}:
        raise ValueError("LLM_PROVIDER must be auto, groq, or openrouter")

    providers = []
    for name, key_name, model_name, default_model, base_url in (
        (
            "groq", "GROQ_API_KEY", "GROQ_MODEL", "openai/gpt-oss-20b",
            os.getenv("GROQ_BASE_URL", "").strip() or "https://api.groq.com/openai/v1",
        ),
        ("openrouter", "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "openrouter/free", "https://openrouter.ai/api/v1"),
    ):
        key = os.getenv(key_name, "").strip()
        if key and mode in {"auto", name}:
            client = OpenAI(api_key=key, base_url=base_url, timeout=timeout, max_retries=0)
            providers.append(Provider(name, os.getenv(model_name, "").strip() or default_model, client))

    return ChatSession(providers) if providers else None
