#!/usr/bin/env python3
"""
Update script for the uhk-agent package in the blooop-feedstock.

Moves recipes/uhk-agent/recipe.yaml to a new UltimateHackingKeyboard/agent release: the version,
the download URLs and the sha256 of each platform archive.

Usage: update-uhk-agent.py [VERSION]   (default: the latest release)
"""

import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

GITHUB_REPO = "UltimateHackingKeyboard/agent"
GITHUB_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RECIPE_PATH = Path("recipes/uhk-agent/recipe.yaml")

# Recipe selector -> release asset name
ASSETS = {
    "linux and x86_64": "UHK.Agent-{version}-linux-x86_64.AppImage",
    "linux and aarch64": "UHK.Agent-{version}-linux-arm64.AppImage",
}


def get_latest_version() -> str:
    """Return the latest release version, without the "v" of its tag."""
    with urllib.request.urlopen(GITHUB_API_URL) as response:
        return json.load(response)["tag_name"].removeprefix("v")


def download_and_hash(url: str) -> str:
    """Download a file and return its SHA256 hash."""
    print(f"  Downloading {url}")
    sha256 = hashlib.sha256()
    with urllib.request.urlopen(url) as response:
        while chunk := response.read(1 << 20):
            sha256.update(chunk)
    print(f"  SHA256: {sha256.hexdigest()}")
    return sha256.hexdigest()


def substitute(pattern: str, replacement: str, text: str) -> str:
    """Replace exactly one match, or stop: a silent miss would ship the old source."""
    text, count = re.subn(pattern, replacement, text)
    if count != 1:
        sys.exit(f"Expected one match for {pattern!r} in {RECIPE_PATH}, found {count}")
    return text


def update_recipe(recipe: str, version: str, checksums: dict[str, str]) -> str:
    """Return the recipe text moved to the new version and checksums."""
    match = re.search(r'^  version: "([^"]+)"', recipe, flags=re.MULTILINE)
    if not match:
        sys.exit(f"No version found in {RECIPE_PATH}")
    current = match.group(1)

    # The version is in the package section, the URLs and the comments.
    recipe = recipe.replace(current, version)

    for selector, sha256 in checksums.items():
        if f"/v{version}/{ASSETS[selector].format(version=version)}  # [{selector}]" not in recipe:
            sys.exit(f"No source URL for [{selector}] at {version} in {RECIPE_PATH}")
        recipe = substitute(
            rf"(sha256: )[0-9a-f]{{64}}(\s*# \[{re.escape(selector)}\])",
            rf"\g<1>{sha256}\g<2>",
            recipe,
        )

    # A new version starts at build 0; a rebuild keeps its build number.
    if current != version:
        recipe = substitute(r"(?m)^  number: \d+$", "  number: 0", recipe)
    print(f"uhk-agent: {current} -> {version}")
    return recipe


def main() -> None:
    version = (sys.argv[1] if len(sys.argv) > 1 else get_latest_version()).removeprefix("v")
    base_url = f"https://github.com/{GITHUB_REPO}/releases/download/v{version}"
    checksums = {
        selector: download_and_hash(f"{base_url}/{asset.format(version=version)}")
        for selector, asset in ASSETS.items()
    }
    RECIPE_PATH.write_text(update_recipe(RECIPE_PATH.read_text(), version, checksums))


if __name__ == "__main__":
    main()
