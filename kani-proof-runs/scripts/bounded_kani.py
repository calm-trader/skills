#!/usr/bin/env python3
"""Run ONE Kani harness under limits that are fixed before it starts.

    bounded_kani.py --log launches.log --harness checks::increment \\
        -- --lib --export-json result.json [--solver z3] [--package P] [--features F]

Why it exists: an agent in a sandbox often cannot see or signal the processes
it started, and a run that ends leaves its solver behind. So nothing here
depends on anyone coming back:

  * a guard process is forked BEFORE the work exists. It leads its own session
    and process group, runs the work inside that group, and ends the whole
    group at a monotonic deadline (with SIGALRM as a last resort) even if this
    launcher has been killed. It only ever signals its own group, never a
    saved process id, so a recycled id cannot be hit.
  * the log file is locked for the launch and the guard inherits the lock. The
    lock IS the lease: it is released by the operating system when the guard's
    group is gone, not by anyone reading a timestamp or confirming an exit.
  * a per-process CPU limit (setrlimit) is inherited by every descendant.
  * Kani gets its own --harness-timeout, 30 s inside the wall-clock limit.
  * memory: a per-process data cap where the kernel enforces one (Linux), and
    a sampled resident-memory watch on the group where `ps` can see it. Where
    neither works (macOS inside a sandbox, in our experience) the launch is
    REFUSED unless --unenforced-memory-ok is given, and the log says so.
  * exactly one harness, matched exactly, one job, and a fresh JSON result
    that must name that harness and report it complete and successful. An exit
    status of zero alone is not accepted as a pass.

What it is not: a kernel job boundary. A descendant that starts its own session
leaves the group; a killed guard leaves only the CPU limit and Kani's timeout.
Where a real job supervisor exists (a container, a cgroup, a systemd scope),
run this inside it.

Exit codes: 0 verified; 1 Kani reported a failure; 124 wall-clock limit;
125 memory limit; 128+N ended by signal N (CPU limit is SIGXCPU); 64 bad usage;
65 exit zero but no matching successful result; 70 the guard failed;
73 not enough free disk; 75 another launch holds the log; 78 the memory limit
cannot be enforced here.
Standard library only, Python 3.8+, Linux and macOS.
"""
import argparse
import datetime
import fcntl
import json
import math
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import time


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def stamp():
    return now().isoformat(timespec="seconds")


def write(log, *fields):
    log.write(" · ".join(str(f) for f in fields) + "\n")
    log.flush()
    os.fsync(log.fileno())


def cap(key, soft, hard=None):
    hard = soft if hard is None else hard
    old_soft, old_hard = resource.getrlimit(key)
    if old_hard != resource.RLIM_INFINITY:
        hard = min(hard, old_hard)
    if old_soft != resource.RLIM_INFINITY:
        soft = min(soft, old_soft)
    soft = min(soft, hard)
    resource.setrlimit(key, (soft, hard))


def limits(cpu, memory):
    def apply():
        cap(resource.RLIMIT_CPU, cpu, cpu + 5)
        if memory and sys.platform.startswith("linux"):
            cap(resource.RLIMIT_DATA, memory)
    return apply


def group_resident(group):
    """Resident bytes of every process in the group, or None where ps cannot tell."""
    try:
        out = subprocess.run(["ps", "-A", "-o", "pgid=,rss="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    total = 0
    found = False
    for row in out.stdout.split("\n"):
        parts = row.split()
        if len(parts) == 2 and parts[0] == str(group) and parts[1].isdigit():
            found = True
            total += int(parts[1]) * 1024
    return total if found else None


ALLOWED = ("--lib", "--bin", "--tests", "--package", "--features", "--solver", "--unwind", "--export-json")


def kani_command(args, extra, wall):
    # A deliberately small grammar: nothing that verifies more than one harness, skips
    # verification (--only-codegen), or switches checks off gets through. Add a flag
    # here only after deciding it cannot do any of those.
    if (not args.harness or args.harness.startswith("-") or
            any(c.isspace() or not c.isprintable() for c in args.harness)):
        sys.exit(usage("invalid harness name"))
    if wall <= 30:
        sys.exit(usage("allow more than 30 seconds for a Kani launch"))
    seen = set()
    i = 0
    while i < len(extra):
        option = extra[i]
        i += 1
        if option in seen or option not in ALLOWED:
            sys.exit(usage("unexpected or duplicate argument " + repr(option)))
        seen.add(option)
        if option in ("--lib", "--tests"):
            continue
        if i == len(extra):
            sys.exit(usage("missing value for " + option))
        value = extra[i]
        i += 1
        if option == "--solver":
            if not re.fullmatch(r"(cadical|minisat|kissat|z3|bitwuzla|cvc5|bin=[A-Za-z0-9_][A-Za-z0-9_.-]*)", value):
                sys.exit(usage("--solver takes a solver Kani names, or bin=NAME for a wrapper found on PATH"))
        elif option == "--unwind":
            if not re.fullmatch(r"[1-9][0-9]{0,5}", value):
                sys.exit(usage("--unwind takes a small positive number"))
        elif not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.,-]*", value):
            sys.exit(usage("expected a simple name for " + option))
        if option == "--export-json" and (not value.endswith(".json") or os.path.lexists(value)):
            sys.exit(usage("expected a fresh JSON result filename"))
    if len(seen & {"--lib", "--bin", "--tests"}) != 1 or "--export-json" not in seen:
        sys.exit(usage("select exactly one target (--lib, --bin NAME or --tests) and --export-json FILE"))
    inner = wall - 30
    return ["cargo", "kani", "--harness", args.harness, "--exact", "--jobs", "1",
            "--output-format", "terse", "-Z", "unstable-options",
            "--harness-timeout", "%ds" % inner, *extra]


def usage(message):
    print("bounded_kani: " + message, file=sys.stderr)
    return 64


def supervise(argv, wall, cpu, memory, log):
    # Fork before the workload exists. The new session leader owns its group
    # until cleanup, including when the original launcher disappears. No saved
    # numeric PGID is ever signalled. This assumes a single-threaded CLI.
    reader, writer = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(reader)
        try:
            os.setsid()
        except OSError:
            os._exit(70)

        def end_group(*_):
            os.killpg(os.getpgrp(), signal.SIGKILL)

        try:
            # A last resort if a poll or a system call stalls. Keep the
            # inherited log descriptor open in this process for the lease.
            signal.signal(signal.SIGALRM, end_group)
            signal.alarm(wall + 2)
            deadline = time.monotonic() + wall
            child = subprocess.Popen(argv, preexec_fn=limits(cpu, memory))
            peak = None
            reason = ""
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    code, reason = 124, "wall-clock limit"
                    break
                try:
                    code = child.wait(timeout=min(1, left))
                    break
                except subprocess.TimeoutExpired:
                    pass
                seen = group_resident(os.getpgrp())
                if seen is not None:
                    peak = max(peak or 0, seen)
                    if seen > memory:
                        code, reason = 125, "memory limit"
                        break
            if code < 0:
                reason = "CPU limit" if -code == signal.SIGXCPU else "signal %d" % -code
                code = 128 - code
            os.write(writer, json.dumps([code, reason, peak]).encode())
        except (OSError, subprocess.SubprocessError) as error:
            os.write(writer, json.dumps([127, "launch error " + repr(error)[:200], None]).encode())
        finally:
            end_group()
            os._exit(70)
    os.close(writer)
    with os.fdopen(reader, "rb") as stream:
        data = stream.read()
    _, status = os.waitpid(pid, 0)
    if not data or not os.WIFSIGNALED(status) or os.WTERMSIG(status) != signal.SIGKILL:
        return 70, "guard failed or hard deadline reached", None
    return json.loads(data)


def expected_success(path, name):
    """Check identity and completion, leaving cover policy to the controller."""
    try:
        with open(path, encoding="utf-8") as stream:
            result = json.load(stream)["verification_results"]
        summary = result["summary"]
        item, = result["results"]
        return (summary["status"] == "completed" and summary["total_harnesses"] == 1
                and summary["executed"] == 1 and summary["successful"] == 1
                and summary["failed"] == 0 and item["harness_id"] == name
                and item["status"] == "Success")
    except (OSError, ValueError, TypeError, KeyError):
        return False


def main(test=False):
    p = argparse.ArgumentParser(allow_abbrev=False, description=__doc__.split("\n\n")[0])
    p.add_argument("--log", required=True, help="progress file; also the one-at-a-time lock")
    p.add_argument("--seconds", type=int, default=600, help="wall-clock limit for the whole group")
    p.add_argument("--cpu-seconds", type=int, help="CPU limit per process (default: --seconds)")
    p.add_argument("--memory-mib", type=int, default=4096, help="memory limit for the launch")
    p.add_argument("--unenforced-memory-ok", action="store_true",
                   help="start even where no memory limit can be enforced or watched")
    p.add_argument("--min-free-gib", type=float, default=8.0, help="refuse to start below this free disk")
    p.add_argument("--harness", action="append", help="full harness path, exactly one")
    p.set_defaults(raw=False)
    if test:
        p.add_argument("--exec", dest="raw", action="store_true")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    args = p.parse_args()
    rest = args.rest[1:] if args.rest[:1] == ["--"] else args.rest
    wall = args.seconds
    cpu = wall if args.cpu_seconds is None else args.cpu_seconds
    memory = args.memory_mib * 1024 * 1024
    if not math.isfinite(args.min_free_gib) or (args.min_free_gib < 8 and not test):
        return usage("disk floor must be at least 8 GiB")
    if wall < 1 or cpu < 1 or args.memory_mib < 1:
        return usage("limits must be positive")

    if args.raw:
        if args.harness or not rest:
            return usage("--exec takes a command after -- and no --harness")
        argv, name = rest, os.path.basename(rest[0])
    else:
        if not args.harness or len(args.harness) != 1:
            return usage("exactly one --harness per launch; a whole target in one call lets one slow harness block the rest")
        args.harness = args.harness[0]
        argv, name = kani_command(args, rest, wall), args.harness
    name = json.dumps(name, ensure_ascii=True)[1:-1]
    for key in ("CARGO_TARGET_DIR", "CARGO_HOME", "TMPDIR"):
        folder = os.environ.get(key)
        if folder and (not os.path.isdir(folder) or shutil.disk_usage(folder).free < args.min_free_gib * 1024 ** 3):
            print("bounded_kani: missing or low-space " + key, file=sys.stderr)
            return 73

    if shutil.disk_usage(".").free < args.min_free_gib * 1024 ** 3:
        print("bounded_kani: less than %.1f GiB free here; clean your own build directory first" % args.min_free_gib, file=sys.stderr)
        return 73

    os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
    if shutil.disk_usage(os.path.dirname(os.path.abspath(args.log))).free < args.min_free_gib * 1024 ** 3:
        return 73
    with open(args.log, "a", encoding="utf-8") as log:
        try:
            fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("bounded_kani: another launch holds %s; one harness at a time" % args.log, file=sys.stderr)
            return 75
        kernel = sys.platform.startswith("linux")
        watched = group_resident(os.getpgrp()) is not None
        how = " + ".join(w for w, on in (("kernel per-process cap", kernel), ("sampled group watch", watched)) if on)
        if not how and not args.unenforced_memory_ok:
            print("bounded_kani: no memory limit can be enforced or watched here (no kernel cap on this "
                  "platform and `ps` cannot see the group); run inside a job with a real memory limit and "
                  "pass --unenforced-memory-ok, or do not launch", file=sys.stderr)
            return 78
        write(log, stamp(), "start", name, "wall %ds" % wall, "cpu %ds" % cpu,
              "memory %d MiB (%s)" % (args.memory_mib, how or "NOT ENFORCED"), json.dumps(argv))
        began = time.monotonic()
        code, reason, peak = supervise(argv, wall, cpu, memory, log)
        checked = ""
        if not args.raw and code == 0:
            result = rest[rest.index("--export-json") + 1]
            if not expected_success(result, args.harness):
                code, reason = 65, "missing or unexpected Kani result"
            else:
                checked = "result file checked: one complete success for this exact harness"
        write(log, stamp(), "end", name, "exit %d" % code, "%.2fs" % (time.monotonic() - began),
              "RSS unavailable" if peak is None else "max sampled group RSS %d MiB" % (peak // 1024 ** 2),
              reason or checked or ("command succeeded" if code == 0 else "failed"))
        if reason:
            print("bounded_kani: %s: %s" % (name, reason), file=sys.stderr)
        return code


if __name__ == "__main__":
    sys.exit(main())
