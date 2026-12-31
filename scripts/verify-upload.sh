#!/bin/bash
# Check that the channel serves every package file below a directory of build artifacts.
# It asks for each file, not for repodata.json: the index can lag uploads by an hour.
#
# Usage: verify-upload.sh ARTIFACTS_DIR
# ATTEMPTS and WAIT (seconds) set how long it waits for a file to appear.
set -euo pipefail

CHANNEL_URL="https://repo.prefix.dev/blooop"
ATTEMPTS=${ATTEMPTS:-10}
WAIT=${WAIT:-60}

served() {
  local file=$1 subdir
  shift
  for subdir in "$@"; do
    if curl -fsSL -r 0-0 --max-time 60 -o /dev/null "$CHANNEL_URL/$subdir/$file" 2> /dev/null; then
      echo "  $subdir/$file: available"
      return 0
    fi
  done
  return 1
}

mapfile -t pending < <(find "$1" -name '*.conda')
if [ "${#pending[@]}" -eq 0 ]; then
  echo "::error::No built packages to verify"
  exit 1
fi

for ((attempt = 1; attempt <= ATTEMPTS; attempt++)); do
  missing=()
  for path in "${pending[@]}"; do
    # The artifact directory is conda-<package>-<platform>. download-artifact leaves it
    # out when there is only one artifact, so then every subdir is possible.
    platform=$(basename "$(dirname "$path")" | grep -oE '(linux-64|linux-aarch64|osx-arm64)$' || true)
    # shellcheck disable=SC2086
    served "$(basename "$path")" ${platform:-linux-64 linux-aarch64 osx-arm64} noarch || missing+=("$path")
  done
  [ "${#missing[@]}" -eq 0 ] && exit 0
  pending=("${missing[@]}")
  [ "$attempt" -lt "$ATTEMPTS" ] && echo "${#pending[@]} missing, attempt $attempt of $ATTEMPTS" && sleep "$WAIT"
done

for path in "${pending[@]}"; do
  echo "::error::$path is not in the channel"
done
exit 1
