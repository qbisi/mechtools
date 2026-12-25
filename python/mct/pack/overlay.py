"""Bundle Mechabellum hand-authored visual sources and locally extracted client
assets into an Asset-only Overlay `.mpack`.

    mct pack overlay
    mct pack overlay --out work/player/mechabellum-assets.mpack --install
    mct pack overlay --assets-dir <extracted-dir> --static-dir <src-dir> --out <file>.mpack

Copyrighted client artwork, icons, fonts, and models must NEVER be committed to
`mechpacks` or `mechcore`. This command merges:
  1. Hand-authored Mechabellum visual sources (`mechtools/assets/mechabellum/`:
     `visuals.json`, `unit-codex.json`, `sprites-mechabellum.js`, `models/*.js`), and
  2. Locally extracted client assets (`<work_root>/player/<GAME_VERSION>/`:
     `unit-panels.json`, `arsenal.json`, `tower-cards.json`, `officers.json`,
     `hud-font.css`, `sandworm-motion.js`, `model-sizes.js`, `skill-icons.js`)

into a valid `kind: "overlay"` ModPack archive via `mechcore pack bundle`, so
`mechbench` loads all Mechabellum visuals dynamically through `mechcore rpc`
without altering the rule pack's `blake3` fingerprint.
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

# Canonical logical keys in `assets/manifest.json` -> relative path inside `assets/`.
STATIC_FILES: tuple[tuple[str, str], ...] = (
    ("player.unit_codex", "unit-codex.json"),
    ("player.sprites_pack", "sprites-mechabellum.js"),
    ("player.models.01_12", "models/01-12.js"),
    ("player.models.13_24", "models/13-24.js"),
    ("player.models.worm", "models/worm.js"),
    ("player.models.25_2002", "models/25-2002.js"),
)

EXTRACTED_FILES: tuple[tuple[str, str], ...] = (
    ("player.unit_panels", "unit-panels.json"),
    ("player.arsenal", "arsenal.json"),
    ("player.tower_cards", "tower-cards.json"),
    ("player.officers", "officers.json"),
    ("player.hud_font", "hud-font.css"),
    ("player.sandworm_motion", "sandworm-motion.js"),
    ("player.model_sizes", "model-sizes.js"),
    ("player.skill_icons", "skill-icons.js"),
)


def _copy_if_present(src_root: Path, dst_root: Path, rel_path: str) -> bool:
    src = src_root / rel_path
    if not src.is_file():
        return False
    dst = dst_root / rel_path
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def _validate_hud_coverage(assets_dir: Path, data_dir: Path) -> None:
    """Verify extracted HUD JSON bundles cover every entity in packs/mechabellum/data."""
    if not (data_dir / "meta.json").is_file():
        return

    def load_shard(name: str) -> dict:
        return json.loads((data_dir / name).read_text(encoding="utf-8"))

    def load_hud(name: str) -> dict | None:
        p = assets_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    if (officers := load_hud("officers.json")) is not None:
        cat = load_shard("officers.json")
        expected = {str(entry["id"]) for entry in cat["officers"].values()}
        if set(officers) != expected:
            raise ValueError("officers.json keys differ from active catalog; rerun `mct assets hud`")

    if (towers := load_hud("tower-cards.json")) is not None:
        cat = load_shard("meta.json")
        expected_energy = {str(entry["id"]) for entry in cat["energy_tower_skills"].values()}
        expected_bp = {str(entry["id"]) for entry in cat["blueprints"].values()}
        images = towers.get("images") or {}
        if set(towers.get("energy", {})) != expected_energy or set(towers.get("blueprints", {})) != expected_bp:
            raise ValueError("tower-cards.json keys differ from active catalog; rerun `mct assets hud`")
        referenced = set(towers.get("energy", {}).values()) | set(towers.get("blueprints", {}).values())
        if missing := referenced - images.keys():
            raise ValueError(f"tower-cards.json missing image keys: {sorted(missing)[:5]}")

    if (arsenal := load_hud("arsenal.json")) is not None:
        skills_cat = load_shard("commander_skills.json")
        equip_cat = load_shard("equipments.json")
        expected_skills = {str(entry["id"]) for entry in skills_cat["commander_skills"].values()}
        expected_equip = {str(entry["id"]) for entry in equip_cat["equipments"].values()}
        images = arsenal.get("images") or {}
        if set(arsenal.get("skills", {})) != expected_skills or set(arsenal.get("equipment", {})) != expected_equip:
            raise ValueError("arsenal.json keys differ from active catalog; rerun `mct assets hud`")
        referenced = {row["icon"] for row in (*arsenal.get("skills", {}).values(), *arsenal.get("equipment", {}).values())}
        if missing := referenced - images.keys():
            raise ValueError(f"arsenal.json missing image keys: {sorted(missing)[:5]}")

    if (panels := load_hud("unit-panels.json")) is not None:
        tech_cat = load_shard("technologies.json")
        expected_units = set(tech_cat["technologies"].keys())
        expected_techs = {str(t["id"]) for m in tech_cat["technologies"].values() for t in m.values()}
        images = panels.get("images") or {}
        if set(panels.get("units", {})) != expected_units or set(panels.get("techs", {})) != expected_techs:
            raise ValueError("unit-panels.json keys differ from active catalog; rerun `mct assets hud`")
        referenced = {u["portrait"] for u in panels.get("units", {}).values()} | {t["icon"] for t in panels.get("techs", {}).values()}
        if missing := referenced - images.keys():
            raise ValueError(f"unit-panels.json missing image keys: {sorted(missing)[:5]}")


def build_asset_overlay(
    *,
    assets_dir: Path,
    static_dir: Path | None = None,
    out_file: Path,
    pack_id: str = "mechabellum-assets",
    extends: str = "mechabellum",
    version: str | None = None,
    mechcore_binary: Path | None = None,
    allow_partial: bool = False,
    skip_verify: bool = False,
) -> Path:
    static_root = static_dir or env.mechabellum_assets_src()
    if not static_root.is_dir():
        raise FileNotFoundError(f"hand-authored assets source directory not found: {static_root}")
    if not allow_partial and not assets_dir.is_dir():
        raise FileNotFoundError(
            f"extracted assets directory not found: {assets_dir} "
            "(run `mct assets hud/font/models/sandworm/skill-icons` or pass --allow-partial)"
        )

    ver = version or env.game_version()
    binary = env.mechcore_bin(mechcore_binary)
    if not binary.is_file():
        raise FileNotFoundError(
            f"mechcore binary not found at {binary}; set MECHCORE_BIN or pass --mechcore"
        )

    if not skip_verify and assets_dir.is_dir():
        _validate_hud_coverage(assets_dir, env.data_root() / "packs" / extends / "data")

    out_file = out_file.expanduser().resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="mct-overlay-") as tmp:
        stage = Path(tmp) / pack_id
        stage_assets = stage / "assets"
        stage_assets.mkdir(parents=True)

        files_map: dict[str, str] = {}
        missing_static: list[str] = []
        for logical_key, rel_path in STATIC_FILES:
            if _copy_if_present(static_root, stage_assets, rel_path):
                files_map[logical_key] = rel_path
            else:
                missing_static.append(rel_path)
        if missing_static:
            raise FileNotFoundError(
                f"missing hand-authored asset files in {static_root}: {', '.join(missing_static)}"
            )

        missing_extracted: list[str] = []
        for logical_key, rel_path in EXTRACTED_FILES:
            if assets_dir.is_dir() and _copy_if_present(assets_dir, stage_assets, rel_path):
                files_map[logical_key] = rel_path
            else:
                missing_extracted.append(rel_path)
        if missing_extracted and not allow_partial:
            raise FileNotFoundError(
                f"missing extracted client assets in {assets_dir}: {', '.join(missing_extracted)} "
                "(generate them with `mct assets ...` or pass --allow-partial)"
            )

        visuals_path = static_root / "visuals.json"
        visuals = json.loads(visuals_path.read_text(encoding="utf-8")) if visuals_path.is_file() else {}
        if not isinstance(visuals, dict):
            raise ValueError(f"{visuals_path} must be a JSON object")

        assets_manifest = {
            "schema_version": 1,
            "files": files_map,
            "visuals": visuals,
        }
        (stage_assets / "manifest.json").write_text(
            json.dumps(assets_manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        pack_manifest = {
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
        (stage / "pack.json").write_text(
            json.dumps(pack_manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        result = subprocess.run(
            [str(binary), "pack", "bundle", str(stage), "-o", str(out_file), "--force"],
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
        help="local extracted client assets directory (defaults to <work_root>/player/<GAME_VERSION>)",
    )
    parser.add_argument(
        "--static-dir",
        type=Path,
        default=None,
        help="hand-authored visual sources directory (defaults to mechtools/assets/mechabellum)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="destination .mpack path (defaults to <work_root>/player/<GAME_VERSION>/<id>.mpack)",
    )
    parser.add_argument("--id", default="mechabellum-assets", help="overlay pack id (default: mechabellum-assets)")
    parser.add_argument("--extends", default="mechabellum", help="base pack id (default: mechabellum)")
    parser.add_argument("--version", default=None, help="overlay version (defaults to active GAME_VERSION)")
    parser.add_argument("--mechcore", type=Path, default=None, help="explicit path to mechcore binary")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="bundle available files even if client-extracted assets are missing",
    )
    parser.add_argument(
        "--skip-verify",
        action="store_true",
        help="skip HUD catalog-coverage validation before bundling",
    )
    parser.add_argument(
        "--install",
        action="store_true",
        help="install the generated .mpack into the local Pack Store via `mechcore pack add`",
    )
    args = parser.parse_args(argv)

    ver = args.version or env.game_version()
    assets_dir = args.assets_dir or env.default_player_out(build=ver)
    out_file = args.out or (assets_dir / f"{args.id}.mpack")
    try:
        out = build_asset_overlay(
            assets_dir=assets_dir,
            static_dir=args.static_dir,
            out_file=out_file,
            pack_id=args.id,
            extends=args.extends,
            version=ver,
            mechcore_binary=args.mechcore,
            allow_partial=args.allow_partial,
            skip_verify=args.skip_verify,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote asset overlay: {out}")

    if args.install:
        binary = env.mechcore_bin(args.mechcore)
        res = subprocess.run([str(binary), "pack", "add", str(out)], check=False)
        if res.returncode != 0:
            print(f"error: mechcore pack add failed with exit code {res.returncode}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
