//! Timing sessions install no recorder or per-update hooks. Fast matches run
//! synchronously on Unity's main thread, including all three callbacks.
use crate::{
    capture,
    il2cpp::{MethodInfo, Object},
    runtime::Runtime,
};
use serde_json::{Value, json};
use std::{
    cell::RefCell,
    ffi::c_void,
    sync::{
        OnceLock,
        atomic::{AtomicPtr, Ordering},
    },
    time::Instant,
};
static READY: OnceLock<Result<(), String>> = OnceLock::new();
static ENTER: AtomicPtr<c_void> = AtomicPtr::new(std::ptr::null_mut());
static RESULT: AtomicPtr<c_void> = AtomicPtr::new(std::ptr::null_mut());
static SCORE: AtomicPtr<c_void> = AtomicPtr::new(std::ptr::null_mut());
pub fn mode() -> String {
    std::env::var("MECHTOOLS_GAME_MODE").unwrap_or_else(|_| "capture".into())
}
pub fn initialize(runtime: &mut Runtime) {
    match mode().as_str() {
        "capture" => capture::initialize(runtime),
        "benchmark" => {
            READY.get_or_init(|| install(runtime));
        }
        _ => {}
    }
}
#[cfg(not(all(target_os = "macos", target_arch = "aarch64")))]
fn install(_: &Runtime) -> Result<(), String> {
    Err("unsupported platform".into())
}
#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
fn install(r: &Runtime) -> Result<(), String> {
    let a = r.api;
    let f = a
        .class("GRFight.dll", "GameRiver.Fight", "FightingState")
        .map_err(|e| e.to_string())?;
    let c = a
        .class("GRClient.dll", "GameRiver.Client", "FightResultController")
        .map_err(|e| e.to_string())?;
    for (class, name, n, hook, slot) in [
        (f, "Enter", 0, enter as *const c_void, &ENTER),
        (c, "CalculateResult", 1, result as *const c_void, &RESULT),
        (c, "CalculateScore", 2, score as *const c_void, &SCORE),
    ] {
        capture::install_inline_hook(
            a,
            a.method(class, name, n).map_err(|e| e.to_string())?,
            hook,
            slot,
            name,
        )?;
    }
    Ok(())
}
// Build 2409 advances the native fight clock by 100 per logical step.
struct Sample {
    runtime: *const Runtime,
    round: i32,
    entry: Option<Instant>,
    end: Option<Instant>,
    done: Option<Instant>,
    tick: Option<i32>,
    scores: [Option<i32>; 2],
    invalid: bool,
}
thread_local! {static ACTIVE:RefCell<Option<Sample>>=const{RefCell::new(None)};}
fn process_ns() -> Option<u64> {
    let mut ts = std::mem::MaybeUninit::uninit();
    // SAFETY: POSIX writes one timespec on success.
    if unsafe { libc::clock_gettime(libc::CLOCK_PROCESS_CPUTIME_ID, ts.as_mut_ptr()) } != 0 {
        return None;
    }
    let ts = unsafe { ts.assume_init() };
    Some(u64::try_from(ts.tv_sec).ok()? * 1_000_000_000 + u64::try_from(ts.tv_nsec).ok()?)
}
pub fn begin(r: &Runtime, round: i32) -> Result<Option<(Option<u64>, Instant)>, String> {
    match mode().as_str() {
        "capture" => return Ok(None),
        "bare" => {}
        "benchmark" => {
            READY.get().ok_or("timer not installed")?.clone()?;
            ACTIVE.with(|s| {
                s.replace(Some(Sample {
                    runtime: r,
                    round,
                    entry: None,
                    end: None,
                    done: None,
                    tick: None,
                    scores: [None; 2],
                    invalid: false,
                }))
            });
        }
        _ => return Err("unknown timing mode".into()),
    }
    Ok(Some((process_ns(), Instant::now())))
}
pub fn finish(start: Option<(Option<u64>, Instant)>) -> Option<Result<Value, String>> {
    let (cpu, start) = start?;
    let call = start.elapsed().as_nanos();
    let cpu_ns = cpu.and_then(|v| process_ns()?.checked_sub(v));
    let Some(s) = ACTIVE.with(RefCell::take) else {
        return Some(Ok(
            json!({"mode":"bare","call_ns":call,"call_cpu_ns":cpu_ns}),
        ));
    };
    Some(match (s.entry, s.end, s.done, s.tick, s.scores) {
        (Some(a), Some(b), Some(c), Some(t), [Some(x), Some(y)])
            if !s.invalid && start <= a && a <= b && b <= c && t > 0 && t % 100 == 0 =>
        {
            let damage = mechcore_document::reactor_damage::damage(x.into(), y.into());
            Ok(
                json!({"mode":"benchmark","terminal_tick":t/100,"native_tick":t,"damage":damage,"prepare_ns":(a-start).as_nanos(),"combat_ns":(b-a).as_nanos(),"result_ns":(c-b).as_nanos(),"total_ns":(c-start).as_nanos(),"call_ns":call,"call_cpu_ns":cpu_ns}),
            )
        }
        _ => Err(format!(
            "incomplete timing boundaries: enter={} result={} done={} tick={:?} scores={:?} invalid={}",
            s.entry.is_some(),
            s.end.is_some(),
            s.done.is_some(),
            s.tick,
            s.scores,
            s.invalid
        )),
    })
}
// SAFETY: begin/finish bracket a synchronous main-thread call. The runtime
// remains live and shared for the duration of each callback.
fn sample(f: impl FnOnce(&mut Sample, &Runtime)) {
    ACTIVE.with(|cell| {
        if let Some(s) = cell.borrow_mut().as_mut() {
            let r = unsafe { &*s.runtime };
            f(s, r);
        }
    });
}
unsafe extern "C" fn enter(p: *mut Object, m: *const MethodInfo) {
    // SAFETY: installed for FightingState.Enter() only.
    let original: unsafe extern "C" fn(*mut Object, *const MethodInfo) =
        unsafe { std::mem::transmute(ENTER.load(Ordering::Acquire)) };
    unsafe { original(p, m) };
    let now = Instant::now();
    sample(|s, r| {
        let current = capture::capture_match(r);
        if !current.is_null()
            && r.api
                .invoke_value::<i32>(current, "get_RoundCount", &mut [])
                .ok()
                == Some(s.round)
        {
            s.invalid |= s.entry.replace(now).is_some();
        }
    });
}
unsafe extern "C" fn result(p: *mut Object, q: *mut Object, m: *const MethodInfo) {
    let now = Instant::now();
    sample(|s, r| {
        if s.entry.is_some() {
            s.invalid |= s.end.replace(now).is_some();
            let fight = r.current_fight();
            // Tick is reset before settlement. TickRecord retains elapsed fight time.
            if !fight.is_null() {
                s.tick = r
                    .api
                    .invoke_value::<i32>(fight, "get_TickRecord", &mut [])
                    .ok();
            }
        }
    });
    // SAFETY: installed for CalculateResult(snapshots) only.
    let original: unsafe extern "C" fn(*mut Object, *mut Object, *const MethodInfo) =
        unsafe { std::mem::transmute(RESULT.load(Ordering::Acquire)) };
    unsafe { original(p, q, m) };
    let done = Instant::now();
    sample(|s, _| {
        if s.end.is_some() {
            s.done = Some(done)
        }
    });
}
unsafe extern "C" fn score(
    p: *mut Object,
    team: *mut Object,
    alive: bool,
    m: *const MethodInfo,
) -> i32 {
    // SAFETY: installed for CalculateScore(team, isAlive) only.
    let original: unsafe extern "C" fn(*mut Object, *mut Object, bool, *const MethodInfo) -> i32 =
        unsafe { std::mem::transmute(SCORE.load(Ordering::Acquire)) };
    let v = unsafe { original(p, team, alive, m) };
    if alive && !team.is_null() {
        sample(|s, r| {
            if s.entry.is_some() {
                if let Ok(i @ 0..=1) = r.api.invoke_value::<i32>(team, "GetTeamIndex", &mut []) {
                    s.invalid |= s.scores[i as usize].replace(v).is_some();
                }
            }
        });
    }
    v
}
