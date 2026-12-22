---
name: kani-proof-runs
description: >-
  How to run Kani (the Rust model checker) with coding agents so that the work ends: a sealed,
  closed list of what to prove, a loop that counts its turns and stops, solver limits fixed
  before launch so nothing has to be stopped by hand, one exact harness per launch, a result
  file checked instead of an exit status, proofs shown to fail on a planted fault, and separate
  numbers for proven and not proven. Load before assigning, starting or reviewing any Kani,
  CBMC or solver run, before opening a "proofs lane" for an agent, when a proof run has gone
  quiet or keeps finding more to do, or when asked what a proof actually covers.
---

# Kani proof runs

## What this is, in plain words

A model checker will think about one question for as long as you let it. An agent told to
"prove things" always finds one more thing worth proving. Put the two together unattended and
you get a night in which a great deal happens and nothing finishes.

This skill is the fences that make such a run end: a written list that cannot grow, a loop that
counts, and solvers that are given their end before they start.

Every rule below was added after the failure beside it. They come from one long build of a Rust
system by a fleet of coding agents (an integrator and several "lanes") that used Kani heavily.
Tags: `[VERIFIED]` read directly from driver logs, process listings or a run we made;
`[REPORTED]` written down by an agent or a person at the time and not reproduced since. An
adversarial review of this skill by the agent that had run the proofs struck or corrected every
number it could not find in the logs. What is left is what survived.

## The night that produced it

| what happened | rule |
|---|---|
| Two proof lanes were given an *area* to prove, not a *list*. Each turn found another case worth adding. They made 78 attempts between them (33 and 45) before someone stopped them, while four other agent runs overlapped. The agent quota ran out overnight. `[VERIFIED]` attempts and overlap; the quota is `[REPORTED]`, there was no usage ledger | §1 closed list, §2 a loop that counts |
| The old driver ignored `DONE`. Three lanes that had finished were started again several times each, until a "five turns without a commit" rule ended them. `[VERIFIED]` | §2 `DONE` ends the loop |
| On a quota refusal the driver slept half an hour and tried again, with no cap: twelve such sleeps in one night. It also searched the *whole* log for quota words, and the log began with the prompt, so two turns that had succeeded were taken for refusals. `[VERIFIED]` | §2 a refusal stops the loop |
| A process listing showed thirteen `cbmc`, `z3` and `cadical` processes far past their ten-minute limit. The agents' sandbox refused them a process listing, so the runs that started those solvers could not see them, and nothing in the fleet was allowed to signal them. The owner ended them by hand. `[VERIFIED]` | §3 limits fixed before launch |
| The integrator then held every launch "until the earlier solver's exit is confirmed", a fact no agent could observe. The hold lasted the night; one lane ended it with 67 written proof groups unrun. `[VERIFIED]` | §3 the lock is the lease |
| All harnesses of a build target went to Kani in one call under one 600 s budget. A 570 s per-harness timeout left too little to start the last harness, and one batch exit status hid which earlier results were good. `[VERIFIED]` | §4 one exact harness per launch |
| On macOS the memory limits the launcher asked for were refused by the system ("current limit exceeds maximum limit"), and inside the sandbox `ps` was refused too. In this skill's own first self-test there, a 600 MiB allocation sailed past a 200 MiB "limit" and the launcher logged success. `[VERIFIED]` | §3 refuse rather than pretend |
| A harness its author measured at about 2.3 GB hit a 3 GB cap on the machine that gated it. `[REPORTED]` | §4 memory headroom |
| A tiny harness passed with exit status 0 while one of its assertions was unreachable and one of its two cover points was never satisfied. `[VERIFIED]` | §5 exit 0 is not a pass |

## 1. A closed list, sealed before the first turn

**A proof run is given rows, not a topic.** "Prove the scheduler" is a topic, and a topic has no
last item. Before any turn starts, whoever assigns the work writes `SCOPE.md`, which is one
table and nothing else:

```markdown
| id | harness | invariant | status | evidence |
|---|---|---|---|---|
| A1 | checks::increment | for every u8 x below 255 the result equals x + 1 | open | |
| A2 | checks::empty | removal from an empty queue of capacity 4 returns None | open | |
```

Build the rows from what exists. `cargo kani list` compiles the selected configuration and lists
the harnesses and contracts it finds; the project's own registry of proof obligations, if it has
one, says which are still unproven. Keep both: the list shows what Kani can see, not what is
missing. One row is one bounded invariant with one exact harness name, small enough for a single
launch. A row that says "the remaining cases" is a topic wearing an id: reject it before sealing.

```bash
python3 scripts/scope_check.py seal SCOPE.md      # prints a digest, writes SCOPE.md.lock
```

Sealing pins the id, harness and invariant of every row. Keep the printed digest somewhere the
run cannot write and hand it back at every check (`SCOPE_SHA256`): a run that can rewrite both
the table and its lock can otherwise seal itself a new list.

- **The run changes `status` and `evidence`. Nothing else.** `scope_check.py check` exits 2 when
  a row was added, removed, renamed or reworded, when the lock is damaged, or when the digest is
  missing, and the loop in §2 stops.
- **A defect or a better idea found on the way is one line to the integrator**, not a new row and
  not an investigation. Our lanes did surface real-looking defects this way, in synthetic cases
  (a retry accounting error, a wait requested for longer than the time left) `[REPORTED]`. They
  were worth one line each. Whether to chase them is a decision for someone who can see the
  whole budget.
- **Only the assigner widens the list**, as a new assignment in a new directory. That friction
  is the point.
- **An empty list is refused.** "Nothing assigned yet" means stop, not "find something".

| status | what it claims |
|---|---|
| `open` | not done |
| `proven` | the symbolic harness passed, its cover points were reached, **and** a planted fault made it fail (§5). Needs evidence |
| `exhaustive` | every case of a stated finite domain was enumerated and passed. Needs evidence |
| `pending: <reason>` | tried and **not proven**: timeout, unsupported operation, surviving fault, counterexample |
| `out-of-reach: <what was done instead>` | Kani cannot reach it (§7) |

`pending` closes the row for this run and leaves the gap open for the project. Report the four
numbers separately, zeros included: "9 proven, 0 exhaustive, 2 pending, 1 out of reach", never
"12 verified". `DONE` means the list is closed, not that the proofs are good.

## 2. A loop that counts and stops

```bash
SCOPE_SHA256=<the sealed digest> \
bash scripts/proof_loop.sh SCOPE.md 12 -- <a command that does ONE bounded agent turn>
```

It runs a turn only while the sealed list has open rows, and stops with a marker file beside
`SCOPE.md` that says why: `DONE`, `SCOPE_BROKEN`, `USAGE_LIMIT`, `CAPPED`, `FAILED`, or because
someone created `STOP`. A loop of your own needs the same exits:

- **`DONE` ends the loop.** Check the list before each turn, not "no commit for five turns" after.
- **A cap on turns, chosen before the start**, and a restart does not reset it: the loop claims
  its directory once and refuses a second start. A lane that needs more than about a dozen turns
  has the wrong list. Also give each turn a deadline and each assignment a budget of solver
  launches, faults included: a cap on turns alone still allows unlimited launches inside one.
- **A quota refusal stops the loop. No sleep and retry.** A sleeping loop costs nothing while
  refused and then resumes at full speed, unattended, the minute quota returns, which is exactly
  when a person wanted to decide what to spend it on.
- **Read the refusal from the provider's structured error**, mapped to exit 3 by a small wrapper
  around the agent command. Searching the log for "rate limit" finds the prompt.
- **An unclassified failure stops the loop too.** Retrying a turn that failed for an unknown
  reason is how a broken set-up spends a budget.
- **Count before you add a lane.** Say what is already running and what the total costs before
  starting another. Keep the highest reasoning effort for writing invariants and integrating;
  a lane working through a sealed list rarely needs it.

At every check-in on a running fleet read four things: the turn count of each loop, the marker
files, free disk, and any solver older than its limit (from the supervisor's records where the
sandbox hides processes; "unknown" is a valid reading, silence is not). Do not judge by the
progress notes. A note saying a task was integrated and thousands of cases matched reads the
same at turn 9 and at turn 45.

## 3. Limits fixed before launch, so nothing has to be stopped

A sandboxed agent often cannot list or signal processes, including its own children once the
tool call that started them has returned. A turn that ends, times out or is cut off leaves its
solver running, and nobody is coming back for it. So the solver gets its end before it starts:

```bash
python3 scripts/bounded_kani.py --log launches.log --harness checks::increment \
        -- --lib --export-json increment.json
python3 scripts/bounded_kani.py --log launches.log --seconds 900 --memory-mib 3072 \
        --harness checks::empty -- --lib --solver z3 --export-json empty.json
```

| layer | holds if the launcher is killed | notes |
|---|---|---|
| a guard process, forked before the work exists, leading its own process group | yes | ends the whole group at a monotonic deadline, with an alarm as a last resort. `cargo kani` is the child and the solver a grandchild; ending only the child is how solvers get orphaned |
| CPU limit (`setrlimit`), inherited by every descendant | yes | per process. Ends a spinning solver even with everything above it gone |
| Kani's `--harness-timeout`, 30 s inside the wall limit (needs `-Z unstable-options`) | while Kani lives | times the CBMC phase only, not compilation |
| the solver's own limit | yes | for an external solver, a wrapper script: `exec "$REAL_Z3" -T:550 -memory:2048 "$@"` first on `PATH` with `--solver z3`, or `--solver bin=NAME` for a SAT solver wrapper such as `exec "$REAL_KISSAT" --time=550 "$@"`. Resolve the real binary before changing `PATH`. One harness can make several solver queries; each gets the limit |
| memory | partly | Linux: a per-process data cap from the kernel, plus a sampled watch on the group's resident memory. macOS: the watch only, and only where `ps` works |

**Refuse rather than pretend.** Where no memory limit can be enforced or watched, the launcher
exits 78 and starts nothing. `--unenforced-memory-ok` overrides it for a job that already runs
inside a real memory limit, and the log line then says `NOT ENFORCED`. A limit that is requested,
logged and not applied is worse than none, because the log reads as if it were.

**The lock is the lease.** The launcher locks the log file for the launch and the guard inherits
the lock, so a second launch on the same log is refused while the first guard is still alive,
including after the launcher itself is killed. The operating system releases the lock when the
guard is gone, and the guard takes its whole group with it. Nobody reads a timestamp, signals a
saved process id (ids are recycled), or waits for someone to confirm an exit. A missing `end`
line means the result is unknown, nothing more. Do not write a rule that waits for confirmation
of something the agent cannot observe: ours could only ever block, and it blocked for a night.

**What the launcher is not.** It is not a kernel job boundary. A descendant that starts its own
session leaves the group; a killed guard leaves only the CPU limit and the tool timeouts; a
sampled memory watch can miss a spike. Where a real supervisor exists (a container, a cgroup, a
systemd scope) run the launcher inside it and let that be the outer wall.

**A timeout is a result.** It means the obligation is too big, and the answer is to decompose
it (§6). It is never "run it again with a longer limit", and never "leave it running". If the
pieces are not rows of the sealed list, the row becomes `pending: timeout at <bound>` and the
pieces are one line to the integrator.

The limits cover the build as well: a cold `cargo kani` compiles before it verifies, inside the
same budget. A separate `cargo kani --only-codegen` beforehand can warm the build; it proves
nothing and must never appear in a command whose result is recorded.

## 4. One exact harness per launch

- **One harness, matched exactly.** Without `--exact`, `--harness` matches substrings: `sum`
  also selects `sum_overflow`. Use the name from the Harness column of `cargo kani list`, and
  select the package and target separately. The launcher passes `--exact --jobs 1`, takes exactly
  one name, and refuses anything that would add harnesses, skip verification or switch checks
  off (`--only-codegen`, raw `--cbmc-args`, a second `--harness`).
- **Serialize at the gate, not only in the lane.** A gate that hands Kani every harness of a
  target in one call shares one deadline and one exit status among them. Iterate instead: one
  bounded launch per harness, one result kept per launch, earlier good results preserved when a
  later one fails, interrupted and never-started harnesses reported separately.
- **One launch at a time per lane.** The log lock enforces it. Solvers are memory-bound; two side
  by side is how a machine ends up with almost none free.
- **Budget memory with headroom.** Peak memory does not travel between machines `[REPORTED]`. We
  write harnesses to at most half the per-solver limit of the machine that gates them.
- **Isolate what the build writes.** Private target directory, writable Cargo home, a snapshot
  of the sources; compare `Cargo.lock` before and after and investigate any drift. Time spent
  waiting on a build lock is not solver time and should not be read as a slow proof.
- **Never rerun a proof whose inputs have not changed.** Key each receipt on the sources the
  harness reaches, the harness, manifests and lockfile, features, bounds, assumptions, Kani and
  solver versions, and flags. Reuse it while the key matches; recheck only what changed or
  failed. A receipt for a model is never promoted to a receipt for the implementation it models.

## 5. Exit 0 is not a pass, and a pass is not a proof until it has failed

Kani printed `VERIFICATION:- SUCCESSFUL` and exited 0 for a harness with an unreachable assertion
and an unsatisfied cover point `[VERIFIED]`. So:

- **Check the result, not the status.** The launcher requires a fresh `--export-json` file that
  names exactly the requested harness, complete and successful, or it exits 65. Keep the command,
  the output and that file as the receipt. A start/end log line is not evidence of a proof.
- **Look for vacuity.** An assertion nothing reaches is reported `UNREACHABLE` and does not fail
  the harness. An over-tight `kani::assume` does this silently: assume enough and everything
  holds. Put `kani::cover!(condition)` on the cases the proof is supposed to include and require
  `SATISFIED` for each; `UNSATISFIABLE` means the proof never considered that case.
- **Plant faults and watch the harness fail.** In a private copy of the exact baseline, with the
  harness held fixed, change the *production* code the row claims to cover: a boundary (`<` for
  `<=`), an arithmetic slip, a dropped guard. Count a fault as caught only when the intended
  assertion of the named harness fails with a counterexample. A build error, a timeout, an
  unwinding failure, an unrelated panic or a failure in some other harness does not count.
  Record each trial in `FAULTS.md`: the diff, the result, the log, the baseline hash. Restore by
  discarding the copy; never `git checkout` over a shared working tree, which also discards
  whatever else was uncommitted there.
- **Survivors are findings about the proofs.** A fault that no harness catches, or that only
  some other row's harness catches, says this row's proof does not cover what it claims
  `[REPORTED]`. We saw one validation mask a missing second check: every fault in the second was
  "caught", by the first. Hold the other inputs valid and vary one boundary at a time. Report
  caught by own harness, caught elsewhere, survived and invalid trial as separate counts that add
  up to the attempts.
- **`#[kani::should_panic]` accepts any panic**, not the one you meant. Use it beside a positive
  harness, never instead of one.

## 6. When a harness will not finish

First say *where* it failed: compilation, a wait on a build lock, symbolic execution, a solver
query, unwinding, or an assertion. A solver error, an unsupported operation, a timeout and a
counterexample need four different responses, and only the last is about your code.

Things worth trying, each to be measured on the machine that gates `[REPORTED]`:

- a per-harness `#[kani::unwind(n)]`. For a simple loop start at the maximum iterations plus
  one; breaks, continues and callees can need more. Keep the unwinding assertions on;
- a frame property (the operation leaves everything outside its target unchanged) proved once,
  and the target's behaviour proved on a small state;
- one arbitrary valid index at a time instead of comparing whole collections;
- passing a computed value in as a parameter, so that the layout logic of a decoder can be
  proved without symbolically executing its checksum;
- keeping formatting, strings and allocation-heavy containers out of the proved path. An
  `unwrap` can drag a whole error-formatting path into the formula; a pure success predicate
  with the error behaviour as its own obligation does not;
- an explicit encoding for an ordering or comparison the backend reports as unsupported.

If you split cases with `kani::assume`, prove that the cases cover the domain. Trying another
solver is a quick experiment, not a plan: diagnose a backend error before changing the formula.

`#[kani::stub(original, replacement)]` needs `-Z stubbing`. Function contracts
(`#[kani::requires]`, `#[kani::ensures]`, checked by `#[kani::proof_for_contract(f)]`, used at
callers through `#[kani::stub_verified(f)]`) need `-Z function-contracts`. Both are experimental,
and both introduce assumptions the report must name.

## 7. What Kani cannot reach, and what to write instead

Kani verifies Rust. It does not verify a script in another language, a user interface, the shell
loop, real time, the durability of a file system or the behaviour of another process. Agents
asked to "prove" those will produce something, and it will be called a proof.

- **Model and compare** (`out-of-reach: Rust model proven, implementation compared on N cases`).
  Write the logic again as a small Rust model, prove the model, then run the real implementation
  and the model over an enumerated grid and require identical output. This proves the model and
  only *tests* the implementation; every link between the two is either proved or stated.
- **Exhaustive finite check** (`exhaustive`): every value or interleaving of a small stated
  domain, in an ordinary test. The domain goes in the row.
- **Replay** of recorded inputs, byte for byte: evidence that a change did not alter behaviour
  on those inputs, and nothing else.

Every report of a pass also says: it holds up to the bounds in the harness (unwind bound, sizes
of symbolic collections); whatever was stubbed or assumed (checksums, hashes, the allocator) is
assumed; and it covers the code reached under `cfg(kani)`, which is not always the code that
ships.

## 8. Disk

Kani build directories are large and there is one per checkout. Before any build or launch
check free space on every file system in use (target, temporary files, logs, Cargo home); the
launcher refuses below 8 GiB. Each lane cleans only its own build directory, never another's.
Share the toolchain between lanes read-only, never the build directory.

**A run cleans up after itself.** The loop of §2 creates `work/` beside `SCOPE.md`, points
`CARGO_TARGET_DIR` and `TMPDIR` into it for every turn, and removes it however the loop ends:
done, capped, refused, failed or interrupted. So:

- Put private copies for planted faults (§5) under `$TMPDIR`; they go with it.
- Before closing a row, copy its receipt (the result JSON, the log, the fault diff) beside
  `SCOPE.md`. Anything left in `work/` or in a fault copy is lost, on purpose.
- Without the loop, set the two variables to a directory of your own and remove it when the last
  receipt is saved, whether the harness passed or not.
- `kill -9` or a power cut skips the cleanup. A `work/` beside an assignment whose loop is no
  longer running is safe to delete.
- Cleanup removes files, never processes: a solver that outlives its turn still ends at the
  limits of §3, and may leave a few files behind until then.

## Before you start a proof run

1. `SCOPE.md` is one table, every row one bounded invariant with one exact harness, sealed, and
   the digest is held where the run cannot write.
2. The loop has a turn cap, a deadline per turn, a launch budget, and stops on `DONE`, a broken
   scope, a quota refusal, an unclassified failure and `STOP`.
3. Every solver launch goes through `bounded_kani.py`, or sets the same limits itself, inside
   whatever real job boundary the machine offers.
4. Memory enforcement on this machine is known: enforced, watched, or refused.
5. `FAULTS.md` is part of the deliverable.
6. Receipts are copied beside `SCOPE.md`; everything else is removed when the run ends (§8).
7. The report gives proven, exhaustive, pending and out-of-reach as four numbers.

## What ships with it

- `scripts/bounded_kani.py`: the launcher of §3 to §5. Standard-library Python, Linux and macOS.
- `scripts/scope_check.py`: `seal` and `check` for the closed list of §1.
- `scripts/proof_loop.sh`: the loop of §2, which removes its own build and temporary files (§8).
- `scripts/selftest.sh`: sees each limit end something (wall clock including a grandchild, CPU,
  memory or an honest refusal, a group orphaned by a killed launcher), each refusal of the
  command line, each way a sealed list can be tampered with, each exit of the loop, and that it
  leaves nothing but the record behind. Needs
  bash and python3, not Kani.

What the self-test cannot show: Kani's own behaviour, a solver wrapper's limit, or a kernel job
boundary. The flags named here were checked against Kani 0.68.0 (CBMC 6.11.0) on macOS, where
three real launches went through the launcher: a harness that passed, a planted fault that was
caught (exit 1), and a partial harness name that exact matching refused `[VERIFIED]`. Kani's
unstable flags move between releases: read `cargo kani --help` on the version you have.

The scripts do not make a worker trustworthy. A worker that can run arbitrary commands can
bypass all three. They are fences for honest runs that would otherwise never end, and their
markers and logs are what a reviewer reads to see whether a fence was climbed.
