//! Pack discovery and runtime [`CompiledCatalog`] loading for `mechtools`.

use std::{
    env,
    path::{Path, PathBuf},
    process::Command,
    sync::Arc,
};

use mechcore_document::CompiledCatalog;

#[cfg(not(test))]
fn find_pack_ancestor(start: &Path) -> Option<PathBuf> {
    let mut cur = start;
    loop {
        let candidate = cur.join("packs/mechabellum");
        if candidate.join("pack.json").is_file() {
            return Some(candidate);
        }
        cur = cur.parent()?;
    }
}

/// Resolves the `packs/mechabellum` directory via `MECHCORE_PACK`,
/// `MECHTOOLS_DATA_ROOT` / `MECHCORE_DATA_ROOT`, ancestor discovery from CWD,
/// `~/.config/mechtools/config.toml` (`mechpacks_repo`), or executable path.
#[must_use]
pub(crate) fn resolve_pack_dir() -> PathBuf {
    #[cfg(test)]
    {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/test-pack")
    }
    #[cfg(not(test))]
    {
        if let Some(path) = env::var_os("MECHCORE_PACK").filter(|v| !v.is_empty()) {
            return PathBuf::from(path);
        }
        for var in ["MECHTOOLS_DATA_ROOT", "MECHCORE_DATA_ROOT"] {
            if let Some(root) = env::var_os(var).filter(|v| !v.is_empty()) {
                return PathBuf::from(root).join("packs/mechabellum");
            }
        }
        if let Ok(cwd) = env::current_dir()
            && let Some(found) = find_pack_ancestor(&cwd)
        {
            return found;
        }
        if let Some(repo) = crate::config::load().mechpacks_repo {
            let candidate = repo.join("packs/mechabellum");
            if candidate.join("pack.json").is_file() {
                return candidate;
            }
        }
        if let Ok(exe) = env::current_exe()
            && let Some(parent) = exe.parent()
            && let Some(found) = find_pack_ancestor(parent)
        {
            return found;
        }
        PathBuf::from("packs/mechabellum")
    }
}

/// Loads and compiles the active Mechabellum `ModPack` from disk.
///
/// # Errors
///
/// Returns an error if the pack cannot be found, read, or validated.
pub(crate) fn load_catalog() -> Result<Arc<CompiledCatalog>, String> {
    CompiledCatalog::load_pack(resolve_pack_dir()).map(Arc::new)
}

/// Returns the `game_build` string from the active `ModPack` manifest/data.
///
/// # Errors
///
/// Returns an error if the pack cannot be loaded.
pub(crate) fn pack_game_build() -> Result<String, String> {
    load_catalog().map(|catalog| catalog.build.clone())
}

/// Attaches `MECHCORE_PACK` to a `mechcore` subprocess command.
pub(crate) fn apply_pack_env(cmd: &mut Command) {
    cmd.env("MECHCORE_PACK", resolve_pack_dir());
}

/// Loads the self-contained synthetic test pack bundled under
/// `crates/mechtools/tests/fixtures/test-pack` for unit tests.
#[cfg(test)]
pub(crate) fn test_catalog() -> Arc<CompiledCatalog> {
    let dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/test-pack");
    Arc::new(CompiledCatalog::load_pack(dir).expect("bundled synthetic test-pack loads"))
}
