#!/usr/bin/env python3
"""
Update script for pkl package in the blooop-feedstock.

This script monitors the apple/pkl GitHub repository for new releases
and updates the recipe with the latest version and checksums for all platforms.
"""

import sys
import re
import json
import hashlib
from pathlib import Path
import urllib.request

GITHUB_REPO = "apple/pkl"
GITHUB_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RECIPE_PATH = Path("recipes/pkl/recipe.yaml")

# Platform-specific binary names
PLATFORM_BINARIES = {
    "linux-64": "pkl-linux-amd64",
    "linux-aarch64": "pkl-linux-aarch64",
    "osx-arm64": "pkl-macos-aarch64",
    "win-64": "pkl-windows-amd64.exe",
}


def get_latest_release():
    """Fetch the latest release information from GitHub API."""
    try:
        with urllib.request.urlopen(GITHUB_API_URL) as response:
            data = json.loads(response.read().decode())
            # pkl uses bare version numbers (e.g., "0.30.2"), no v prefix
            version = data["tag_name"]
            assets = {asset["name"]: asset["browser_download_url"] for asset in data["assets"]}
            return version, assets
    except Exception as e:
        print(f"Failed to fetch latest release: {e}")
        sys.exit(1)


def get_version(version_arg: str | None = None):
    """Get pkl version - either from argument or fetch latest from GitHub."""
    if version_arg:
        return version_arg, None

    version, assets = get_latest_release()
    return version, assets


def download_and_hash(url: str) -> str:
    """Download a file and return its SHA256 hash."""
    print(f"  Downloading {url.split('/')[-1]}...")
    try:
        with urllib.request.urlopen(url) as response:
            data = response.read()
            sha256_hash = hashlib.sha256(data).hexdigest()
            print(f"  SHA256: {sha256_hash}")
            return sha256_hash
    except Exception as e:
        print(f"  Failed to download: {e}")
        return ""


def get_checksums(version: str, assets: dict | None = None) -> dict[str, str]:
    """Get SHA256 checksums for all platform binaries."""
    checksums = {}

    if assets is None:
        # Build URLs manually if assets not provided
        base_url = f"https://github.com/{GITHUB_REPO}/releases/download/{version}"
        assets = {name: f"{base_url}/{name}" for name in PLATFORM_BINARIES.values()}

    print("Fetching checksums for all platforms...")

    for platform, binary_name in PLATFORM_BINARIES.items():
        if binary_name in assets:
            url = assets[binary_name]
            checksums[platform] = download_and_hash(url)
        else:
            print(f"  Binary not found for {platform}: {binary_name}")
            checksums[platform] = ""

    # One missing source stops the build on every platform, so do not write it.
    missing = [platform for platform, checksum in checksums.items() if not checksum]
    if missing:
        print(f"No binary for: {', '.join(missing)}")
        sys.exit(1)

    return checksums


def update_recipe(version: str, checksums: dict[str, str]) -> None:
    """Update the recipe.yaml file with new version and checksums."""
    if not RECIPE_PATH.exists():
        print(f"Recipe file not found: {RECIPE_PATH}")
        sys.exit(1)

    recipe = RECIPE_PATH.read_text()

    # Check current version
    current_version_match = re.search(r'version: "([^"]+)"', recipe)
    current_version = current_version_match.group(1) if current_version_match else None

    # Update version in package section
    recipe = re.sub(r'(package:.*?version:\s*)"[^"]+"', f'\\1"{version}"', recipe, count=1, flags=re.DOTALL)

    # Update version in all URLs (pkl uses bare version, no v prefix)
    if current_version:
        recipe = re.sub(
            rf'(https://github.com/{GITHUB_REPO}/releases/download/){current_version}(/)',
            rf'\g<1>{version}\g<2>',
            recipe
        )

    # Update checksums for each platform
    selector_map = {
        "linux and x86_64": "linux-64",
        "linux and aarch64": "linux-aarch64",
        "osx and arm64": "osx-arm64",
        "win": "win-64",
    }

    for selector, platform in selector_map.items():
        if platform in checksums and checksums[platform]:
            # Match sha256 line with specific selector
            pattern = rf'(sha256:\s*)[\da-f]{{64}}(\s*#\s*\[{re.escape(selector)}\])'
            replacement = rf'\g<1>{checksums[platform]}\g<2>'
            recipe = re.sub(pattern, replacement, recipe)
            print(f"  Updated checksum for {platform}")

    # Reset build number if version changed
    if current_version != version:
        recipe = re.sub(r'number: \d+', 'number: 0', recipe)
        print(f"Updated package version to {version} and reset build number to 0")
    else:
        print(f"Version {version} is already current, keeping existing build number")

    RECIPE_PATH.write_text(recipe)


def main():
    """Main function to update pkl recipe."""
    print("Updating pkl package...")

    # Get version from command line or fetch latest
    version_arg = sys.argv[1] if len(sys.argv) > 1 else None
    version, assets = get_version(version_arg)
    print(f"Target version: {version}")

    # Get checksums for all platforms
    checksums = get_checksums(version, assets)

    # Update the recipe
    update_recipe(version, checksums)

    print("pkl package update complete!")


if __name__ == "__main__":
    main()
