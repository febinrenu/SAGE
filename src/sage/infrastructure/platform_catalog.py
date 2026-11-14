"""Model profiles (from providers.yaml) and committed evaluation runs (from disk)."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from sage.application.read_models import JsonObject
from sage.infrastructure.llm.registry import load_config

_RUN_ID = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


class FilePlatformCatalog:
    def __init__(self, providers_path: Path | None, results_dir: Path) -> None:
        self._providers_path = providers_path
        self._results_dir = results_dir

    def list_models(self) -> Sequence[JsonObject]:
        config = load_config(self._providers_path)
        providers: dict[str, Any] = config["providers"]
        profiles: list[JsonObject] = []
        for name, members in config["profiles"].items():
            chain = []
            for member in members or []:
                spec = providers[member]
                chain.append(
                    {
                        "provider": member,
                        "kind": spec["kind"],
                        "model": spec.get("model", "extractive-fallback"),
                        "capabilities": spec.get("capabilities", {}),
                        "requires_api_key": bool(spec.get("api_key_env")),
                    }
                )
            profiles.append({"profile": name, "providers": chain})
        return profiles

    def list_evaluations(self) -> list[JsonObject]:
        runs: list[JsonObject] = []
        for summary in sorted(self._results_dir.glob("*/summary.json")):
            run_id = summary.parent.name
            if run_id.startswith("_"):
                continue
            runs.append({"run_id": run_id, "summary": _load(summary)})
        return runs

    def get_evaluation(self, run_id: str) -> JsonObject | None:
        if not _RUN_ID.match(run_id) or run_id.startswith("_"):
            return None
        directory = self._results_dir / run_id
        summary = directory / "summary.json"
        if not summary.is_file():
            return None
        result: JsonObject = {"run_id": run_id, "summary": _load(summary)}
        config = directory / "config.json"
        if config.is_file():
            result["config"] = _load(config)
        return result


def _load(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)
