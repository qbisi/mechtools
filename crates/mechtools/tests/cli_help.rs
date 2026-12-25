use std::process::Command;

fn run_help(args: &[&str], expected_prefix: &str) {
    let dir = tempfile::tempdir().expect("tempdir");
    let output = Command::new(env!("CARGO_BIN_EXE_mechtools"))
        .args(args)
        .env("MCT_PROG", "mct")
        .current_dir(dir.path())
        .output()
        .expect("run mechtools");

    assert!(
        output.status.success(),
        "expected exit 0 for {:?}, got {:?}\nstderr: {}",
        args,
        output.status.code(),
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(
        output.stderr.is_empty(),
        "expected empty stderr for {:?}, got: {}",
        args,
        String::from_utf8_lossy(&output.stderr)
    );
    let stdout = String::from_utf8_lossy(&output.stdout);
    assert!(
        stdout.starts_with(expected_prefix),
        "expected stdout for {args:?} to start with {expected_prefix:?}, got:\n{stdout}"
    );
    assert!(
        std::fs::read_dir(dir.path()).unwrap().next().is_none(),
        "help command {args:?} must not create files in cwd"
    );
}

#[test]
fn all_native_commands_support_help_without_side_effects() {
    run_help(&["--help"], "usage: mct <command>");
    run_help(&["-h"], "usage: mct <command>");
    run_help(&["help"], "usage: mct <command>");

    let cases: &[(&[&str], &str)] = &[
        (&["game"], "usage: mct game "),
        (&["game", "start"], "usage: mct game start "),
        (&["game", "status"], "usage: mct game status "),
        (&["game", "stop"], "usage: mct game stop "),
        (&["game", "watch"], "usage: mct game watch "),
        (&["game", "tournament"], "usage: mct game tournament "),
        (
            &["game", "tournament", "list"],
            "usage: mct game tournament list ",
        ),
        (
            &["game", "tournament", "page"],
            "usage: mct game tournament page ",
        ),
        (
            &["game", "tournament", "download"],
            "usage: mct game tournament download ",
        ),
        (&["capture"], "usage: mct capture "),
        (&["fixtures"], "usage: mct fixtures "),
        (&["fixtures", "plan"], "usage: mct fixtures plan "),
        (&["fixtures", "run"], "usage: mct fixtures run "),
        (&["fixtures", "retry"], "usage: mct fixtures retry "),
        (&["fixtures", "status"], "usage: mct fixtures status "),
        (&["fixtures", "diff"], "usage: mct fixtures diff "),
        (&["fixtures", "review"], "usage: mct fixtures review "),
        (&["fixtures", "apply"], "usage: mct fixtures apply "),
        (&["fixtures", "gc"], "usage: mct fixtures gc "),
        (&["probe"], "usage: mct probe "),
        (&["probe", "query"], "usage: mct probe query "),
        (&["bench"], "usage: mct bench "),
        (&["bench", "game"], "usage: mct bench game "),
    ];

    for (path, prefix) in cases {
        let mut with_long: Vec<&str> = path.to_vec();
        with_long.push("--help");
        run_help(&with_long, prefix);

        let mut with_short: Vec<&str> = path.to_vec();
        with_short.push("-h");
        run_help(&with_short, prefix);

        let mut with_help: Vec<&str> = Vec::with_capacity(path.len() + 1);
        with_help.push("help");
        with_help.extend_from_slice(path);
        run_help(&with_help, prefix);
    }
}
