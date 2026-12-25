"""Compare native fast replay settlement with a resident Mechcore RPC process."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
from statistics import median
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
SIDES = ("blue", "red")


def revision(folder):
    result = subprocess.run(["git", "-C", folder, "rev-parse", "HEAD"],
                            text=True, capture_output=True)
    return result.stdout.strip() or None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*cmd, mode="capture"):
    env = dict(os.environ, MECHTOOLS_GAME_MODE=mode)
    return json.loads(subprocess.check_output(cmd, env=env, text=True))


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def request(method, **params):
    # Only one request is in flight. Encode before starting the clock.
    msg = dict(jsonrpc="2.0", id=1, method=method, params=params)
    return json.dumps(msg, separators=(",", ":")).encode() + b"\n"


def rpc(proc, payload):
    start = time.perf_counter_ns()
    proc.stdin.write(payload)
    proc.stdin.flush()
    line = proc.stdout.readline()
    elapsed = time.perf_counter_ns() - start
    if not line:
        raise RuntimeError("mechcore rpc closed before replying")
    reply = json.loads(line)
    if reply.get("id") != 1 or reply.get("jsonrpc") != "2.0":
        raise RuntimeError(f"unexpected RPC reply: {reply}")
    if "error" in reply:
        raise ValueError(f"RPC refused request: {reply['error']}")
    return reply["result"], elapsed


def fight_state(fight):
    """Mirror Mechcore scripts/benchmark/compare.py for an empty action list."""
    state = dict(kind="state", round=fight["round"], seed=fight["seed"])
    if "game_build" in fight:
        state["build"] = fight["game_build"]
    if "map_id" in fight:
        state["map_id"] = fight["map_id"]
    for color in SIDES:
        side = dict(fight[color])
        # Sales can leave gaps. No actions consume the placeholder economy.
        side.update(reactor_core=4500, supply=0, next_index={
            kind: 1 + max((x["index"] for x in side.get(kind + "s", [])), default=-1)
            for kind in ("unit", "contraption")
        })
        if "battle_skills" in side:
            releases = []
            for order, skill in enumerate(side["battle_skills"]):
                if set(skill) != {"name", "positions"}:
                    raise ValueError("only current-round area releases can be projected")
                release = dict(order=order, target={"area": skill["positions"]})
                releases.append(dict(index=order, name=skill["name"], cooldown=0, release=release))
            side["battle_skills"] = releases
        state[color] = side
    return state


def qualify(args, path, proc):
    folder = args.output / path.stem
    folder.mkdir()
    converted, _ = rpc(proc, request("convert", input=path.read_text(), to="fight", expanded=False))
    fight = converted["fight"]
    if fight.get("source") != "game" or not fight.get("seed") or not fight.get("hash"):
        raise ValueError("expected a pinned, seeded game fight")
    converted, _ = rpc(proc, request("convert", input=json.dumps(fight_state(fight)),
                                     to="state", expanded=False))
    state = converted["state"]
    save(folder / "state.json", state)
    layout = folder / "layout.yaml"
    replay = folder / "input.grbr"
    game = folder / "game.mcfr"
    sim = folder / "sim.mcfr"
    run(args.core, "convert", path, "--to", "layout", layout)
    run(args.core, "convert", layout, "--to", "grbr", replay)
    run(args.tools, "capture", layout, "--level", "0", "--to", "mcfr", game)
    result = run(args.core, "convert", layout, "--to", "mcfr", sim)
    comparison = run(args.core, "diff", game, sim)
    save(folder / "diff.json", comparison)
    expected = fight["hash"].partition(":")[2]
    if (not comparison["equal"] or comparison["layout"]
            or any(comparison[k]["result_hash"] != expected
                   or comparison[k]["tick_count"] != fight["ticks"]
                   for k in ("left", "right"))):
        raise ValueError("recordings or pin differ")
    case = dict(case=path.stem, fixture=str(path), seed=fight["seed"],
                round=fight["round"], terminal_tick=fight["ticks"],
                damage=[fight["outcome"][s]["core_damage"] for s in SIDES],
                hash=fight["hash"], layout_sha256=digest(layout),
                replay_sha256=digest(replay), end_reason=result["end_reason"],
                peak_units=result["profiling"]["peak_live_units"])
    # No collect or until override: request the default expanded outcome.
    return case, request("simulate", context={"state": state})


def game_sample(args, case, mode):
    return run(args.tools, "benchmark-game", args.output / case["case"] / "input.grbr",
               "--round", str(case["round"]), mode=mode)


def rpc_sample(proc, payload):
    result, elapsed = rpc(proc, payload)
    if not result["settled"] or result["stop"] != "fight_end":
        raise ValueError(f"RPC did not settle: {result['stop']}")
    outcome = result["collect"]["outcome"]
    return dict(total_ns=elapsed, terminal_tick=result["tick"],
                damage=[outcome[s]["core_damage"] for s in SIDES],
                outcome_sha256=hashlib.sha256(json.dumps(outcome, sort_keys=True).encode()).hexdigest())


def check(sample, case):
    if any(sample[k] != case[k] for k in ("terminal_tick", "damage")):
        raise ValueError(f"{case['case']} settlement mismatch: {sample}")
    if sample.get("mode") == "benchmark":
        if sum(sample[k + "_ns"] for k in ("prepare", "combat", "result")) != sample["total_ns"]:
            raise ValueError(f"invalid game phase times: {sample}")


def measure(args, jobs, proc):
    rng = random.Random(2409)
    with (args.output / "samples.jsonl").open("x") as log:
        for case, payload in jobs:
            name = case["case"]
            print("Timing", name, flush=True)
            orders = [("game", "core"), ("core", "game")] * ((args.repeat + 1) // 2)
            rng.shuffle(orders)
            expected = None
            for i in range(-args.warmup, args.repeat):
                order = orders[i] if i >= 0 else ("game", "core")
                for index, backend in enumerate(order):
                    row = (game_sample(args, case, "benchmark") if backend == "game"
                           else rpc_sample(proc, payload))
                    row.update(case=name, pair=i, order=index, backend=backend)
                    print(json.dumps(row), file=log, flush=True)
                    check(row, case)
                    if backend == "core":
                        expected = expected or row["outcome_sha256"]
                        if expected != row["outcome_sha256"]:
                            raise ValueError(f"{name} RPC outcome changed between requests")


def report(out, cases, parallel):
    rows = [json.loads(s) for s in (out / "samples.jsonl").read_text().splitlines()]
    table = [f"Mechcore RPC simulate, default outcome, --parallel {parallel}.",
             "Game settlement vs RPC round trip in ms, excluding warmups.", "",
             "| Fight | Ticks | Game median | RPC median | Game/RPC | Game p95 | RPC p95 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    summary = {}
    for case in cases:
        name = case["case"]
        info = summary[name] = {}
        pairs = {}
        for backend in ("game", "core"):
            subset = [r for r in rows if r["case"] == name and r["pair"] >= 0
                      and r["backend"] == backend]
            pairs[backend] = {r["pair"]: r["total_ns"] for r in subset}
            stats = info[backend] = {}
            phases = ("prepare", "combat", "result", "total") if backend == "game" else ("total",)
            for phase in phases:
                times = sorted(r[phase + "_ns"] / 1e6 for r in subset)
                stats[phase] = dict(median=median(times), p95=times[math.ceil(.95 * len(times)) - 1])
        g, c = (info[b]["total"] for b in ("game", "core"))
        info["ratio"] = g["median"] / c["median"]
        info["pairs"] = len(pairs["core"])
        info["paired_median"] = median(t / pairs["core"][i] for i, t in pairs["game"].items())
        table.append(f"| {name} | {case['terminal_tick']} | {g['median']:.3f} | {c['median']:.3f} | "
                     f"{info['ratio']:.3f} | {g['p95']:.3f} | {c['p95']:.3f} |")
    save(out / "summary.json", summary)
    (out / "report.md").write_text("\n".join(table) + "\n")
    print("\n".join(table))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fights", nargs="+", type=Path)
    p.add_argument("--tools", type=Path, default=ROOT / "target/release/mechtools")
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--pack", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--parallel", type=int, default=1, help="RPC worker limit (default 1)")
    p.add_argument("--repeat", type=int, default=20)
    p.add_argument("--warmup", type=int, default=3)
    p.add_argument("--calibrate", action="store_true")
    args = p.parse_args()
    if args.parallel < 1 or args.repeat < 1 or args.warmup < 0:
        p.error("parallel and repeat must be positive, warmup must be nonnegative")
    if len({f.stem for f in args.fights}) != len(args.fights):
        p.error("use distinct fixture names")
    args.output = args.output.resolve()
    os.environ["MECHCORE_PACK"] = str(args.pack.resolve())
    binaries = [args.core, args.tools, args.tools.with_name("libmechcore_adapter.dylib")]
    for path in binaries + args.fights:
        if not path.is_file():
            p.error(f"missing file: {path}")
    cases = []
    jobs = []
    rejected = {}
    with subprocess.Popen([args.core, "--pack", args.pack, "rpc", "--parallel", str(args.parallel)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        hello, _ = rpc(proc, request("initialize"))
        if hello["parallel"] != args.parallel:
            raise RuntimeError("RPC worker limit differs from --parallel")
        args.output.mkdir(parents=True)
        save(args.output / "pack.json", hello["pack"])
        manifest = dict(schema=2, tools_revision=revision(ROOT),
                        core_revision=revision(args.core.parent), pack_revision=revision(args.pack),
                        rpc=hello, host=platform.platform(), repeat=args.repeat, warmup=args.warmup,
                        sha256={str(f): digest(f) for f in binaries}, cases=cases, rejected=rejected)
        save(args.output / "manifest.json", manifest)
        run(args.tools, "game", "start", "--level", "0")
        for path in args.fights:
            print("Qualifying", path, flush=True)
            try:
                case, payload = qualify(args, path, proc)
                jobs.append((case, payload))
                cases.append(case)
            except (subprocess.CalledProcessError, ValueError) as e:
                rejected[path.stem] = str(e)
                print("Excluded", path, e, flush=True)
            save(args.output / "manifest.json", manifest)
        if not cases:
            raise SystemExit("no qualified fights")
        if args.calibrate:
            with (args.output / "calibration.jsonl").open("x") as log:
                for block, mode in enumerate(("benchmark", "bare", "benchmark")):
                    for case in cases:
                        for i in range(-args.warmup, args.repeat):
                            sample = game_sample(args, case, mode)
                            print(json.dumps(dict(sample, case=case["case"], block=block, pair=i)),
                                  file=log, flush=True)
                            if mode == "benchmark":
                                check(sample, case)
        measure(args, jobs, proc)
    if proc.returncode:
        raise SystemExit(f"mechcore rpc exited with status {proc.returncode}")
    report(args.output, cases, args.parallel)
    if rejected:
        raise SystemExit("some fixtures excluded, see manifest")


if __name__ == "__main__":
    main()
