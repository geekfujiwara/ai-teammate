#!/usr/bin/env python3
"""Build the Teams app package for the minions agent.

Renders ``teams/manifest.template.json`` (``${VAR}`` placeholders resolved from
environment variables / ``.env``) and generates the Teams icons from
``minions.png``:

  - color icon:   192x192 PNG (full color)
  - outline icon: 32x32 PNG, white silhouette on transparency (Teams spec)

The resulting ZIP is uploaded once in the Teams admin center
(Manage apps > Upload) so an instance of the agent can be created for the org.
The package contains real identifiers, so it is git-ignored.

Usage:
    python scripts/build_teams_package.py
    python scripts/build_teams_package.py --output teams/minions-teams-app.zip
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

from PIL import Image

COLOR_SIZE = 192
OUTLINE_SIZE = 32
PLACEHOLDER = re.compile(r"\$\{([A-Z0-9_]+)\}")


def load_env(path: Path) -> None:
    """Load KEY=VALUE pairs from a .env file without overriding real env vars."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def render(template: str) -> str:
    missing: list[str] = []

    def substitute(match: re.Match[str]) -> str:
        name = match.group(1)
        value = os.environ.get(name)
        if not value:
            missing.append(name)
            return match.group(0)
        return value

    result = PLACEHOLDER.sub(substitute, template)
    if missing:
        raise SystemExit(
            "Missing environment variables: " + ", ".join(sorted(set(missing)))
        )
    return result


def make_color_icon(icon_path: Path, size: int = COLOR_SIZE) -> bytes:
    img = Image.open(icon_path).convert("RGBA").resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def make_outline_icon(icon_path: Path, size: int = OUTLINE_SIZE) -> bytes:
    """White silhouette on a transparent background, as Teams requires."""
    img = Image.open(icon_path).convert("RGBA").resize((size, size), Image.LANCZOS)
    white = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    white.putalpha(img.getchannel("A"))
    buf = io.BytesIO()
    white.save(buf, format="PNG")
    return buf.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", default="teams/manifest.template.json")
    parser.add_argument("--icon", default="minions.png")
    parser.add_argument("--output", default="teams/minions-teams-app.zip")
    parser.add_argument("--env", default=".env")
    args = parser.parse_args()

    template_path = Path(args.template)
    icon = Path(args.icon)
    output = Path(args.output)

    if not template_path.is_file():
        raise SystemExit(f"Manifest template not found: {template_path}")
    if not icon.is_file():
        raise SystemExit(f"Icon not found: {icon}")

    load_env(Path(args.env))
    manifest_text = render(template_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_text)

    color_name = manifest["icons"]["color"]
    outline_name = manifest["icons"]["outline"]

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", manifest_text)
        zf.writestr(color_name, make_color_icon(icon))
        zf.writestr(outline_name, make_outline_icon(icon))

    print(f"Built Teams package: {output}")
    print(f"  app name     : {manifest['name']['short']} (v{manifest['version']})")
    print(f"  color  icon  : {color_name} ({COLOR_SIZE}x{COLOR_SIZE}) from {icon}")
    print(f"  outline icon : {outline_name} ({OUTLINE_SIZE}x{OUTLINE_SIZE}) from {icon}")
    print("Upload it in the Teams admin center > Manage apps to create an instance.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
