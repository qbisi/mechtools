#!/usr/bin/env bash
set -euo pipefail

# Build and publish prebuilt macOS arm64 mechtools binaries locally via `gh`.
# Used instead of GitHub-hosted macOS runners for fast, reliable releases.

if [[ $# -ne 1 || "$1" != tools-v* ]]; then
  echo "usage: scripts/release.sh tools-v<semver>" >&2
  exit 2
fi

if [[ "$(uname -s)" != "Darwin" || "$(uname -m)" != "arm64" ]]; then
  echo "error: scripts/release.sh must run on macOS arm64" >&2
  exit 1
fi

TAG="$1"
TOOLS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${CARGO_TARGET_DIR:-${HOME}/Library/Caches/mechtools/target}"
DIST_DIR="$(mktemp -d)"
trap 'rm -rf "${DIST_DIR}"' EXIT

(
  cd "${TOOLS_ROOT}"
  CARGO_TARGET_DIR="${TARGET_DIR}" cargo build --release
)

mkdir -p "${DIST_DIR}/stage"
cp "${TARGET_DIR}/release/mechtools" "${DIST_DIR}/stage/mechtools"
cp "${TARGET_DIR}/release/libmechcore_adapter.dylib" "${DIST_DIR}/stage/libmechcore_adapter.dylib"
tar -czf "${DIST_DIR}/mechtools-macos-arm64.tar.gz" -C "${DIST_DIR}/stage" mechtools libmechcore_adapter.dylib
(
  cd "${DIST_DIR}"
  shasum -a 256 mechtools-macos-arm64.tar.gz > SHA256SUMS
)

cat "${DIST_DIR}/SHA256SUMS"
REV="$(tr -d '[:space:]' < "${TOOLS_ROOT}/MECHCORE_REV")"

if gh release view "${TAG}" --repo qbisi/mechtools >/dev/null 2>&1; then
  gh release upload "${TAG}" "${DIST_DIR}/mechtools-macos-arm64.tar.gz" "${DIST_DIR}/SHA256SUMS" --repo qbisi/mechtools --clobber
else
  gh release create "${TAG}" "${DIST_DIR}/mechtools-macos-arm64.tar.gz" "${DIST_DIR}/SHA256SUMS" \
    --repo qbisi/mechtools \
    --title "${TAG}" \
    --notes "Prebuilt macOS arm64 mechtools CLI and libmechcore_adapter.dylib (mechcore rev ${REV})."
fi
