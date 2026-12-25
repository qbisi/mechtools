"""Bundle locally extracted offline player assets into an Asset-only Overlay `.mpack`.

    mct pack overlay --out work/scratch/mechabellum-assets.mpack
    mct pack overlay --assets-dir <dir> --out <file>.mpack [--id mechabellum-assets] [--version V]

Copyrighted client artwork, icons, fonts, and models must NEVER be committed to
`mechpacks`. This command packages local outputs into a valid `kind: "overlay"`
ModPack archive via `mechcore pack bundle` so users can install it locally with
`mechcore pack add <file>.mpack` without altering the rule pack's `blake3`
fingerprint.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from .. import env


def build_asset_overlay(
    *,
    assets_dir: Path,
    out_file: Path,
    pack_id: str = "mechabellum-assets",
    extends: str = "mechabellum",
    version: str | None = None,
    mechcore_binary: Path | None = None,
) -> Path:
    if not assets_dir.is_dir():
        raise FileNotFoundError(f"assets directory not found: {assets_dir}")
    ver = version or env.game_version()
    binary = env.mechcore_bin(mechcore_binary)
    if not binary.is_file():
        raise FileNotFoundError(f"mechcore binary not found at {binary}; set MECHCORE_BIN or build mechcore")

    out_file = out_file.expanduser().resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="mct-overlay-") as tmp:
        stage = Path(tmp) / pack_id
        stage.mkdir()
        manifest = {
            "schema_version": 1,
            "kind": "overlay",
            "id": pack_id,
            "version": ver,
            "name": {
                "en": f"{extends} Local Assets",
                "zh": f"{extends} 本地资产包",
            },
            "extends": extends,
            "assets_manifest": "assets/manifest.json",
            "capabilities": ["builtin_v1"],
        }
        (stage / "pack.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        shutil.copytree(assets_dir, stage / "assets")
        assets_manifest = stage / "assets" / "manifest.json"
        if not assets_manifest.is_file():
            assets_manifest.write_text(json.dumps({"schema_version": 1}, indent=2) + "\n", encoding="utf-8")
        result = subprocess.run(
            [str(binary), "pack", "bundle", str(stage), "-o", str(out_file)],
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"mechcore pack bundle failed with exit code {result.returncode}")
    return out_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mct pack overlay", description=__doc__)
    parser.add_argument(
        "--assets-dir",
        type=Path,
        default=None,
        help="local extracted assets directory (defaults to default_player_out())",
    )
    parser.add_argument("--out", type=Path, required=True, help="destination .mpack path")
    parser.add_argument("--id", default="mechabellum-assets", help="overlay pack id (default: mechabellum-assets)")
    parser.add_argument("--extends", default="mechabellum", help="base pack id (default: mechabellum)")
    parser.add_argument("--version", default=None, help="overlay version (defaults to active GAME_VERSION)")
    parser.add_argument("--mechcore", type=Path, default=None, help="explicit path to mechcore binary")
    args = parser.parse_args(argv)

    assets_dir = args.assets_dir or env.default_player_out()
    try:
        out = build_asset_overlay(
            assets_dir=assets_dir,
            out_file=args.out,
            pack_id=args.id,
            extends=args.extends,
            version=args.version,
            mechcore_binary=args.mechcore,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote asset overlay: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
