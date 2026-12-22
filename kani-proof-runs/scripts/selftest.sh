#!/usr/bin/env bash
# Self-test for the launcher, the closed-list check and the loop. Needs bash and python3;
# Kani is NOT needed: the launcher is exercised through --exec, a test-only mode that the
# real command line does not have. About 20 seconds.
# Every limit here is seen to END something, not only to be set. A limit that cannot be
# observed on this machine is a failed test, except memory, where an honest refusal passes.
set -u
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")" || exit 1
fail=0
ok()  { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
T="$(mktemp -d)" || exit 1; trap 'rm -rf "$T"' EXIT
K=(python3 -c 'import bounded_kani as b; raise SystemExit(b.main(test=True))' --min-free-gib 0)
# Running, and not a zombie waiting to be reaped (a container's init may never reap one).
alive() { kill -0 "$1" 2>/dev/null || return 1; case "$(ps -o stat= -p "$1" 2>/dev/null)" in Z*) return 1;; esac; return 0; }

# --- bounded_kani.py --------------------------------------------------------
"${K[@]}" --log "$T/a.md" --exec -- python3 -c 'print("fine")' >/dev/null; c=$?
[ $c = 0 ] && grep -q ' · start · python3 · ' "$T/a.md" && grep -q ' · end · python3 · exit 0 · ' "$T/a.md" \
  && ok "a command that finishes: exit 0, start and end lines written" || bad "plain run (exit $c)"

# Wall clock: the child sleeps, and so does a grandchild in the same group.
s=$(date +%s)
"${K[@]}" --log "$T/b.md" --seconds 3 --exec -- python3 -c '
import subprocess, sys, time
g = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
open(sys.argv[1], "w").write(str(g.pid)); time.sleep(60)' "$T/b.pid" 2>/dev/null; c=$?
took=$(( $(date +%s) - s )); sleep 1
[ $c = 124 ] && [ $took -le 10 ] && ! alive "$(cat "$T/b.pid")" && grep -q 'wall-clock limit' "$T/b.md" \
  && ok "wall-clock limit: exit 124 in ${took}s and the grandchild is gone too" || bad "wall clock (exit $c, ${took}s)"

# CPU: a spinning process ends by itself well inside the wall-clock limit.
s=$(date +%s)
"${K[@]}" --log "$T/c.md" --seconds 30 --cpu-seconds 1 --exec -- python3 -c 'while True: pass' 2>/dev/null; c=$?
took=$(( $(date +%s) - s ))
[ $c = 152 ] && [ $took -le 12 ] && grep -q 'CPU limit' "$T/c.md" \
  && ok "CPU limit: a busy loop ended after ${took}s with exit 152" || bad "cpu limit (exit $c, ${took}s)"

# Memory: 600 MiB of touched pages against a 200 MiB limit.
"${K[@]}" --log "$T/d.md" --seconds 30 --memory-mib 200 --exec -- python3 -c '
import time
try:
    x = b"\1" * (600 * 1024 * 1024)
except MemoryError:
    raise SystemExit(42)
time.sleep(20)' 2>/dev/null; c=$?
if [ "$c" = 78 ] && [ ! -s "$T/d.md" ]; then
  ok "memory limit: cannot be enforced on this machine, and the launcher refused to start rather than pretend"
  "${K[@]}" --log "$T/d.md" --memory-mib 200 --unenforced-memory-ok --exec -- true; c=$?
  [ "$c" = 0 ] && grep -q 'NOT ENFORCED' "$T/d.md" && ok "memory limit: an explicit override starts, and the log says NOT ENFORCED" || bad "memory override (exit $c)"
else
  { [ "$c" = 42 ] || { [ "$c" = 125 ] && grep -q "memory limit" "$T/d.md"; }; } \
    && ok "memory limit: a 600 MiB allocation under a 200 MiB limit did not survive (exit $c)" || bad "memory (exit $c)"
fi

# The orphan case: the launcher itself is killed. The solver must still end.
"${K[@]}" --log "$T/e.md" --seconds 4 --exec -- python3 -c '
import os, sys, time
open(sys.argv[1], "w").write(str(os.getpid())); time.sleep(60)' "$T/e.pid" 2>/dev/null &
launcher=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do [ -s "$T/e.pid" ] && break; sleep 0.3; done
orphan="$(cat "$T/e.pid")"
[[ "$orphan" =~ ^[1-9][0-9]*$ ]] || { bad "missing child PID"; exit 1; }
kill -KILL "$launcher" || exit 1
wait "$launcher" 2>/dev/null
alive "$orphan" || bad "orphan test set-up: the child died with the launcher, so the test shows nothing"
"${K[@]}" --log "$T/e.md" --seconds 1 --exec -- true 2>/dev/null; c=$?
[ "$c" = 75 ] && ok "orphan: the guard still holds the log, so no second launch starts beside it" || bad "orphan lease (exit $c)"
for _ in 1 2 3 4 5 6 7 8 9 10; do alive "$orphan" || break; sleep 1; done
alive "$orphan" && { bad "orphan: the child outlived a killed launcher"; } \
  || ok "orphan: with the launcher killed, the watchdog still ended the child at the limit"

# No log timestamp can release a live lease or hold a released one.
"${K[@]}" --log "$T/e.md" --seconds 3600 --exec -- true; c=$?
[ "$c" = 0 ] && ok "orphan: once its group is gone the log is free again, with nobody confirming anything" || bad "released lease (exit $c)"

# One at a time per log.
"${K[@]}" --log "$T/g.md" --exec -- sleep 3 & first=$!; sleep 1
"${K[@]}" --log "$T/g.md" --exec -- true 2>/dev/null; c=$?; wait $first
[ $c = 75 ] && ok "a second launch on the same log is refused while the first runs" || bad "overlap (exit $c)"

# Usage that would let one call hold many harnesses.
"${K[@]}" --log "$T/h.md" --harness a --harness b 2>/dev/null; c1=$?
"${K[@]}" --log "$T/h.md" --harness a -- --jobs 8 2>/dev/null; c2=$?
"${K[@]}" --log "$T/h.md" 2>/dev/null; c3=$?
[ "$c1 $c2 $c3" = "64 64 64" ] && [ ! -s "$T/h.md" ] \
  && ok "two harnesses, --jobs, or no harness: refused before anything starts" || bad "usage ($c1 $c2 $c3)"
"${K[@]}" --log "$T/i.md" --min-free-gib 1000000 --exec -- true 2>/dev/null; c=$?
[ $c = 73 ] && ok "below the free-disk floor nothing starts" || bad "disk floor (exit $c)"

# The real command line (no test mode): what could verify more, or less, than one harness is refused.
R=(python3 bounded_kani.py --log "$T/j.md" --harness m::proofs::one --)
codes=""
python3 bounded_kani.py --log "$T/j.md" --exec -- true 2>/dev/null; codes="$codes $?"             # no raw commands
"${R[@]}" --lib 2>/dev/null; codes="$codes $?"                                                     # no result file
"${R[@]}" --lib --export-json r.json --only-codegen 2>/dev/null; codes="$codes $?"                 # builds, proves nothing
"${R[@]}" --lib --export-json r.json --harness m::proofs::two 2>/dev/null; codes="$codes $?"       # a second harness
"${R[@]}" --lib --export-json r.json --cbmc-args --unwind 1 2>/dev/null; codes="$codes $?"         # raw backend flags
"${R[@]}" --lib --export-json r.json --solver ./anything 2>/dev/null; codes="$codes $?"            # a solver by path
"${R[@]}" --lib --bin x --export-json r.json 2>/dev/null; codes="$codes $?"                        # two targets
python3 bounded_kani.py --log "$T/j.md" --min-free-gib 1 --harness m::a -- --lib --export-json r.json 2>/dev/null; codes="$codes $?"
python3 bounded_kani.py --log "$T/j.md" --seconds 20 --harness m::a -- --lib --export-json r.json 2>/dev/null; codes="$codes $?"
[ "$codes" = " 2 64 64 64 64 64 64 64 64" ] && [ ! -s "$T/j.md" ] \
  && ok "real command line: raw commands, build-only, extra harnesses, backend flags, a lowered disk floor: all refused" || bad "grammar ($codes)"

# Exit zero is not a pass: the result file must name this harness, complete and successful.
python3 - "$T" <<'PY'
import json, sys, bounded_kani as b
t = sys.argv[1]
def result(name, status="Success", ok=1, failed=0, total=1):
    return {"verification_results": {"summary": {"status": "completed", "total_harnesses": total, "executed": total,
            "successful": ok, "failed": failed}, "results": [{"harness_id": name, "status": status}] * total}}
cases = {"good": (result("m::a"), True), "other-harness": (result("m::ab"), False),
         "failed": (result("m::a", "Failure", 0, 1), False), "two": (result("m::a", total=2, ok=2), False),
         "empty": ({}, False)}
for label, (body, want) in cases.items():
    path = "%s/%s.json" % (t, label)
    json.dump(body, open(path, "w"))
    assert b.expected_success(path, "m::a") is want, label
assert b.expected_success(t + "/missing.json", "m::a") is False
PY
[ $? = 0 ] && ok "result check: only one complete success under the exact harness name counts" || bad "result check"

# --- scope_check.py ---------------------------------------------------------
S="$T/SCOPE.md"
scope() { printf '| id | harness | invariant | status | evidence |\n|---|---|---|---|---|\n'; printf '%s\n' "$@"; }
scope '| A | m::a | never negative | open | |' '| B | m::b | sums match | open | |' > "$S"
python3 scope_check.py check "$S" 2>/dev/null; [ $? = 2 ] && ok "an unsealed list is refused" || bad "unsealed"
export SCOPE_SHA256
SCOPE_SHA256=$(python3 scope_check.py seal "$S") && python3 scope_check.py check "$S" >/dev/null; [ $? = 1 ] \
  && ok "sealed with open rows: run again" || bad "open rows"
python3 scope_check.py seal "$S" 2>/dev/null; [ $? = 2 ] && ok "a sealed list cannot be sealed again" || bad "reseal"
scope '| A | m::a | never negative | proven | faults 3/3 |' '| B | m::b | sums match | pending: solver timeout at 4 elements | |' > "$S"
python3 scope_check.py check "$S" >/dev/null; [ $? = 0 ] && ok "every row closed, one honestly pending: stop" || bad "closed"
scope '| A | m::a | never negative | proven | fixture |' '| B | m::b | sums match | pending | |' > "$S"
python3 scope_check.py check "$S" 2>/dev/null; [ $? = 2 ] && ok "pending without a reason is refused" || bad "bare pending"
scope '| A | m::a | never negative | proven | fixture |' '| B | m::b | sums match | open | |' '| C | m::c | found on the way | open | |' > "$S"
python3 scope_check.py check "$S" 2>"$T/s.err"; [ $? = 2 ] && grep -q 'rows added after sealing: C' "$T/s.err" \
  && ok "a row the run added to its own list is caught" || bad "added row"
scope '| A | m::a | never negative | proven | fixture |' > "$S"
python3 scope_check.py check "$S" 2>"$T/s.err"; [ $? = 2 ] && grep -q 'rows removed after sealing: B' "$T/s.err" \
  && ok "a row quietly dropped is caught" || bad "removed row"
scope '| A | m::a | never negative | verified | |' '| B | m::b | sums match | open | |' > "$S"
python3 scope_check.py check "$S" 2>/dev/null; [ $? = 2 ] && ok "an invented status is refused" || bad "status"

scope '| A | m::other | changed | open | |' '| B | m::b | sums match | open | |' > "$S"
python3 scope_check.py check "$S" 2>/dev/null; [ $? = 2 ] && ok "a row whose harness or invariant was rewritten under the same id is caught" || bad "changed harness"
printf '{}\n' > "$S.lock"
python3 scope_check.py check "$S" 2>/dev/null; [ $? = 2 ] && ok "a damaged lock means stop, never 'rows are open, run again'" || bad "broken lock"
python3 scope_check.py seal "$S" 2>/dev/null && bad "existing seal replaced"
scope '| A | m::other | changed | open | |' > "$T/other"
python3 scope_check.py seal "$T/other" >/dev/null || exit 1
python3 scope_check.py check "$T/other" 2>/dev/null; [ $? = 2 ] && ok "a table sealed again elsewhere fails against the digest the controller pinned" || bad "re-sealed foreign table"

# --- proof_loop.sh ----------------------------------------------------------
L="$T/loop"; mkdir -p "$L"; S="$L/SCOPE.md"
fresh() { rm -rf "$L"; mkdir -p "$L"; scope '| A | m::a | x | open | |' '| B | m::b | y | open | |' > "$S"; SCOPE_SHA256=$(python3 scope_check.py seal "$S") || exit 1; }
closer='import sys; p=sys.argv[1]; s=open(p).read(); open(p,"w").write(s.replace("| open | |","| proven | fixture |",1))'
fresh; bash proof_loop.sh "$S" 12 -- python3 -c "$closer" "$S" >/dev/null; c=$?
[ $c = 0 ] && [ -e "$L/DONE" ] && [ "$(ls "$L/logs" | wc -l | tr -d ' ')" = 2 ] \
  && ok "loop: two rows, two runs, DONE, and no third run" || bad "loop done (exit $c)"
fresh; bash proof_loop.sh "$S" 3 -- true >/dev/null; c=$?
[ $c = 4 ] && [ -e "$L/CAPPED" ] && [ "$(ls "$L/logs" | wc -l | tr -d ' ')" = 3 ] \
  && ok "loop: a run that never closes a row stops at the cap, not at dawn" || bad "loop cap (exit $c)"
bash proof_loop.sh "$S" 30 -- true >/dev/null; c=$?
[ "$c" = 4 ] && [ ! -e "$L/logs/run-4.log" ] && ok "loop: starting it again does not hand out a fresh cap" || bad "restart"
fresh; s=$(date +%s); bash proof_loop.sh "$S" 12 -- sh -c 'echo "You have hit your usage limit. Try again later."; exit 1' >/dev/null; c=$?
[ $c = 3 ] && [ -e "$L/USAGE_LIMIT" ] && [ "$(ls "$L/logs" | wc -l | tr -d ' ')" = 1 ] && [ $(( $(date +%s) - s )) -le 5 ] \
  && ok "loop: a quota refusal stops the loop at once, with no sleep and retry" || bad "loop usage limit (exit $c)"
fresh; bash proof_loop.sh "$S" 2 -- bash -c 'echo "example: the manual describes HTTP 429 Too Many Requests"; for i in {1..30}; do echo work; done; exit 1' >/dev/null; c=$?
[ $c = 6 ] && [ -e "$L/FAILED" ] && ok "loop: quota words in the prompt part of a failed run's log are not a quota refusal" || bad "loop false positive (exit $c)"
fresh; bash proof_loop.sh "$S" 12 -- sh -c "echo '| C | m::c | found on the way | open | |' >> '$S'" >/dev/null; c=$?
[ $c = 2 ] && [ -e "$L/SCOPE_BROKEN" ] && [ "$(ls "$L/logs" | wc -l | tr -d ' ')" = 1 ] \
  && ok "loop: a run that widens its own list is stopped after that run" || bad "loop widened (exit $c)"
fresh; touch "$L/STOP"; bash proof_loop.sh "$S" 12 -- true >/dev/null; c=$?
[ $c = 5 ] && [ ! -d "$L/logs" ] || [ $c = 5 ] && [ -z "$(ls "$L/logs" 2>/dev/null)" ] \
  && ok "loop: STOP is honoured before a run starts" || bad "loop stop (exit $c)"

# Cleanup: build output and temporary files go, the record stays, however the loop ends.
litter='[ -d "$CARGO_TARGET_DIR" ] && [ -d "$TMPDIR" ] && echo x > "$CARGO_TARGET_DIR/big" && echo x > "$TMPDIR/copy" && echo littered; exit "$1"'
left=""
for want in 4:0 3:3 6:1; do
  fresh; echo receipt > "$L/a.json"
  bash proof_loop.sh "$S" 1 -- bash -c "$litter" _ "${want#*:}" >/dev/null; c=$?
  [ "$c" = "${want%:*}" ] && grep -q littered "$L/logs/run-1.log" && [ ! -e "$L/work" ] \
    && [ -s "$L/a.json" ] && [ -e "$S" ] || left="$left $want(exit $c)"
done
[ -z "$left" ] && ok "loop: capped, refused or failed, its build and temporary files are gone and the record is kept" || bad "cleanup$left"
fresh; bash proof_loop.sh "$S" 1 -- bash -c 'echo x > "$TMPDIR/copy"; kill -TERM $PPID; sleep 1' >/dev/null 2>&1
[ -d "$L/logs" ] && [ ! -e "$L/work" ] && ok "loop: ended by a signal, it still cleans up" || bad "cleanup on signal"
fresh; mkdir "$L/work"; echo mine > "$L/work/keep"; bash proof_loop.sh "$S" 1 -- true >/dev/null 2>&1; c=$?
[ $c = 75 ] && [ -s "$L/work/keep" ] && ok "loop: a work directory it did not create is refused and left alone" || bad "foreign work dir (exit $c)"

[ $fail = 0 ] && echo "kani-proof-runs: all self-tests passed" || echo "kani-proof-runs: SOME SELF-TESTS FAILED"
exit $fail
