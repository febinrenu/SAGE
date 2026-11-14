"""Smoke-test a provider profile: ``python -m sage.infrastructure.llm.ping --profile X``."""

from __future__ import annotations

import argparse
import sys

from pydantic import BaseModel

from .base import LLMRequest, Message, ProviderError
from .extractive import EXTRACTIVE_MODEL
from .registry import ConfigError, build_profile, selected_profile
from .schemas import generate_structured


class Pong(BaseModel):
    reply: str


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default=None)
    args = parser.parse_args(argv)
    try:
        provider = build_profile(args.profile or selected_profile())
        request = LLMRequest(
            messages=(Message("user", 'Return JSON {"reply": "pong"}.'),), stage="ping"
        )
        if provider.model == EXTRACTIVE_MODEL:
            response = provider.generate(request)
            print(f"OK provider={response.provider} model={response.model} (no LLM)")
            return 0
        pong, response = generate_structured(provider, request, Pong, repair=False)
    except (ConfigError, ProviderError, ValueError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(
        f"OK provider={response.provider} model={response.model} "
        f"latency_ms={response.latency_ms} reply={pong.reply!r}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
