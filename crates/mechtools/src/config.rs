//! Machine-local configuration reader for `~/.config/mechtools/config.toml`.
//!
//! Environment variables and explicit CLI flags always take precedence over
//! values read from this file.

use std::{
    env, fs,
    path::{Path, PathBuf},
};

/// Optional machine-local paths populated by `scripts/setup.sh`.
#[derive(Debug, Default, PartialEq, Eq)]
pub(crate) struct Config {
    pub(crate) mechcore_repo: Option<PathBuf>,
    pub(crate) mechpacks_repo: Option<PathBuf>,
    pub(crate) mechbench_repo: Option<PathBuf>,
    pub(crate) work_root: Option<PathBuf>,
    pub(crate) game_app: Option<PathBuf>,
}

/// Default location of the machine-local config file.
#[must_use]
pub(crate) fn config_path() -> Option<PathBuf> {
    if let Some(explicit) = env::var_os("MECHTOOLS_CONFIG").filter(|v| !v.is_empty()) {
        return Some(expand_home(&PathBuf::from(explicit)));
    }
    if let Some(xdg) = env::var_os("XDG_CONFIG_HOME").filter(|v| !v.is_empty()) {
        return Some(PathBuf::from(xdg).join("mechtools/config.toml"));
    }
    env::var_os("HOME").map(|home| PathBuf::from(home).join(".config/mechtools/config.toml"))
}

/// Loads `~/.config/mechtools/config.toml` if present; missing or unreadable
/// files yield an empty default config.
#[must_use]
pub(crate) fn load() -> Config {
    let Some(path) = config_path() else {
        return Config::default();
    };
    let Ok(text) = fs::read_to_string(path) else {
        return Config::default();
    };
    parse(&text)
}

fn expand_home(path: &Path) -> PathBuf {
    let Some(text) = path.to_str() else {
        return path.to_path_buf();
    };
    if let Some(rest) = text.strip_prefix("~/")
        && let Some(home) = env::var_os("HOME")
    {
        return PathBuf::from(home).join(rest);
    }
    path.to_path_buf()
}

fn unquote_toml_string(raw: &str) -> Option<String> {
    let trimmed = raw.trim();
    if let Some(inner) = trimmed
        .strip_prefix('\'')
        .and_then(|s| s.strip_suffix('\''))
    {
        return Some(inner.to_owned());
    }
    let inner = trimmed.strip_prefix('"')?.strip_suffix('"')?;
    let mut out = String::with_capacity(inner.len());
    let mut chars = inner.chars();
    while let Some(ch) = chars.next() {
        if ch == '\\' {
            match chars.next()? {
                '\\' => out.push('\\'),
                '"' => out.push('"'),
                'n' => out.push('\n'),
                't' => out.push('\t'),
                other => {
                    out.push('\\');
                    out.push(other);
                }
            }
        } else {
            out.push(ch);
        }
    }
    Some(out)
}

fn strip_inline_comment(value: &str) -> &str {
    let mut in_double = false;
    let mut in_single = false;
    let mut escaped = false;
    for (idx, ch) in value.char_indices() {
        if escaped {
            escaped = false;
            continue;
        }
        match ch {
            '\\' if in_double => escaped = true,
            '"' if !in_single => in_double = !in_double,
            '\'' if !in_double => in_single = !in_single,
            '#' if !in_double && !in_single => return &value[..idx],
            _ => {}
        }
    }
    value
}

pub(crate) fn parse(text: &str) -> Config {
    let mut cfg = Config::default();
    for raw_line in text.lines() {
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('#') || line.starts_with('[') {
            continue;
        }
        let Some((key, raw_val)) = line.split_once('=') else {
            continue;
        };
        let Some(val) = unquote_toml_string(strip_inline_comment(raw_val)) else {
            continue;
        };
        if val.is_empty() {
            continue;
        }
        let path = expand_home(Path::new(&val));
        match key.trim() {
            "mechcore_repo" => cfg.mechcore_repo = Some(path),
            "mechpacks_repo" => cfg.mechpacks_repo = Some(path),
            "mechbench_repo" => cfg.mechbench_repo = Some(path),
            "work_root" => cfg.work_root = Some(path),
            "game_app" => cfg.game_app = Some(path),
            _ => {}
        }
    }
    cfg
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_flat_toml_strings_and_ignores_comments() {
        let cfg = parse(
            r#"
# machine-local paths
mechcore_repo = "/opt/mechcore"
mechpacks_repo = '/opt/mechpacks' # inline comment
work_root = "/var/cache/mechtools/work"
ignored_key = "value"
"#,
        );
        assert_eq!(cfg.mechcore_repo, Some(PathBuf::from("/opt/mechcore")));
        assert_eq!(cfg.mechpacks_repo, Some(PathBuf::from("/opt/mechpacks")));
        assert_eq!(
            cfg.work_root,
            Some(PathBuf::from("/var/cache/mechtools/work"))
        );
        assert_eq!(cfg.mechbench_repo, None);
        assert_eq!(cfg.game_app, None);
    }
}
