"""The layer contracts in .importlinter must hold."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_import_linter_contracts_hold(repo_root: Path) -> None:
    code = (
        "import sys; from importlinter.cli import lint_imports_command; "
        "sys.exit(lint_imports_command())"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=repo_root,
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(repo_root / "src"), "PATH": ""},
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
