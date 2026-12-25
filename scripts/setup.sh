#!/usr/bin/env bash
set -euo pipefail

TOOLS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_BIN="${HOME}/.local/bin"
SHARE_BIN="${HOME}/.local/share/mechtools/bin"

if [[ "$(uname -s)" == "Darwin" ]]; then
  DEFAULT_CACHE_BASE="${HOME}/Library/Caches/mechtools"
else
  DEFAULT_CACHE_BASE="${XDG_CACHE_HOME:-${HOME}/.cache}/mechtools"
fi

SKILLS_ONLY=0
FROM_SOURCE=0
UNLINK=0
RELEASE_TAG=""
EXTRAS=""
OPT_MECHCORE=""
OPT_MECHPACKS=""
OPT_MECHBENCH=""
OPT_WORK_ROOT=""

usage() {
  cat <<'EOF'
usage: scripts/setup.sh [options]

Bootstrap mechtools on a new machine:
  1. Register Agent integrations (Antigravity plugin + Codex / T3 Code skills)
  2. Install editable `mct` CLI into `~/.local/bin/mct` via `uv tool`
  3. Install internal native backend (`mechtools` + `libmechcore_adapter.dylib`)
     into `~/.local/share/mechtools/bin/` (from private Release or --from-source)
  4. Write `~/.config/mechtools/config.toml` and run `mct doctor`

Options:
  --skills-only          Skip Rust binary installation (useful on Linux / read-only machines)
  --from-source          Compile Rust binaries locally (uses cache CARGO_TARGET_DIR)
  --release TAG          Download a specific `tools-v*` GitHub Release tarball
  --extras LIST          Optional Python extras for `mct` (e.g. assets,font,render)
  --mechcore PATH        Override mechcore_repo in config.toml
  --mechpacks PATH       Override mechpacks_repo in config.toml
  --mechbench PATH       Override mechbench_repo in config.toml
  --work-root PATH       Override work_root in config.toml
  --unlink               Remove symlinks created by setup.sh and exit
  -h, --help             Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skills-only) SKILLS_ONLY=1; shift ;;
    --from-source) FROM_SOURCE=1; shift ;;
    --unlink) UNLINK=1; shift ;;
    --release) RELEASE_TAG="$2"; shift 2 ;;
    --extras) EXTRAS="$2"; shift 2 ;;
    --mechcore) OPT_MECHCORE="$2"; shift 2 ;;
    --mechpacks) OPT_MECHPACKS="$2"; shift 2 ;;
    --mechbench) OPT_MECHBENCH="$2"; shift 2 ;;
    --work-root) OPT_WORK_ROOT="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown option $1" >&2; usage >&2; exit 2 ;;
  esac
done

remove_if_owned() {
  local link="$1"
  if [[ -L "$link" ]]; then
    local target
    target="$(readlink "$link")"
    if [[ "$target" == "${TOOLS_ROOT}"* || "$target" == "${SHARE_BIN}"* || "$target" == "${DEFAULT_CACHE_BASE}"* ]]; then
      rm -f "$link"
      echo "unlinked $link"
    fi
  fi
}

if [[ "$UNLINK" -eq 1 ]]; then
  remove_if_owned "${HOME}/.gemini/config/plugins/mechtools"
  for sdir in "${TOOLS_ROOT}"/skills/*; do
    [[ -f "${sdir}/SKILL.md" ]] || continue
    sname="$(basename "$sdir")"
    remove_if_owned "${HOME}/.agents/skills/${sname}"
    remove_if_owned "${HOME}/.codex/skills/${sname}"
  done
  remove_if_owned "${LOCAL_BIN}/mechtools"
  remove_if_owned "${LOCAL_BIN}/libmechcore_adapter.dylib"
  remove_if_owned "${SHARE_BIN}/mechtools"
  remove_if_owned "${SHARE_BIN}/libmechcore_adapter.dylib"
  echo "Done unlinking mechtools."
  exit 0
fi

# 1. Link Agent plugin & cross-harness skills (Antigravity + Codex + T3 Code)
mkdir -p "${HOME}/.gemini/config/plugins" "${HOME}/.agents/skills"
ln -sfn "${TOOLS_ROOT}" "${HOME}/.gemini/config/plugins/mechtools"
echo "linked Antigravity plugin -> ${HOME}/.gemini/config/plugins/mechtools"

for sdir in "${TOOLS_ROOT}"/skills/*; do
  [[ -f "${sdir}/SKILL.md" ]] || continue
  sname="$(basename "$sdir")"
  ln -sfn "${sdir}" "${HOME}/.agents/skills/${sname}"
  if [[ -d "${HOME}/.codex" ]]; then
    mkdir -p "${HOME}/.codex/skills"
    ln -sfn "${sdir}" "${HOME}/.codex/skills/${sname}"
  fi
done
echo "linked Codex / T3 Code skills -> ${HOME}/.agents/skills/"

# 2. Install editable `mct` CLI into ~/.local/bin
if command -v uv >/dev/null 2>&1; then
  pkg="${TOOLS_ROOT}"
  if [[ -n "$EXTRAS" ]]; then
    pkg="${TOOLS_ROOT}[${EXTRAS}]"
  fi
  uv tool install --editable --force "${pkg}"
else
  echo "warning: uv not found; install uv or run via PYTHONPATH=${TOOLS_ROOT}/python python3 -m mct.cli" >&2
fi

# 3. Install internal native backend (`mechtools` + `libmechcore_adapter.dylib`) into ~/.local/share/mechtools/bin
# Remove any legacy ~/.local/bin/mechtools symlink so `mct` is the sole user-facing CLI in PATH.
remove_if_owned "${LOCAL_BIN}/mechtools"
remove_if_owned "${LOCAL_BIN}/libmechcore_adapter.dylib"

if [[ "$SKILLS_ONLY" -eq 0 ]]; then
  mkdir -p "${SHARE_BIN}"
  installed_bin=0

  if [[ "$FROM_SOURCE" -eq 0 && "$(uname -s)" == "Darwin" && "$(uname -m)" == "arm64" ]] && command -v gh >/dev/null 2>&1; then
    tag="${RELEASE_TAG}"
    if [[ -z "$tag" ]]; then
      tag="$(gh release list --repo qbisi/mechtools --limit 20 --json tagName --jq '[.[] | select(.tagName | startswith("tools-v"))][0].tagName // ""' 2>/dev/null || true)"
    fi
    if [[ -n "$tag" ]]; then
      tmp_dl="$(mktemp -d)"
      if gh release download "$tag" --repo qbisi/mechtools --pattern "mechtools-macos-arm64.tar.gz" --dir "$tmp_dl" 2>/dev/null; then
        rm -f "${SHARE_BIN}/mechtools" "${SHARE_BIN}/libmechcore_adapter.dylib"
        tar -xzf "${tmp_dl}/mechtools-macos-arm64.tar.gz" -C "${SHARE_BIN}"
        echo "installed prebuilt ${tag} -> ${SHARE_BIN}/mechtools"
        installed_bin=1
      fi
      rm -rf "$tmp_dl"
    fi
  fi

  if [[ "$installed_bin" -eq 0 ]]; then
    if [[ "$(uname -s)" != "Darwin" ]]; then
      echo "note: skipping macOS adapter/CLI build on $(uname -s); re-run with --skills-only to silence."
    elif command -v cargo >/dev/null 2>&1; then
      target_dir="${CARGO_TARGET_DIR:-${DEFAULT_CACHE_BASE}/target}"
      echo "building native backend + libmechcore_adapter.dylib (CARGO_TARGET_DIR=${target_dir})..."
      (cd "${TOOLS_ROOT}" && CARGO_TARGET_DIR="${target_dir}" cargo build --release)
      ln -sfn "${target_dir}/release/mechtools" "${SHARE_BIN}/mechtools"
      ln -sfn "${target_dir}/release/libmechcore_adapter.dylib" "${SHARE_BIN}/libmechcore_adapter.dylib"
      echo "linked source build -> ${SHARE_BIN}/mechtools"
    else
      echo "warning: neither prebuilt release nor cargo available; skipping Rust backend install." >&2
    fi
  fi
fi

pick_python() {
  local cand
  if command -v uv >/dev/null 2>&1; then
    cand="$(uv tool dir)/mechtools/bin/python"
    if [[ -x "$cand" ]]; then
      printf '%s\n' "$cand"
      return 0
    fi
    cand="$(uv python find '>=3.11' 2>/dev/null || true)"
    if [[ -n "$cand" && -x "$cand" ]]; then
      printf '%s\n' "$cand"
      return 0
    fi
  fi
  for cand in python3 python3.14 python3.13 python3.12 python3.11; do
    if command -v "$cand" >/dev/null 2>&1 \
      && "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      command -v "$cand"
      return 0
    fi
  done
  return 1
}

# 4. Generate or update ~/.config/mechtools/config.toml
if ! PYTHON_BIN="$(pick_python)"; then
  echo "error: Python >= 3.11 (or uv) is required to configure mechtools" >&2
  exit 1
fi

PYTHONPATH="${TOOLS_ROOT}/python" "$PYTHON_BIN" - "$TOOLS_ROOT" "$DEFAULT_CACHE_BASE" "$OPT_MECHCORE" "$OPT_MECHPACKS" "$OPT_MECHBENCH" "$OPT_WORK_ROOT" <<'PY'
from pathlib import Path
import sys

from mct import config

tools_root = Path(sys.argv[1])
cache_base = Path(sys.argv[2])
opt_mechcore, opt_mechpacks, opt_mechbench, opt_work = sys.argv[3:7]

existing = config.load_config()
home = Path.home()

def pick(override: str, current: Path | None, *fallbacks: Path) -> Path | None:
    if override:
        return Path(override).expanduser().resolve()
    if current is not None:
        return current
    for cand in fallbacks:
        if cand.exists():
            return cand.resolve()
    return None

mechcore_repo = pick(opt_mechcore, existing.mechcore_repo, home / "mechcore")
mechpacks_repo = pick(opt_mechpacks, existing.mechpacks_repo, home / "mechpacks", home / "mechcore")
mechbench_repo = pick(
    opt_mechbench,
    existing.mechbench_repo,
    home / "mechbench",
    home / "mechcore" / "apps" / "mechbench",
)
work_root = pick(opt_work, existing.work_root, home / "mechcore" / "work")
if work_root is None:
    work_root = cache_base / "work"

cargo_target_dir = existing.cargo_target_dir or (cache_base / "target")

cfg = config.Config(
    mechcore_repo=mechcore_repo,
    mechpacks_repo=mechpacks_repo,
    mechbench_repo=mechbench_repo,
    work_root=work_root,
    game_app=existing.game_app,
    cargo_target_dir=cargo_target_dir,
)
saved = config.save_config(cfg)
print(f"wrote config -> {saved}")
PY

echo ""
echo "Running mct doctor..."
PYTHONPATH="${TOOLS_ROOT}/python" "$PYTHON_BIN" -m mct.cli doctor || true
