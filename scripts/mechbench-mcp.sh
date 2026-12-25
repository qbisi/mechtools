#!/usr/bin/env bash
set -euo pipefail

# Antigravity MCP App launcher for `mechbench mcp`.
# Resolves `mechbench` and `mechcore` from env vars, `~/.config/mechtools/config.toml`
# (picking the most recently built local debug/release binary), or PATH.

CONFIG_FILE="${MECHTOOLS_CONFIG:-${HOME}/.config/mechtools/config.toml}"

read_toml_str() {
  local key="$1"
  [[ -f "$CONFIG_FILE" ]] || return 0
  awk -F'=' -v k="$key" '
    $1 ~ "^[[:space:]]*" k "[[:space:]]*$" {
      val = $2
      sub(/^[[:space:]]*"/, "", val)
      sub(/"[[:space:]]*(#.*)?$/, "", val)
      print val
      exit
    }
  ' "$CONFIG_FILE"
}

pick_newest_bin() {
  local a="$1"
  local b="$2"
  if [[ -x "$a" && -x "$b" ]]; then
    if [[ "$a" -nt "$b" ]]; then
      printf '%s\n' "$a"
    else
      printf '%s\n' "$b"
    fi
  elif [[ -x "$a" ]]; then
    printf '%s\n' "$a"
  elif [[ -x "$b" ]]; then
    printf '%s\n' "$b"
  fi
}

MECHCORE_REPO="$(read_toml_str mechcore_repo)"
MECHBENCH_REPO="$(read_toml_str mechbench_repo)"
WORK_ROOT="$(read_toml_str work_root)"

if [[ -z "$MECHBENCH_REPO" && -n "$MECHCORE_REPO" && -d "${MECHCORE_REPO}/apps/mechbench" ]]; then
  MECHBENCH_REPO="${MECHCORE_REPO}/apps/mechbench"
fi

# Resolve `mechbench` binary
MECHBENCH="${MECHBENCH_BIN:-}"
if [[ -z "$MECHBENCH" && -n "$MECHBENCH_REPO" ]]; then
  MECHBENCH="$(pick_newest_bin "${MECHBENCH_REPO}/target/release/mechbench" "${MECHBENCH_REPO}/target/debug/mechbench")"
fi
if [[ -z "$MECHBENCH" && -x "${HOME}/.local/bin/mechbench" ]]; then
  MECHBENCH="${HOME}/.local/bin/mechbench"
fi
if [[ -z "$MECHBENCH" ]]; then
  MECHBENCH="$(command -v mechbench || true)"
fi
if [[ -z "$MECHBENCH" || ! -x "$MECHBENCH" ]]; then
  echo "mechbench-mcp: mechbench binary not found; build apps/mechbench or set MECHBENCH_BIN" >&2
  exit 1
fi

# Resolve `mechcore` binary (prefer release build or Nix profile; never debug)
MECHCORE="${MECHCORE_BIN:-}"
if [[ -z "$MECHCORE" && -n "$MECHCORE_REPO" && -x "${MECHCORE_REPO}/target/release/mechcore" ]]; then
  MECHCORE="${MECHCORE_REPO}/target/release/mechcore"
fi
if [[ -z "$MECHCORE" && -x "${HOME}/.nix-profile/bin/mechcore" ]]; then
  MECHCORE="${HOME}/.nix-profile/bin/mechcore"
fi
if [[ -z "$MECHCORE" && -x "${HOME}/.local/bin/mechcore" ]]; then
  MECHCORE="${HOME}/.local/bin/mechcore"
fi

ARGS=("mcp")
if [[ -n "$MECHCORE" && -x "$MECHCORE" ]]; then
  ARGS+=("--mechcore" "$MECHCORE")
fi
if [[ -n "$MECHCORE_REPO" && -d "${MECHCORE_REPO}/tests" ]]; then
  ARGS+=("--library" "tests=${MECHCORE_REPO}/tests")
fi
if [[ -n "$WORK_ROOT" && -d "${WORK_ROOT}/replay" ]]; then
  ARGS+=("--library" "replay=${WORK_ROOT}/replay")
fi

exec "$MECHBENCH" "${ARGS[@]}" "$@"
