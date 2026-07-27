#!/usr/bin/env python3
"""Fail if any secret value from .env appears in staged (to-be-committed) content.

Runs as part of the pre-commit hook after sanitize.py, as a safety net so that
real secret values can never be committed even if generalization was skipped.

Usage:
    python scripts/check_secrets.py --env .env
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# Public identifiers that legitimately appear in tracked files (agent name,
# blueprint name). They are kept in .env only so templates can be rendered.
NON_SECRET_VARS = {"AGENT_NAME", "BLUEPRINT_ID"}


def load_env_values(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key in NON_SECRET_VARS:
            continue
        # Ignore obvious placeholder/sample values.
        if key and val and "0000-0000" not in val and val.lower() not in {"your-project", "rg-your-group"}:
            values[key] = val
    return values


def staged_diff() -> str:
    result = subprocess.run(
        ["git", "diff", "--cached", "--no-color"],
        check=True,
        capture_output=True,
    )
    return result.stdout.decode("utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", default=".env")
    args = parser.parse_args()

    values = load_env_values(Path(args.env))
    if not values:
        return 0

    diff = staged_diff()
    leaked = sorted({name for name, value in values.items() if value in diff})
    if leaked:
        sys.stderr.write(
            "[pre-commit] Blocked: secret value(s) present in staged changes: "
            + ", ".join(leaked)
            + "\nRun sanitize before committing, or remove the value.\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
