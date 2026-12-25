"""OpenRouter (OpenAI-compatible; models ending in ':free' cost nothing,
and 'openrouter/free' routes to an available free model)."""
from .openai_compat import OpenAICompatProvider


class OpenRouterProvider(OpenAICompatProvider):
    name = "openrouter"
    base_url = "https://openrouter.ai/api/v1"

    def extra_headers(self) -> dict:
        return {"X-Title": "ASKAI 8086 Assistant"}

    def extra_body(self) -> dict:
        # openrouter/free often lands on "thinking" models: keep their reasoning
        # short (fast answers, and no reply that is all thinking and no code)
        # and leave it out of the response.
        # Prefer the fastest providers too: a student waits for every answer.
        return {"reasoning": {"effort": "low", "exclude": True},
                "provider": {"sort": "throughput"}}

    def list_models(self) -> list[str]:
        return [m for m in super().list_models() if m.endswith(":free") or m == "openrouter/free"]
