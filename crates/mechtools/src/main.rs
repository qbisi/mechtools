mod acquire;
mod adapter;
mod capture;
mod cli;
mod config;
mod fixtures;
mod game;
mod pack;
mod probe;
mod session;

pub(crate) use mechcore_mcfr::outcome;

use std::process::ExitCode;

use cli::{Args, Failure, Outcome, Verdict};

fn root_help(program: &str) -> String {
    format!(
        "\
usage: {program} <command> [args...]

Native live-game alignment backend (invoked through `mct`):
  game <start|status|stop|watch|tournament>   Drive the running Mechabellum process
  capture <file> --to <mcfr|fight> <out>      Capture a live-game MCFR recording or fight
  fixtures <plan|run|retry|status|diff|review|apply|gc>
                                              Run and review the tracked fixture ledger
  probe query [...]                           Query MCFR recordings joined with sidecar probes
  bench game <grbr> --round <n> [--mode bare|benchmark]
                                              Time one native fast-battle settlement round

Run `{program} <command> --help` for command-specific options.
See docs/tooling/cli.md for cache, approval and publication options.
"
    )
}

fn bench_help(program: &str) -> String {
    format!(
        "\
usage: {program} bench <subcommand> [args...]

bench subcommands:
  game   Time one native fast-battle settlement round against a GRBR replay

Run `{program} bench <subcommand> --help` for options.
"
    )
}

fn bench_game_help(program: &str) -> String {
    format!(
        "\
usage: {program} bench game <file.grbr> --round <n> [--mode bare|benchmark]

Time one native fast-battle settlement round for a prepared GRBR replay.

Options:
  --round <n>                 Round number to time (required)
  --mode <bare|benchmark>     Adapter timing mode (default: benchmark)
  -h, --help                  Show this help message and exit
"
    )
}

fn main() -> ExitCode {
    let mut arguments = std::env::args();
    let _exe = arguments.next();
    let program = cli::program();
    let Some(mut command) = arguments.next() else {
        eprint!("{}", root_help(&program));
        return ExitCode::from(2);
    };
    let mut rest = Args::new(arguments);

    if matches!(command.as_str(), "-h" | "--help") {
        print!("{}", root_help(&program));
        return ExitCode::SUCCESS;
    }
    if command == "help" {
        let Some(target) = rest.take_first() else {
            print!("{}", root_help(&program));
            return ExitCode::SUCCESS;
        };
        rest.push_back("--help".to_owned());
        command = target;
    }

    if let Some(outcome) = dispatch(&command, rest) {
        return cli::exit(&command, outcome);
    }
    eprint!("{}", root_help(&program));
    ExitCode::from(2)
}

fn dispatch(command: &str, arguments: Args) -> Option<Outcome> {
    Some(match command {
        "game" => game::run(arguments),
        "bench" => run_bench(arguments),
        "capture" => capture::run(arguments),
        "probe" => probe::run(arguments),
        "fixtures" => fixtures::run(arguments),
        _ => return None,
    })
}

fn run_bench(mut arguments: Args) -> Outcome {
    let program = cli::program();
    if arguments.is_empty() || matches!(arguments.peek(), Some("-h" | "--help")) {
        print!("{}", bench_help(&program));
        return Ok(Verdict::Yes);
    }
    let mut subcommand = arguments.operand("a bench subcommand: game")?;
    if subcommand == "help" {
        let Some(next) = arguments.take_first() else {
            print!("{}", bench_help(&program));
            return Ok(Verdict::Yes);
        };
        arguments.push_back("--help".to_owned());
        subcommand = next;
    }
    if subcommand != "game" {
        return Err(Failure::usage(format!(
            "bench has no subcommand {subcommand:?}; expected \"game\""
        )))
        .map_err(|failure| failure.at("bench"));
    }
    if arguments.wants_help() {
        print!("{}", bench_game_help(&program));
        return Ok(Verdict::Yes);
    }
    run_bench_game(arguments).map_err(|failure| failure.at("bench.game"))
}

fn run_bench_game(mut arguments: Args) -> Outcome {
    let mode_str = arguments
        .value("--mode")?
        .unwrap_or_else(|| "benchmark".to_owned());
    let mode: &'static str = match mode_str.as_str() {
        "bare" => "bare",
        "benchmark" => "benchmark",
        other => {
            return Err(Failure::usage(format!(
                "--mode {other:?} is not \"bare\" or \"benchmark\""
            )));
        }
    };
    let round = arguments
        .parsed::<i32>("--round", "round")?
        .ok_or_else(|| Failure::usage("bench game requires --round <n>"))?;
    let path = arguments
        .path("GRBR")?
        .canonicalize()
        .map_err(|e| Failure::failed(e.to_string()))?;
    arguments.finish()?;
    let launch = acquire::Launch {
        headless: true,
        offline: true,
        mode,
    };
    let (_, result) = game::with_session(acquire::Mode::Launch(launch), 0, async |session| {
        session
            .adapter_request(
                mechcore_protocol::Operation::BenchmarkReplayRound,
                serde_json::json!({"grbr": path, "round": round, "mode": mode}),
            )
            .await
    })?;
    println!("{}", result.map_err(Failure::failed)?);
    Ok(Verdict::Yes)
}
