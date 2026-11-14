"""Content-addressed caching of structured model calls, so ingest-time work is reproducible."""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ValidationError

from sage.application.ports import ContentCache, LLMRequest, StructuredGenerator


class CachedStructuredGenerator:
    """Caches by (stage, prompt version, model, request content). A hit makes no model call."""

    def __init__(
        self, inner: StructuredGenerator, cache: ContentCache, prompt_version: str
    ) -> None:
        self._inner = inner
        self._cache = cache
        self._prompt_version = prompt_version
        self.hits = 0
        self.misses = 0

    @property
    def model_id(self) -> str:
        return self._inner.model_id

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        payload = json.dumps(
            {
                "stage": request.stage,
                "prompt_version": self._prompt_version,
                "model": self._inner.model_id,
                "schema": model_cls.__name__,
                "messages": [[m.role, m.content] for m in request.messages],
            },
            sort_keys=True,
        )
        key = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        namespace = f"llm-{request.stage}"
        cached = self._cache.get(namespace, key)
        if cached is not None:
            try:
                result = model_cls.model_validate_json(cached)
            except ValidationError:
                pass  # a stale or corrupt entry is recomputed rather than trusted
            else:
                self.hits += 1
                return result
        self.misses += 1
        fresh = self._inner.generate(request, model_cls)
        self._cache.put(namespace, key, fresh.model_dump_json())
        return fresh
