#!/bin/bash
# Antigravity CLI bootstrap shim
#
# Installed by the `antigravity-shim` conda package as $PREFIX/bin/agy. This shim
# does NOT redistribute the Antigravity CLI. On first run it performs Google's
# official install (the same thing `curl -fsSL .../install.sh | bash` produces),
# then execs the resulting binary.
#
# Why a shim instead of packaging the binary directly: the Antigravity CLI is
# proprietary and updates itself in the background. Running the official install
# keeps Google's own update path working, and this package never has to be
# re-published for a new Antigravity release.
#
# Env:
#   AGY_INSTALL_DIR      where the real `agy` lives (default ~/.local/bin, the
#                        official installer's default); passed to the installer
#                        as --dir when set
#   AGY_INSTALLER_URL    override the installer URL (default: Google's)
#   DEBUG_SHIM=1         verbose diagnostics on stderr

debug() {
    if [ "${DEBUG_SHIM:-}" = "1" ]; then
        echo "[antigravity-shim] $*" >&2
    fi
}

INSTALL_DIR="${AGY_INSTALL_DIR:-$HOME/.local/bin}"
REAL_AGY="$INSTALL_DIR/agy"
INSTALLER_URL="${AGY_INSTALLER_URL:-https://antigravity.google/cli/install.sh}"

debug "INSTALL_DIR=$INSTALL_DIR"
debug "REAL_AGY=$REAL_AGY"

# Refuse to exec ourselves: that happens when AGY_INSTALL_DIR points at the conda
# prefix's bin, and it would loop forever (or the installer would overwrite the shim).
SELF="$(readlink -f "${BASH_SOURCE[0]}" 2>/dev/null || printf '%s' "${BASH_SOURCE[0]}")"
TARGET="$(readlink -f "$REAL_AGY" 2>/dev/null || printf '%s' "$REAL_AGY")"
if [ "$SELF" = "$TARGET" ]; then
    echo "agy: AGY_INSTALL_DIR ($INSTALL_DIR) is where this shim lives." >&2
    echo "     Set AGY_INSTALL_DIR to another directory, or unset it." >&2
    exit 1
fi

fetch_installer() {
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL "$INSTALLER_URL"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- "$INSTALLER_URL"
    else
        echo "agy: curl or wget is required to install the Antigravity CLI on first run." >&2
        return 1
    fi
}

# Run Google's official installer. It verifies the download's SHA-512 against the
# release manifest, writes the binary to $INSTALL_DIR/agy, then runs `agy install`
# to set up the shell environment.
bootstrap() {
    local tmp
    tmp="$(mktemp)" || return 1
    trap "rm -f '$tmp'" RETURN
    if ! fetch_installer >"$tmp"; then
        return 1
    fi
    if [ ! -s "$tmp" ]; then
        echo "agy: downloaded installer was empty." >&2
        return 1
    fi
    if [ -n "${AGY_INSTALL_DIR:-}" ]; then
        bash "$tmp" --dir "$INSTALL_DIR" >&2
    else
        bash "$tmp" >&2
    fi
}

if [ ! -x "$REAL_AGY" ]; then
    echo "agy: first run — performing one-time Antigravity CLI install into $INSTALL_DIR ..." >&2
    if ! bootstrap; then
        echo "agy: installation failed (network access is required on first run)." >&2
        echo "     See https://antigravity.google/docs/cli/install" >&2
        exit 1
    fi
    if [ ! -x "$REAL_AGY" ]; then
        echo "agy: installer completed but no runnable binary was found at $REAL_AGY" >&2
        exit 1
    fi
fi

debug "exec $REAL_AGY $*"
exec "$REAL_AGY" "$@"
