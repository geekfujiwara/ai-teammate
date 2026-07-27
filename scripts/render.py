#!/usr/bin/env python3
"""Render agents/minions/agent.template.yaml into a concrete agent.yaml.

Placeholders use ${VAR} syntax and are substituted from environment variables.
Fails fast if any required variable is missing so secrets are never left as
literal placeholders in the deployed manifest.

Usage:
    python scripts/render.py \
        --template agents/minions/agent.template.yaml \
        --output agents/minions/agent.yaml
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r"\$\{([A-Z0-9_]+)\}")


def render(template_text: str) -> str:
    missing: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        name = match.group(1)
        value = os.environ.get(name)
        if value is None or value == "":
            missing.append(name)
            return match.group(0)
        return value

    result = PLACEHOLDER.sub(_sub, template_text)
    if missing:
        unique = sorted(set(missing))
        raise SystemExit(
            "Missing required environment variables: " + ", ".join(unique)
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--template",
        default="agents/minions/agent.template.yaml",
        help="Path to the template YAML.",
    )
    parser.add_argument(
        "--output",
        default="agents/minions/agent.yaml",
        help="Path to write the rendered YAML.",
    )
    args = parser.parse_args()

    template_path = Path(args.template)
    if not template_path.is_file():
        raise SystemExit(f"Template not found: {template_path}")

    rendered = render(template_path.read_text(encoding="utf-8"))

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    print(f"Rendered {template_path} -> {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
