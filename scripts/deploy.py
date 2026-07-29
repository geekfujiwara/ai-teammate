#!/usr/bin/env python3
"""Deploy a new Foundry agent version from a rendered manifest.

Reads a rendered agent manifest (see scripts/render.py) and creates a new
agent version in the target Microsoft Foundry project using the
azure-ai-projects SDK. On success the new version becomes the "latest"
(unless the manifest marks it as a draft).

Environment:
    FOUNDRY_PROJECT_ENDPOINT  Foundry project endpoint, found on the project
                              Overview page, e.g.
                              https://<account>.services.ai.azure.com/api/projects/<project>

Auth: uses DefaultAzureCredential, which supports azure/login (OIDC) in CI,
Azure CLI locally, managed identity, and environment credentials.

Usage:
    python scripts/deploy.py --manifest agents/kobito/agent.yaml
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import yaml
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        default="agents/kobito/agent.yaml",
        help="Path to the rendered agent manifest (YAML).",
    )
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        raise SystemExit(f"Manifest not found: {manifest_path}")

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))

    agent_name = manifest.get("name")
    definition = manifest.get("definition")
    if not agent_name or not definition:
        raise SystemExit("Manifest must contain top-level 'name' and 'definition'.")

    description = manifest.get("description") or ""
    draft = bool(manifest.get("draft", False))
    blueprint_reference = manifest.get("blueprint_reference")

    endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT")
    if not endpoint:
        raise SystemExit("Missing required environment variable: FOUNDRY_PROJECT_ENDPOINT")

    create_kwargs = {
        "agent_name": agent_name,
        "definition": definition,
        "description": description,
        "draft": draft,
    }
    if blueprint_reference:
        create_kwargs["blueprint_reference"] = blueprint_reference

    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(endpoint=endpoint, credential=credential, allow_preview=True) as project_client,
    ):
        version = project_client.agents.create_version(**create_kwargs)
        print(f"Deployed agent '{version.name}' version '{version.version}' (id: {version.id})")
        # With the agent endpoint set to "always use latest" (default), this
        # new version is automatically served to Microsoft 365 Copilot and
        # Teams — no Playwright / portal step required.
        print("Active version selector 'always use latest' serves this version to Teams/M365.")

        # Expose the version so the workflow can tag the GitHub release with it.
        github_output = os.environ.get("GITHUB_OUTPUT")
        if github_output:
            with open(github_output, "a", encoding="utf-8") as handle:
                handle.write(f"version={version.version}\n")
                handle.write(f"agent-id={version.id}\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
