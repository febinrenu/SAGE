"""Model profiles (from providers.yaml) and committed evaluation runs (from disk)."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from sage.application.read_models import JsonObject
from sage.infrastructure.llm.registry import load_config, selected_profile

_RUN_ID = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
MAX_PAGE_SIZE = 200
OPTIONAL_ANALYSES = {"calibration": "calibration.json", "retrieval": "retrieval_summary.json"}
_GUARDED_EXPECTATIONS = ("forbidden_facts", "forbidden_patterns")


class FilePlatformCatalog:
    def __init__(
        self, providers_path: Path | None, results_dir: Path, overrides_path: Path | None = None
    ) -> None:
        self._providers_path = providers_path
        self._results_dir = results_dir
        self._overrides_path = overrides_path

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
            runs.append(
                {"run_id": run_id, "summary": _load(summary), "ablation": _ablation(summary.parent)}
            )
        return runs

    def get_evaluation(self, run_id: str) -> JsonObject | None:
        if not _RUN_ID.match(run_id) or run_id.startswith("_"):
            return None
        directory = self._results_dir / run_id
        summary = directory / "summary.json"
        if not summary.is_file():
            return None
        result: JsonObject = {
            "run_id": run_id,
            "summary": _load(summary),
            "ablation": _ablation(directory),
        }
        config = directory / "config.json"
        if config.is_file():
            result["config"] = _load(config)
        return result

    # ---------------------------------------------------------------- evaluation detail

    def _run_dir(self, run_id: str) -> Path | None:
        if not _RUN_ID.match(run_id) or run_id.startswith("_"):
            return None
        directory = self._results_dir / run_id
        return directory if (directory / "summary.json").is_file() else None

    def evaluation_responses(
        self,
        run_id: str,
        *,
        item_id: str | None = None,
        status: str | None = None,
        level: str | None = None,
        split: str | None = None,
        failed: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> JsonObject | None:
        """Question-level rows exactly as the harness wrote them, filtered and paginated.

        Gold expectations that quote restricted material (forbidden facts and patterns, used by
        the scorers to detect leaks) are removed, so the route never repeats what it guards.
        """
        directory = self._run_dir(run_id)
        if directory is None:
            return None
        path = directory / "responses.jsonl"
        rows: list[JsonObject] = []
        if path.is_file():
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        rows.append(_public_row(json.loads(line)))
        if item_id:
            rows = [r for r in rows if r.get("id") == item_id]
        if status:
            rows = [r for r in rows if r.get("status") == status]
        if level:
            rows = [r for r in rows if r.get("level") == level]
        if split:
            rows = [r for r in rows if r.get("split") == split]
        if failed is not None:
            rows = [r for r in rows if _failed(r) is failed]
        page_size = max(1, min(page_size, MAX_PAGE_SIZE))
        page = max(1, page)
        start = (page - 1) * page_size
        return {
            "run_id": run_id,
            "count": len(rows),
            "page": page,
            "page_size": page_size,
            "results": rows[start : start + page_size],
        }

    def evaluation_report(self, run_id: str) -> JsonObject | None:
        directory = self._run_dir(run_id)
        if directory is None:
            return None
        report = directory / "report.md"
        markdown = report.read_text(encoding="utf-8") if report.is_file() else ""
        return {"run_id": run_id, "markdown": markdown}

    def evaluation_extra(self, run_id: str, name: str) -> JsonObject | None:
        """An optional analysis file of a run (calibration or retrieval), or None if absent."""
        directory = self._run_dir(run_id)
        if directory is None or name not in OPTIONAL_ANALYSES:
            return None
        path = directory / OPTIONAL_ANALYSES[name]
        return {"run_id": run_id, name: _load(path) if path.is_file() else None}

    # ---------------------------------------------------------------- configuration

    def overrides(self) -> list[JsonObject]:
        """Manual corrections to the understanding layer (an empty list is a real answer)."""
        if self._overrides_path is None or not self._overrides_path.is_file():
            return []
        with self._overrides_path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle) or {}
        entries = data.get("overrides") or []
        return [dict(e) for e in entries if isinstance(e, dict)]

    def model_status(self, *, per_request_selection: bool) -> JsonObject:
        """Which providers have a key configured (true or false only) and the active profiles."""
        config = load_config(self._providers_path)
        providers: dict[str, Any] = config["providers"]
        rows = []
        for name, spec in sorted(providers.items()):
            names = [spec["api_key_env"]] if spec.get("api_key_env") else []
            names += list(spec.get("api_key_envs") or [])
            rows.append(
                {
                    "provider": name,
                    "model": spec.get("model", "extractive-fallback"),
                    "needs_key": bool(names),
                    "key_configured": any(bool(os.environ.get(n)) for n in names)
                    if names
                    else True,
                    "keys_configured": sum(1 for n in names if os.environ.get(n)),
                    "optional": bool(spec.get("optional", False)),
                }
            )
        return {
            "providers": rows,
            "active_profiles": {
                "answer": selected_profile("answer") or config.get("default_profile"),
                "ingest": selected_profile("ingest") or config.get("default_profile"),
            },
            "per_request_selection": per_request_selection,
        }


def _ablation(run_dir: Path) -> str | None:
    """The part of the system a run switched off (from its config), or None for the full system."""
    config = run_dir / "config.json"
    if not config.is_file():
        return None
    value = _load(config).get("ablation")
    return str(value) if value else None


def _load(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _public_row(row: JsonObject) -> JsonObject:
    expected = dict(row.get("expected") or {})
    for name in _GUARDED_EXPECTATIONS:
        expected.pop(name, None)
    scores = dict(row.get("scores") or {})
    if isinstance(scores.get("forbidden_violations"), list):
        # The text of a violation can quote what the scorer guards; the count says enough.
        scores["forbidden_violations"] = len(scores["forbidden_violations"])
    return {**row, "expected": expected, "scores": scores}


def _failed(row: JsonObject) -> bool:
    scores = row.get("scores") or {}
    return not (scores.get("status_ok") is True and scores.get("correct") is not False)
