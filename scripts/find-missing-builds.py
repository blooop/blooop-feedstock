#!/usr/bin/env python3
"""
Find platforms where the channel does not have a recipe's current version.

The release workflow commits a version bump before it builds. If one platform
then fails to build (for example, no macOS runner was free), the recipe already
has the new version, so the update check says "up to date" and that platform
never gets it. This script finds those platforms, so the workflow can retry them.

Usage: find-missing-builds.py PLATFORMS_JSON PACKAGE_PLATFORMS_JSON PACKAGE...

PLATFORMS_JSON is the default platform list. PACKAGE_PLATFORMS_JSON maps a package
to its own list. Prints a JSON list of {package, current, latest, platforms}.
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

CHANNEL_URL = "https://repo.prefix.dev/blooop"


def published(subdir: str) -> set[tuple[str, str]] | None:
    """Return the (name, version) pairs in a channel subdir, or None if unreadable."""
    try:
        request = urllib.request.Request(
            f"{CHANNEL_URL}/{subdir}/repodata.json", headers={"User-Agent": "feedstock-ci"}
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            repodata = json.load(response)
    except (OSError, ValueError) as error:
        print(f"Cannot read {subdir} repodata: {error}", file=sys.stderr)
        return None
    records = {**repodata.get("packages", {}), **repodata.get("packages.conda", {})}
    return {(record["name"], record["version"]) for record in records.values()}


def recipe_version(package: str) -> str:
    """Return the version in a package's recipe."""
    recipe = Path(f"recipes/{package}/recipe.yaml").read_text()
    match = re.search(r'^  version:\s*"([^"]+)"', recipe, flags=re.MULTILINE)
    if not match:
        sys.exit(f"No version found in the {package} recipe")
    return match.group(1)


def find_missing(
    versions: dict[str, str],
    platforms: dict[str, list[str]],
    channel: dict[str, set[tuple[str, str]] | None],
) -> list[dict]:
    """List each package that some platform lacks. An unreadable subdir is not a gap."""
    missing = []
    for package, version in versions.items():
        if channel["noarch"] is None or (package, version) in channel["noarch"]:
            continue
        gaps = [
            platform
            for platform in platforms[package]
            if channel[platform] is not None and (package, version) not in channel[platform]
        ]
        if gaps:
            missing.append(
                {"package": package, "current": version, "latest": version, "platforms": gaps}
            )
    return missing


def main() -> None:
    default_platforms = json.loads(sys.argv[1])
    package_platforms = json.loads(sys.argv[2])
    packages = sys.argv[3:]
    channel = {subdir: published(subdir) for subdir in ["noarch", *default_platforms]}
    missing = find_missing(
        {package: recipe_version(package) for package in packages},
        {package: package_platforms.get(package, default_platforms) for package in packages},
        channel,
    )
    print(json.dumps(missing, separators=(",", ":")))


if __name__ == "__main__":
    main()
