"""The one LLM interface: generate(prompt, images, json_schema) -> LLMResult.

GeminiClient is the only implementation that talks to a network. Every response is cached on
disk under a key of (model, prompt, image hashes, schema), so re-running an evaluation costs
nothing. Prices are not hard-coded: set them from the AI Studio pricing page in `.env`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0  # includes thinking tokens, which are billed as output
    cost_usd: float = 0.0


@dataclass(frozen=True)
class LLMResult:
    text: str
    usage: Usage
    model: str
    cached: bool = False


class LLMClient(Protocol):
    model: str

    def generate(
        self,
        prompt: str,
        images: Sequence[bytes] = (),
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult: ...


def cache_key(model: str, prompt: str, images: Sequence[bytes], schema: dict | None) -> str:
    h = hashlib.sha256()
    for part in (model, prompt, json.dumps(schema, sort_keys=True) if schema else ""):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    for img in images:
        h.update(hashlib.sha256(img).digest())
    return h.hexdigest()


class DiskCache:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _path(self, key: str) -> Path:
        return self.directory / key[:2] / f"{key}.json"

    def get(self, key: str) -> LLMResult | None:
        path = self._path(key)
        if not path.is_file():
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
        return LLMResult(raw["text"], Usage(**raw["usage"]), raw["model"], cached=True)

    def put(self, key: str, result: LLMResult) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"text": result.text, "usage": asdict(result.usage), "model": result.model}
        path.write_text(json.dumps(payload), encoding="utf-8")


class GeminiClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        cache_dir: Path | None = None,
        price_input_per_m: float = 0.0,
        price_output_per_m: float = 0.0,
        temperature: float = 0.0,
    ) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.cache = DiskCache(cache_dir) if cache_dir else None
        self.price_in = price_input_per_m
        self.price_out = price_output_per_m
        self.temperature = temperature

    def generate(
        self,
        prompt: str,
        images: Sequence[bytes] = (),
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        from google.genai import types

        key = cache_key(self.model, prompt, images, json_schema)
        if self.cache and (hit := self.cache.get(key)):
            return hit
        parts: list[Any] = [
            types.Part.from_bytes(data=img, mime_type="image/png") for img in images
        ]
        parts.append(prompt)
        config = types.GenerateContentConfig(
            temperature=self.temperature,
            response_mime_type="application/json" if json_schema else None,
            response_json_schema=json_schema,
        )
        resp = self._client.models.generate_content(model=self.model, contents=parts, config=config)
        meta = resp.usage_metadata
        n_in = (meta.prompt_token_count or 0) if meta else 0
        n_out = (
            ((meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0)) if meta else 0
        )
        usage = Usage(n_in, n_out, (n_in * self.price_in + n_out * self.price_out) / 1e6)
        result = LLMResult(resp.text or "", usage, self.model)
        if self.cache:
            self.cache.put(key, result)
        return result
