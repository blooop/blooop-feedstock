#!/bin/bash
# Update the recipe of each package in a release. A package whose update fails keeps
# its old recipe and leaves the build matrix, so the other packages still release.
#
# Usage: update-recipes.sh PACKAGES_JSON MATRIX_JSON
#
# Writes to GITHUB_OUTPUT: matrix (without the failed packages), has-builds, and
# failed (a space-separated list; the verify job fails when it is not empty).
set -euo pipefail

PACKAGES=$1
MATRIX=$2
FAILED=()

update_recipe() {
  local package=$1 current=$2 latest=$3
  case "$package" in
    claude-shim | codex-shim)
      # Independently-versioned shims: only the version changes
      sed -i "s/version: \"$current\"/version: \"$latest\"/" "recipes/$package/recipe.yaml"
      ;;
    *)
      if [ -f "scripts/update-$package.py" ]; then
        # stdin is the package list of the loop below: keep the script away from it
        pixi run python "scripts/update-$package.py" "$latest" < /dev/null
      elif [ "$current" != "$latest" ]; then
        echo "$package has no update script, so its recipe stays at $current"
        return 1
      fi
      ;;
  esac
}

# An entry with platforms is a retry of the current recipe: nothing to update
while IFS='|' read -r package current latest; do
  echo "Updating $package from $current to $latest..."
  if ! update_recipe "$package" "$current" "$latest"; then
    echo "::error::Cannot update $package from $current to $latest. This release skips it."
    git checkout -- "recipes/$package"
    FAILED+=("$package")
  fi
done < <(jq -r '.[] | select(.platforms == null) | "\(.package)|\(.current)|\(.latest)"' <<< "$PACKAGES")

MATRIX=$(jq -c --arg failed "${FAILED[*]}" '
  ($failed | split(" ")) as $skip |
  .include |= map(select(.package | IN($skip[]) | not))' <<< "$MATRIX")

{
  echo "matrix=$MATRIX"
  echo "has-builds=$(jq '.include | length > 0' <<< "$MATRIX")"
  echo "failed=${FAILED[*]}"
} | tee -a "$GITHUB_OUTPUT"
