//! The `game` namespace: the running game process.
//!
//! As described in `mechcore-tools/docs/session.md`, `start` leaves a game
//! running, `watch` and `tournament` start an online game when needed, and
//! `status` and `stop` attach to a running game.

use std::{path::PathBuf, sync::Arc};

use mechcore_protocol::TournamentArguments;
use serde_json::Value;

use crate::acquire::{Launch, Mode, Ownership};
use crate::cli::{Args, Failure, Outcome, Verdict};
use crate::session::Session;

/// The verbs that act on a game.
const OPERATIONS: &[&str] = &["status", "start", "stop", "watch", "tournament"];

fn game_help(program: &str) -> String {
    format!(
        "\
usage: {program} game <verb> [options]

Drive the running Mechabellum game process via the in-process Adapter.

Verbs:
  start       Start or reuse a game and leave it at the main menu
  status      Print current game status and shared queue snapshot
  stop        Stop the running game (or active match with --match)
  watch       Capture a live standard 1v1 spectator partial replay
  tournament  Query or download server tournament replays (list|page|download)

Run `{program} game <verb> --help` for verb options.
"
    )
}

fn verb_help(program: &str, verb: &str) -> Option<String> {
    let text = match verb {
        "start" => format!(
            "\
usage: {program} game start [--gui] [--online] [--level <0-4>]

Start or reuse a Mechabellum game and leave it at the main menu.

Options:
  --gui           Launch with a visible window (default: headless)
  --online        Allow network access (default: offline sandbox)
  --level <0-4>   Queue priority level
  -h, --help      Show this help message and exit
"
        ),
        "status" => format!(
            "\
usage: {program} game status [--level <0-4>]

Print the running game's status alongside the shared queue snapshot.

Options:
  --level <0-4>   Queue priority level
  -h, --help      Show this help message and exit
"
        ),
        "stop" => format!(
            "\
usage: {program} game stop [--match] [--level <0-4>]

Stop the running game, or exit the active replay/spectated match.

Options:
  --match         Exit only the active replay or spectated match
  --level <0-4>   Queue priority level
  -h, --help      Show this help message and exit
"
        ),
        "watch" => format!(
            "\
usage: {program} game watch [--output-dir <dir>] [--wait-for-scene-seconds <n>]
                            [--entry-timeout-seconds <n>] [--level <0-4>]

Capture one live standard 1v1 partial native replay (starts an online game if needed).

Options:
  --output-dir <dir>              Output directory for BattleID-rN.grbr (default: work/watch)
  --wait-for-scene-seconds <n>    Wait budget for battle scene entry
  --entry-timeout-seconds <n>     Timeout for entering a spectator room
  --level <0-4>                   Queue priority level
  -h, --help                      Show this help message and exit
"
        ),
        "tournament" => format!(
            "\
usage: {program} game tournament <list|page|download> [options] [--level <0-4>]

Query or download server tournament replays (starts an online game if needed).

Actions:
  list       List retained tournaments and replay server base URLs
  page       Read one subdivision ranking page (--match-id, --sub-id, --page)
  download   Download one native server replay (--replay-path, --output)

Run `{program} game tournament <action> --help` for action options.
"
        ),
        _ => return None,
    };
    Some(text)
}

fn tournament_action_help(program: &str, action: &str) -> Option<String> {
    let text = match action {
        "list" => format!(
            "\
usage: {program} game tournament list [--level <0-4>]

Print the retained tournament list and replay server base URLs.

Options:
  --level <0-4>   Queue priority level
  -h, --help      Show this help message and exit
"
        ),
        "page" => format!(
            "\
usage: {program} game tournament page --match-id <n> --sub-id <n> --page <n> [--level <0-4>]

Read one subdivision ranking page.

Options:
  --match-id <n>  Positive tournament ID (required)
  --sub-id <n>    Nonnegative subdivision ID (required)
  --page <n>      Positive page number (required)
  --level <0-4>   Queue priority level
  -h, --help      Show this help message and exit
"
        ),
        "download" => format!(
            "\
usage: {program} game tournament download --replay-path <ver/id.rep> --output <file.grbr> [--level <0-4>]

Download and export one native server replay.

Options:
  --replay-path <ver/id.rep>  Server replay path (required)
  --output <file.grbr>        Destination .grbr file (required)
  --level <0-4>               Queue priority level
  -h, --help                  Show this help message and exit
"
        ),
        _ => return None,
    };
    Some(text)
}

/// One operation, acquired for the length of the command.
///
/// # Errors
///
/// Returns a usage failure for a verb this namespace does not hold or an
/// acquisition it cannot make, an unavailable failure when no game answers,
/// and whatever the operation refuses.
pub(crate) fn run(mut arguments: Args) -> Outcome {
    let program = crate::cli::program();
    if arguments.is_empty() || matches!(arguments.peek(), Some("-h" | "--help")) {
        print!("{}", game_help(&program));
        return Ok(Verdict::Yes);
    }
    let mut verb = arguments.operand("a verb: status, start, stop, watch, tournament")?;
    if verb == "help" {
        let Some(next) = arguments.take_first() else {
            print!("{}", game_help(&program));
            return Ok(Verdict::Yes);
        };
        arguments.push_back("--help".to_owned());
        verb = next;
    }
    one(&verb, arguments).map_err(|failure| failure.at(format!("game.{verb}")))
}

/// One operation, once the verb is known.
fn one(verb: &str, mut arguments: Args) -> Outcome {
    let program = crate::cli::program();
    if verb == "tournament" {
        return run_tournament(&program, arguments);
    }
    if arguments.wants_help() {
        if let Some(help) = verb_help(&program, verb) {
            print!("{help}");
            return Ok(Verdict::Yes);
        }
        return Err(Failure::usage(format!(
            "game has no verb {verb:?}; it has {}",
            OPERATIONS.join(", ")
        )));
    }
    if matches!(verb, "attach" | "detach") {
        return Err(Failure::usage(format!(
            "{verb} is not a one-shot command; start a game with `game start`, \
             and name the operation here"
        )));
    }
    let level = crate::acquire::level(&mut arguments)?;
    match verb {
        "start" => {
            let how = Launch::read(&mut arguments)?;
            arguments.finish()?;
            start(how, level)
        }
        "watch" => record_attached(Record::read_watch(arguments)?, false, level),
        "status" | "stop" => {
            if arguments.flag("--launch")? {
                return Err(Failure::usage(
                    "a command joins a game somebody started; start one with `game start`, \
                     and it lingers for 30 s after each client leaves",
                ));
            }
            let match_only = verb == "stop" && arguments.flag("--match")?;
            arguments.finish()?;
            let (_, answer) = with_session(Mode::Attach, level, async |session| match verb {
                "status" => session.refresh_status().await.map_err(Failure::refused),
                "stop" if match_only => session.quit_match().await.map_err(Failure::refused),
                "stop" => session.quit_game().await.map_err(Failure::refused),
                _ => unreachable!("verb matched above"),
            })?;
            println!("{}", answer?);
            Ok(Verdict::Yes)
        }
        _ => Err(Failure::usage(format!(
            "game has no verb {verb:?}; it has {}",
            OPERATIONS.join(", ")
        ))),
    }
}

fn run_tournament(program: &str, mut arguments: Args) -> Outcome {
    if arguments.is_empty() || matches!(arguments.peek(), Some("-h" | "--help")) {
        if let Some(help) = verb_help(program, "tournament") {
            print!("{help}");
        }
        return Ok(Verdict::Yes);
    }
    if arguments.peek() == Some("help") {
        let _ = arguments.take_first();
        let Some(action) = arguments.take_first() else {
            if let Some(help) = verb_help(program, "tournament") {
                print!("{help}");
            }
            return Ok(Verdict::Yes);
        };
        if let Some(help) = tournament_action_help(program, &action) {
            print!("{help}");
            return Ok(Verdict::Yes);
        }
        return Err(Failure::usage(format!(
            "game tournament has no action {action:?}; it has list, page, download"
        )));
    }
    if arguments.wants_help() {
        let action = arguments.operand("a tournament action: list, page, download")?;
        if let Some(help) = tournament_action_help(program, &action) {
            print!("{help}");
            return Ok(Verdict::Yes);
        }
        return Err(Failure::usage(format!(
            "game tournament has no action {action:?}; it has list, page, download"
        )));
    }
    let level = crate::acquire::level(&mut arguments)?;
    tournament(parse_tournament(arguments)?, level)
}

/// Starts a game and leaves it at the main menu for the commands after this
/// one, which it outlives by [`crate::acquire::LINGER`] each. A game already
/// running is joined instead, as the session matrix says, and lingers as it
/// would.
///
/// # Errors
///
/// Returns `unavailable` when the game cannot be started or reached.
fn start(how: Launch, level: u8) -> Outcome {
    let (ownership, endpoint) = with_session(Mode::Launch(how), level, async |session| {
        session.endpoint().display().to_string()
    })?;
    let log = match &ownership {
        Ownership::Launched { log } => Value::String(log.display().to_string()),
        Ownership::Attached => Value::Null,
    };
    println!(
        "{}",
        serde_json::json!({
            "launched": ownership.is_launched(),
            "endpoint": endpoint,
            "log": log,
            "linger_seconds": crate::acquire::LINGER.as_secs(),
        })
    );
    Ok(Verdict::Yes)
}

fn tournament(args: TournamentArguments, level: u8) -> Outcome {
    let mode = Mode::Join(Launch {
        headless: true,
        offline: false,
        mode: "capture",
    });
    let (_, answer) = with_session(mode, level, async |session| {
        session.tournament(args).await.map_err(Failure::refused)
    })?;
    println!("{}", answer?);
    Ok(Verdict::Yes)
}

fn parse_tournament(mut arguments: Args) -> Result<TournamentArguments, Failure> {
    let action = arguments.operand("a tournament action: list, page, download")?;
    match action.as_str() {
        "list" => {
            arguments.finish()?;
            Ok(TournamentArguments::List)
        }
        "page" => {
            let match_id = arguments
                .parsed::<i32>("--match-id", "a positive tournament ID")?
                .ok_or_else(|| Failure::usage("game tournament page requires --match-id <n>"))?;
            let sub_id = arguments
                .parsed::<i32>("--sub-id", "a nonnegative subdivision ID")?
                .ok_or_else(|| Failure::usage("game tournament page requires --sub-id <n>"))?;
            let page = arguments
                .parsed::<i32>("--page", "a positive page number")?
                .ok_or_else(|| Failure::usage("game tournament page requires --page <n>"))?;
            arguments.finish()?;
            if match_id <= 0 || sub_id < 0 || page <= 0 {
                return Err(Failure::usage(
                    "match_id and page must be positive; sub_id must be nonnegative",
                ));
            }
            Ok(TournamentArguments::Page {
                match_id,
                sub_id,
                page,
            })
        }
        "download" => {
            let replay_path = arguments.value("--replay-path")?.ok_or_else(|| {
                Failure::usage("game tournament download requires --replay-path <ver/id.rep>")
            })?;
            let output = arguments
                .value("--output")?
                .map(PathBuf::from)
                .ok_or_else(|| {
                    Failure::usage("game tournament download requires --output <file.grbr>")
                })?;
            arguments.finish()?;
            let parts: Vec<_> = replay_path.split('/').collect();
            if parts.len() != 2
                || parts[0].is_empty()
                || !parts[0].bytes().all(|c| c.is_ascii_digit() || c == b'.')
                || parts[0].split('.').any(str::is_empty)
                || !parts[1]
                    .strip_suffix(".rep")
                    .is_some_and(|id| !id.is_empty() && id.bytes().all(|c| c.is_ascii_digit()))
            {
                return Err(Failure::usage(
                    "--replay-path must have the form <version>/<numeric-id>.rep",
                ));
            }
            if output.extension().is_none_or(|ext| ext != "grbr") {
                return Err(Failure::usage("--output must use the .grbr extension"));
            }
            Ok(TournamentArguments::Download {
                replay_path,
                output,
            })
        }
        other => Err(Failure::usage(format!(
            "game tournament has no action {other:?}; it has list, page, download"
        ))),
    }
}

/// Acquire the game for one `game watch` or `capture` request.
///
/// # Errors
///
/// Returns an acquisition failure or the game's refusal.
pub(crate) fn record_attached(record: Record, force: bool, level: u8) -> Outcome {
    let mode = match record {
        Record::Watch { .. } => Mode::Join(Launch {
            headless: true,
            offline: false,
            mode: "capture",
        }),
        Record::Layout { .. } | Record::Replay { .. } => Mode::Join(JOB_LAUNCH),
    };
    let value = with_session(mode, level, async |session| {
        record.run(session, force).await
    })
    .map(|(_, answer)| answer)??;
    println!("{value}");
    Ok(Verdict::Yes)
}

/// How a game is launched for requests that find none: no window and no
/// network, which is all a fight fought from a file needs.
pub(crate) const JOB_LAUNCH: Launch = Launch {
    headless: true,
    offline: true,
    mode: "capture",
};

/// Runs `work` against the running game, connected for its whole length, and
/// starts one when none is running. Each recording waits its turn in the
/// game's line, so a batch shares the game with everyone else's.
///
/// # Errors
///
/// Returns `unavailable` when no game answers and none can be started.
pub(crate) fn with_game<T>(
    level: u8,
    work: impl AsyncFnOnce(&Arc<Session>) -> T,
) -> Result<T, Failure> {
    with_session(Mode::Join(JOB_LAUNCH), level, work).map(|(_, answer)| answer)
}

/// Runs `work` against a game acquired as `mode` says, and leaves it.
pub(crate) fn with_session<T>(
    mode: Mode,
    level: u8,
    work: impl AsyncFnOnce(&Arc<Session>) -> T,
) -> Result<(Ownership, T), Failure> {
    tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()
        .map_err(|error| Failure::failed(format!("cannot create async runtime: {error}")))?
        .block_on(async move {
            let session = Session::new();
            let monitor = tokio::spawn(Session::monitor_status(session.clone()));
            let answered = match session.acquire(mode, level).await {
                Ok(ownership) => {
                    let answer = work(&session).await;
                    session.release().await;
                    Ok((ownership, answer))
                }
                Err(failure) => Err(Failure::unavailable(failure)),
            };
            monitor.abort();
            answered
        })
}

/// An online watch or a file captured through the replay recorder.
pub(crate) enum Record {
    Layout {
        layout: Value,
        seed: Option<i32>,
        output: PathBuf,
        probe: Vec<mechcore_protocol::ProbeChannel>,
    },
    Replay {
        grbr: PathBuf,
        round: i32,
        output: PathBuf,
        probe: Vec<mechcore_protocol::ProbeChannel>,
    },
    Watch {
        output_dir: Option<PathBuf>,
        wait_for_scene_seconds: u64,
        entry_timeout_seconds: u64,
    },
}

impl Record {
    fn read_watch(mut arguments: Args) -> Result<Self, Failure> {
        let output_dir = arguments.value("--output-dir")?.map(PathBuf::from);
        let wait = arguments.parsed::<u64>("--wait-for-scene-seconds", "a number of seconds")?;
        let timeout = arguments.parsed::<u64>("--entry-timeout-seconds", "a number of seconds")?;
        arguments.finish()?;
        Ok(Self::Watch {
            output_dir,
            wait_for_scene_seconds: wait
                .unwrap_or(mechcore_protocol::DEFAULT_WATCH_SCENE_WAIT_SECONDS),
            entry_timeout_seconds: timeout
                .unwrap_or(mechcore_protocol::DEFAULT_WATCH_ENTRY_TIMEOUT_SECONDS),
        })
    }

    /// Records it, replacing existing outputs when `force` says so.
    ///
    /// # Errors
    ///
    /// Returns a refusal for whatever the game or the session would not do.
    pub(crate) async fn run(self, session: &Session, force: bool) -> Result<Value, Failure> {
        match self {
            Self::Layout {
                layout,
                seed,
                output,
                probe,
            } => session
                .record_layout(layout, seed, output, force, probe)
                .await
                .map_err(Failure::refused),
            Self::Replay {
                grbr,
                round,
                output,
                probe,
            } => session
                .record_replay_round(grbr, round, output, force, probe)
                .await
                .map_err(Failure::refused),
            Self::Watch {
                output_dir,
                wait_for_scene_seconds,
                entry_timeout_seconds,
            } => session
                .record_watch_replay(output_dir, wait_for_scene_seconds, entry_timeout_seconds)
                .await
                .map_err(Failure::refused),
        }
    }
}

/// `--probe a,b`: the diagnostic probe channels written beside a recording.
pub(crate) fn probe(arguments: &mut Args) -> Result<Vec<mechcore_protocol::ProbeChannel>, Failure> {
    let Some(list) = arguments.value("--probe")? else {
        return Ok(Vec::new());
    };
    let mut channels = list
        .split(',')
        .map(|name| {
            serde_json::from_value(Value::String(name.trim().to_owned())).map_err(|_| {
                Failure::usage(format!(
                    "{name:?} is not a probe channel; the channels are {}",
                    mechcore_protocol::ProbeChannel::ALL
                        .map(mechcore_protocol::ProbeChannel::as_str)
                        .join(", ")
                ))
            })
        })
        .collect::<Result<Vec<_>, _>>()?;
    channels.sort_unstable();
    channels.dedup();
    Ok(channels)
}

#[cfg(test)]
mod tests {
    use super::{Record, parse_tournament};
    use crate::cli::Args;
    use mechcore_protocol::TournamentArguments;
    use std::path::PathBuf;

    fn args(items: &[&str]) -> Args {
        Args::new(items.iter().map(|item| (*item).to_owned()))
    }

    #[test]
    fn invalid_verbs_and_options_are_refused_before_contacting_the_game() {
        for line in [
            &["status", "--launch"][..],
            &["stop", "--launch"],
            &["stop", "--unknown"],
            &["attach"],
            &["detach"],
            &["launch"],
            &["record", "--watch"],
            &["quit_game"],
            &["quit_match"],
            &["start", "--windowed"],
        ] {
            assert!(super::run(args(line)).is_err(), "{line:?}");
        }
    }

    #[test]
    fn watch_parses_options_and_rejects_unrelated_arguments() {
        let record = Record::read_watch(args(&[
            "--output-dir",
            "dir",
            "--wait-for-scene-seconds",
            "75",
            "--entry-timeout-seconds",
            "12",
        ]));
        assert!(matches!(
            record,
            Ok(Record::Watch {
                output_dir: Some(path),
                wait_for_scene_seconds: 75,
                entry_timeout_seconds: 12,
            }) if path == std::path::Path::new("dir")
        ));

        for line in [
            &["a.mcfr"][..],
            &["--watch"],
            &["--round", "3", "a.mcfr"],
            &["--probe", "target_refs"],
            &["--seed", "7"],
        ] {
            assert!(Record::read_watch(args(line)).is_err(), "{line:?}");
        }
    }

    #[test]
    fn tournament_parses_list_page_and_download_arguments() {
        assert_eq!(
            parse_tournament(args(&["list"])).unwrap(),
            TournamentArguments::List
        );
        assert_eq!(
            parse_tournament(args(&[
                "page",
                "--match-id",
                "12345",
                "--sub-id",
                "0",
                "--page",
                "1",
            ]))
            .unwrap(),
            TournamentArguments::Page {
                match_id: 12345,
                sub_id: 0,
                page: 1,
            }
        );
        assert_eq!(
            parse_tournament(args(&[
                "download",
                "--replay-path",
                "1.2.3/123456789.rep",
                "--output",
                "/tmp/out.grbr",
            ]))
            .unwrap(),
            TournamentArguments::Download {
                replay_path: "1.2.3/123456789.rep".into(),
                output: PathBuf::from("/tmp/out.grbr"),
            }
        );

        for line in [
            &[][..],
            &["unknown"],
            &["list", "--extra"],
            &["page", "--match-id", "0", "--sub-id", "0", "--page", "1"],
            &["page", "--match-id", "1", "--sub-id", "-1", "--page", "1"],
            &["page", "--match-id", "1", "--sub-id", "0", "--page", "0"],
            &["page", "--match-id", "1", "--sub-id", "0"],
            &[
                "download",
                "--replay-path",
                "bad/path",
                "--output",
                "/tmp/a.grbr",
            ],
            &[
                "download",
                "--replay-path",
                "1.2/123.rep",
                "--output",
                "/tmp/a.yaml",
            ],
        ] {
            assert!(parse_tournament(args(line)).is_err(), "{line:?}");
        }
    }
}
