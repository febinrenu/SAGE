"""Guards that keep the repository clean and the judgement free of hard-coded corpus knowledge."""

from __future__ import annotations

import ast
import hashlib
import subprocess
from pathlib import Path

import pytest

TRACKED_FORBIDDEN_FRAGMENTS = (
    ".env",
    ".sqlite3",
    ".local/",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv/",
    "data/derived/cache/",
)


def _git_files(repo_root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=repo_root, capture_output=True, text=True, check=True
    ).stdout
    return [line for line in out.splitlines() if line]


def test_kb_matches_its_hash_manifest(repo_root: Path) -> None:
    manifest = repo_root / "data" / "kb.sha256"
    kb = repo_root / "data" / "kb"
    lines = [ln for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 150
    for line in lines:
        digest, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        actual = hashlib.sha256((kb / name).read_bytes()).hexdigest()
        assert actual == digest, f"{name} no longer matches the provided knowledge base"
    assert {p.name for p in kb.iterdir()} == {ln.split(maxsplit=1)[1].lstrip("*") for ln in lines}


def _is_env_example(path: str) -> bool:
    return path.rsplit("/", 1)[-1] == ".env.example"


def test_no_ignored_or_secret_files_are_tracked(repo_root: Path) -> None:
    tracked = _git_files(repo_root)
    offenders = [
        f
        for f in tracked
        if not _is_env_example(f) and any(fragment in f for fragment in TRACKED_FORBIDDEN_FRAGMENTS)
    ]
    assert not offenders, offenders


def test_env_example_files_name_variables_but_hold_no_values(repo_root: Path) -> None:
    """An example file documents settings; a value in it is a secret waiting to leak."""
    for path in (f for f in _git_files(repo_root) if _is_env_example(f)):
        for line in (repo_root / path).read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            name, value = stripped.split("=", 1)
            assert not _looks_secret(name, value.strip()), f"{path}: {name} has a value"


def _looks_secret(name: str, value: str) -> bool:
    secretive = any(word in name.upper() for word in ("KEY", "SECRET", "TOKEN", "PASSWORD"))
    return secretive and bool(value)


ALLOWED_TOP_LEVEL = {
    ".dockerignore",
    ".env.example",
    ".gitattributes",
    ".github",
    ".gitignore",
    ".importlinter",
    ".pre-commit-config.yaml",
    ".secrets.baseline",
    "Dockerfile",
    "Makefile",
    "README.md",
    "config",
    "data",
    "docker-compose.prod.yml",
    "docker-compose.yml",
    "docs",
    "evaluation",
    "frontend",
    "manage.py",
    "pyproject.toml",
    "requirements-dev.txt",
    "requirements.txt",
    "src",
    "start.bat",
    "tests",
}


def test_only_expected_top_level_paths_are_tracked(repo_root: Path) -> None:
    """Planning notes, assistant folders and scratch files must never be committed.

    An allowlist catches any stray top-level path without having to name it.
    """
    top_level = {f.split("/", 1)[0] for f in _git_files(repo_root)}
    assert top_level <= ALLOWED_TOP_LEVEL, sorted(top_level - ALLOWED_TOP_LEVEL)


def test_src_never_imports_the_evaluation_package(repo_root: Path) -> None:
    offenders: list[str] = []
    for path in (repo_root / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            if any(m == "evaluation" or m.startswith("evaluation.") for m in modules):
                offenders.append(str(path))
    assert not offenders, offenders


def _kb_identifiers(repo_root: Path) -> list[str]:
    kb = repo_root / "data" / "kb"
    # Full filenames, plus hyphenated stems (distinctive ids). Single words such as the name of a
    # document kind are ordinary vocabulary and are allowed.
    return sorted({p.name for p in kb.iterdir()} | {p.stem for p in kb.iterdir() if "-" in p.stem})


@pytest.mark.parametrize("subdir", ["src", "config"])
def test_no_knowledge_base_filename_or_doc_id_appears_in_code(repo_root: Path, subdir: str) -> None:
    identifiers = _kb_identifiers(repo_root)
    offenders: list[str] = []
    for path in (repo_root / subdir).rglob("*"):
        if (
            path.suffix not in {".py", ".yaml", ".yml", ".md", ".txt", ".json"}
            or not path.is_file()
        ):
            continue
        if "__pycache__" in path.parts or "migrations" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        offenders.extend(f"{path}: {ident}" for ident in identifiers if ident in text)
    assert not offenders, offenders[:10]
