#!/usr/bin/env bash
# =============================================================================
# lint.sh — Validate the archiso profile before building
# =============================================================================
# Checks:
#   1. packages.x86_64 syntax (one package per line, no duplicates)
#   2. Required files exist (profiledef.sh, pacman.conf, packages.x86_64)
#   3. Shell scripts are syntactically valid (bash -n)
#   4. File permissions are sane (no world-writable files in airootfs)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PROFILE_DIR="$REPO_DIR/profile"

FAIL=0

log()   { printf '\033[1;34m[lint]\033[0m %s\n' "$*"; }
ok()    { printf '\033[1;32m  [ok]\033[0m %s\n' "$*"; }
warn()  { printf '\033[1;33m  [warn]\033[0m %s\n' "$*"; }
err()   { printf '\033[1;31m  [FAIL]\033[0m %s\n' "$*"; FAIL=1; }

# -----------------------------------------------------------------------------
# 1. Required files
# -----------------------------------------------------------------------------
log "Checking required profile files..."
for f in profiledef.sh packages.x86_64 pacman.conf; do
    if [[ -f "$PROFILE_DIR/$f" ]]; then
        ok "$f present"
    else
        err "$f missing"
    fi
done

# -----------------------------------------------------------------------------
# 2. packages.x86_64 syntax
# -----------------------------------------------------------------------------
log "Validating packages.x86_64..."
PKG_FILE="$PROFILE_DIR/packages.x86_64"
if [[ -f "$PKG_FILE" ]]; then
    mapfile -t PKGS < <(grep -vE '^\s*(#|$)' "$PKG_FILE")
    # Trim whitespace
    PKGS=("${PKGS[@]## }")
    PKGS=("${PKGS[@]%% }")
    # Remove empties
    CLEAN=()
    for p in "${PKGS[@]}"; do
        [[ -n "$p" ]] && CLEAN+=("$p")
    done

    # Duplicate check
    mapfile -t DUPES < <(printf '%s\n' "${CLEAN[@]}" | sort | uniq -d)
    if [[ ${#DUPES[@]} -gt 0 ]]; then
        err "Duplicate packages found: ${DUPES[*]}"
    else
        ok "No duplicate packages (${#CLEAN[@]} entries)"
    fi

    # Each entry must be a valid pkgbase name (no spaces, no shell metachars)
    BAD=()
    for p in "${CLEAN[@]}"; do
        if [[ ! "$p" =~ ^[a-zA-Z0-9][a-zA-Z0-9._+-]*$ ]]; then
            BAD+=("$p")
        fi
    done
    if [[ ${#BAD[@]} -gt 0 ]]; then
        err "Invalid package names: ${BAD[*]}"
    else
        ok "All package names look valid"
    fi
else
    err "packages.x86_64 not found"
fi

# -----------------------------------------------------------------------------
# 3. Shell script syntax
# -----------------------------------------------------------------------------
log "Checking shell script syntax..."
for shf in "$PROFILE_DIR/build.sh" "$SCRIPT_DIR/lint.sh"; do
    if [[ -f "$shf" ]]; then
        if bash -n "$shf" 2>/dev/null; then
            ok "$(basename "$shf") syntax valid"
        else
            err "$(basename "$shf") has syntax errors"
        fi
    fi
done

# -----------------------------------------------------------------------------
# 4. Permissions — no world-writable files in airootfs
# -----------------------------------------------------------------------------
log "Checking airootfs permissions..."
AIROOTFS="$PROFILE_DIR/airootfs"
if [[ -d "$AIROOTFS" ]]; then
    WW=$(find "$AIROOTFS" -type f -perm /o+w 2>/dev/null | head -n 20)
    if [[ -n "$WW" ]]; then
        err "World-writable files found:\n$WW"
    else
        ok "No world-writable files in airootfs"
    fi
else
    warn "airootfs/ directory not found (skipping permission check)"
fi

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------
echo
if [[ $FAIL -eq 0 ]]; then
    log "All checks passed. Profile is ready for mkarchiso."
    exit 0
else
    log "One or more checks FAILED. Fix the issues above before building."
    exit 1
fi
