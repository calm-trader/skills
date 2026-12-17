# skills

[![checks](https://github.com/calm-trader/skills/actions/workflows/checks.yml/badge.svg)](https://github.com/calm-trader/skills/actions/workflows/checks.yml)

Custom [Claude Code](https://claude.com/claude-code) skills. Each directory is one skill: a
`SKILL.md` whose frontmatter tells Claude when to load it, plus any assets that skill needs.

Everything here was written from things that actually went wrong. The rules carry the failure that
produced them, because a rule without its reason gets optimised away by the next person who reads it.

To use one, copy its directory into your project's `.claude/skills/`; see [Using them](#using-them).

## The skills

### [`falsify`](./falsify) — attack every claim until it breaks or survives

Adversarial audit. Not just "is this code correct", but *can this claim even be false*.

**In plain words:** most reviewers read your work and nod. Falsify is the tough but fair teacher
who tries to prove each answer wrong. If it tries hard and cannot, the answer is probably right; if
nobody tried, nobody knows. It asks four questions: is it right, would a test notice if it broke,
does it ever actually run, does it say what "right" looks like, and, for research, is the number real or did the study peek at the data
that was supposed to judge it. It only reads and reports, never edits.

Reviewing a diff finds bugs in code someone wrote. It does not find the defects that **survive**
review, and those are the expensive ones. Each of these passed review, passed CI, and shipped:

| what shipped | why review missed it |
|---|---|
| A guard whose failing branch was unreachable — its one caller passed the literal `true` | the guard's code was correct |
| Three tests that *pinned* the bug they existed to catch | the tests passed |
| A hedge-direction sign inverted since the file was written | no convention said which sign meant what, so the sentence could not be wrong |
| A capture pipeline dead for ten days behind a healthy-looking page | every function was correct; nothing called them with real data |
| A module with complete unit tests and zero production rows | 100% of its tests passed |

What it does differently:

- **Refutes its own findings** — a finding survives only if a skeptic cannot kill it.
- **Refutes the all-clears too**, using a *different search modality* than the one that produced
  them. Symbol grep said no callers? Try path strings, string-keyed dispatch, config, DI, generated
  code.
- **Proves guards by breaking them.** Invert the condition, run the test; if it still passes, the
  test is decorative and is reported at the severity of whatever it failed to guard.
- **Asks whether a row appeared.** Static reachability answers "could this run"; the expensive
  question is "has it ever run".
- **Findings first, emitted incrementally**, and a run ending with no verdict counts as FAIL rather
  than clean — because a silent run and a clean run must never look the same.
- **Audits research, not just code** (§8). Look-ahead by prefix test, holdout seals attacked on a
  decoy copy until they refuse, frozen hashes that must cover every input, and the run replayed
  against the plan written before it. Findings are timed: one that lands after the data it
  protects has been read can only relabel a result, never rescue it.

Read-only. It never edits, stages, or commits.

Ships with its own checks, because a skill about unfalsifiable claims should not make them about
itself: `scripts/check_report.py` reads a report's `FALSIFY:` last line and reports every way it
disagrees with the body (a missing verdict, an echoed template, a label that contradicts its own
severity × confidence); `fixtures/` is a small target with one planted defect per claim kind and a
committed answer key, so a change to `SKILL.md` is measured rather than argued; `MEASUREMENTS.md`
is the record of what was measured, and `ATTRIBUTION.md` tags every rule `[measured]`, `[reported]`
or `[untested]`. `check-falsify.sh` at the repository root reports which merged changes an installed
copy is missing, and whether the files around it cite the right sections.

Borrows three of its best rules from
[`mcarlssen/claude-adversarial-review`](https://github.com/mcarlssen/claude-adversarial-review) (MIT)
and says exactly which, in [`falsify/ATTRIBUTION.md`](./falsify/ATTRIBUTION.md). MIT.

### [`auto-evolve-agentic-system`](./auto-evolve-agentic-system) — build an agent and keep improving it, honestly

For any agentic system: an operations agent that takes actions, a coding agent, a data-pipeline or
extraction agent, a research or sales agent. It covers the first version, every improvement cycle
after it, comparisons between versions or rival systems, and running it in production.

**In plain words:** an agent that is tuned against the same test it is graded on will always look
like it is getting better. This skill keeps the tests the builder never sees locked away, counts
every time anyone looks at them, and only believes a gain that shows up on tests written by people
(or models) the builder never worked with.

Each cycle does four working steps:

- **Experts seed the data.** A stakeholder panel (or labelled model personas when no person is
  available) writes seed cases and personas; a separate sealed side writes nothing the builder
  can read.
- **A writer swarm expands it.** Many fresh small-model contexts fill a persona × scenario ×
  style × step grid, deduplicated, labelled by the generator, with a 150-item human-checked sample.
- **Error analysis names the next fix.** Open coding, a failure taxonomy counted by segment and
  step, classes ranked by share × fix rate / cost.
- **Classification climbs a ladder.** Rules, then a classifier, agreeing learners, calibrated
  thresholds, an LLM: one rung per version, with rules as the safety floor.

And the guardrails that keep the numbers honest:

- **Sealed banks with a look budget.** `scripts/seal.py` keeps a hash-chained, mirrored ledger of
  every run; per-item information from a sealed bank is a logged probe that taints it.
- **Safety is a gate, not points.** No new safety miss against the base, ever; no irreversible
  effect while a harm signal is unresolved.
- **The unit of evidence is the writer and the cluster**, not the episode. `scripts/noise.py`
  gives cluster-aware intervals, paired and family tests, "not worse" checks and alpha spent
  across cycles.
- **Two keep routes, labelled differently:** proven on pooled held-out data, or kept on mechanism
  (a named root cause, not worse anywhere, and a gain on a fresh targeted bank written after the
  candidate froze).
- **Fair comparison** (`scripts/compare.py`): two numbers sit side by side only when they come
  from the same fresh episodes.
- **After launch:** readiness review, staged rollout, traces, incidents and drift checks
  (`scripts/drift.py`) feed the next cycle.

Two hypothetical walk-throughs (an operations agent and two coding agents) are in
`references/worked-example.md`. The scripts are standard-library Python 3.10+ with their own tests,
and went through several rounds of adversarial review whose reproductions are pinned as tests.
Pairs well with [`falsify`](./falsify) for the "falsify the last diff" step. MIT.

### [`tradingview-chart-reading`](./tradingview-chart-reading) — read a live chart without being misled

For getting indicator values, OHLC and a study inventory off a saved TradingView layout. Separate
from the backtesting skill because it loads on a different cue: reading a chart, not writing a
strategy.

The things that cost time to learn:

- **A blank chart is almost never a broken chart** — it is a hidden-tab bug. Six plausible fixes do
  not work; making the tab active does. Ships `tv-tab-watchdog.sh`, which must be stopped when you
  finish because it closes the operator's own chart tabs while it runs.
- **Read the Data Window, not the legend.** On the account this was established against, the legend
  renders only the price source even with four studies loaded. And the Data Window is
  *cursor-anchored*, so its Date header is part of the reading — during market hours the last bar is
  the **forming** one.
- **Some studies cannot be read at all.** A box-drawing study has no plotted series and contributes
  nothing to the Data Window. Reading zero rows for it is the correct result, not a failure.
- **Two instances of one study are indistinguishable** — neither panel exposes the length. Report
  them positionally rather than inventing "TEMA(9)". Prefer a multi-plot study, whose plots are
  named, over N copies of a single one.
- **Never save, and never touch a broker panel or an account modal** — including on sites you were
  not sent to.

### [`tradingview-backtesting`](./tradingview-backtesting) — what actually goes wrong on TradingView

Operational knowledge for backtesting Pine Script strategies and driving TradingView in a browser:
the cost model, lookahead traps that survive validation, Deep Backtesting behaviour, per-instrument
data retention, Strategy Tester quirks, and what TradingView fundamentally cannot backtest.

Its unifying lesson: **TradingView will nearly always give you a plausible number.** It rarely
errors. It silently produces a believable, wrong result — a stale script, a synthetic fill, a blind
counter, an uncosted trade. Assume every number is wrong until a specific check says otherwise.

Findings are tagged `[VERIFIED]` (observed directly), `[AUDITED]` (established from code or docs, not
demonstrated), or `[REPORTED]` (asserted by a reviewer, not reproduced) — so the reader knows what is
evidence and what is belief.

Ships `tv-tab-watchdog.sh`, which fixes the blank-chart bug that is really a hidden-tab bug: a tab
created by browser automation is never the active tab, so `document.visibilityState` stays `hidden`
and TradingView never sizes its canvases. Six plausible fixes do not work; making the tab active
does.

Also ships a small token-efficiency kit for the browser operator: `references/operator.md` (the
runbook an operator loads instead of the whole skill), `scripts/tvkit.js` (one-call page-state and
Strategy Tester report checks), `scripts/split_trades.py` (split one exported trade list into windows
offline), `scripts/validate_result.py` (arithmetic checks on a result record) and `scripts/selftest.sh`.

### [`supervision`](./supervision) — a team of advisors, and the protocol that makes them fire

Six supervisor subagents and an independent verifier, plus the operating rules that decide when each
one is consulted. The agents ship in [`supervision/agents`](./supervision/agents) as assets of the
skill.

A team of advisors is inert without a protocol. Six well-written supervisors that nobody consults,
and a verifier whose verdict is advisory, produce exactly the same output as having neither. Every
rule here was added *after* the failure that made it necessary:

- **`supervisor-product` runs BEFORE the work**, not after three failed attempts, because its job is
  to stop work that should not start. It has **no tools on purpose** — "if any line needs a fact I
  did not give you, ask me; that gap is a finding, not a blank to fill" only holds if the gap cannot
  be quietly closed by reading the repo. It returned *sharpen* on a broker integration and was right:
  the benefit being claimed was separable from the mechanism being bought, at a tenth of the cost.
- **At most four checks per verification.** If a task needs more than four, it is two tasks. Six
  changes in one commit cannot be verified in one pass, by construction.
- **No verdict counts as FAIL.** A run ending without an explicit `VERDICT:` line has told you
  nothing, and treating "it didn't complain" as a pass is how a gate becomes a ritual. Re-invoke
  once; then block the task if it touches a guarded path, because builder self-verification is not
  independence.
- **Do not take a supervisor at face value.** They are confident and sometimes wrong. One architect
  claim about a gameable counter did not reproduce when constructed — and checking it surfaced a
  *different*, real divergence that accepting the claim would have hidden.
- **A guardrail test must be seen to fail.** Break the thing it guards, watch it go red, restore.
  This applies to the verifier itself: a long run of PASS verdicts that never caught anything means
  it is quieter, not better.

`supervisor-evals` loads [`falsify`](./falsify) and is much weaker without it — install both.

`supervisor-quant` is options dealer-positioning expertise rather than a supervisory stance, and is
the one agent here that does not travel. In a project that is not about markets, delete it or replace
its body with your own domain's ground truths; the reusable part is the shape — a domain expert that
states its conventions and refuses to guess.

The agent files are byte-identical to the ones in the project they came from, and a test there
enforces it. A genericised copy, edited for publication and never actually run, is precisely the
failure `falsify` exists to catch.

### [`kani-proof-runs`](./kani-proof-runs) — proof work that ends

For running [Kani](https://github.com/model-checking/kani) (the Rust model checker) with coding
agents: opening a proofs lane, delegating a batch of harnesses, or working out why a proof run
has been busy all night.

**In plain words:** a model checker will think about one question for as long as you let it, and
an agent told to "prove things" always finds one more thing worth proving. Left together
unattended, two proof lanes made 78 attempts in one night and ran an agent quota dry, while
thirteen solver processes sat far past their limit where no agent in the fleet could see or stop
them. This skill is the fences:

- **A closed list, sealed before the first turn.** Rows, not a topic. A run changes statuses; it
  never adds or rewords a row. A defect found on the way is one line to the integrator, not a new
  night. `scripts/scope_check.py` seals the list and refuses a changed one.
- **A loop that counts.** `scripts/proof_loop.sh` runs only while rows are open, stops at a cap
  that a restart cannot reset, and stops on a quota refusal instead of sleeping and resuming
  unattended.
- **Limits fixed before launch.** `scripts/bounded_kani.py` forks a guard that owns the process
  group and ends all of it at the deadline even if the launcher is killed, sets a CPU limit every
  descendant inherits, passes Kani its own timeout, and refuses to start where a memory limit
  cannot be enforced rather than logging one that is not applied. The log lock is the lease, so
  nothing ever waits for someone to confirm that a process has exited.
- **One exact harness per launch, and exit 0 is not a pass.** Kani exited 0 for a harness with an
  unreachable assertion and an unsatisfied cover point. The launcher requires a result file that
  names the harness, complete and successful.
- **A proof is not a proof until it has been seen to fail** on a planted fault, counted only when
  the intended assertion fails.
- **Honest labels.** Proven, exhaustive, pending and out-of-reach are four numbers, and what
  Kani cannot reach gets a model-and-compare, not the word "verified".

The first draft was reviewed adversarially by the agent that had run the proofs. Its verdict was
"do not ship": the memory limit was not enforced on macOS, a stale-timestamp rule could admit a
second job, and several numbers were not in the logs. The scripts here are the hardened ones and
only the numbers the logs support remain. `scripts/selftest.sh` sees every limit end something,
including a group orphaned by a killed launcher. It needs bash and python3, not Kani. MIT.

## Using them

Copy a skill directory into a project's `.claude/skills/`:

```bash
git clone git@github.com:calm-trader/skills.git
cp -r skills/falsify /path/to/project/.claude/skills/
```

Claude loads a skill when the work matches its frontmatter `description`, or on request by name.

`supervision` also carries subagents, which live in a different directory:

```bash
cp -r skills/supervision /path/to/project/.claude/skills/
mkdir -p /path/to/project/.claude/agents
cp skills/supervision/agents/*.md /path/to/project/.claude/agents/
```

A project-level `.claude/agents/<name>.md` takes precedence over every other source of that agent, so
if one of these seems not to apply, look for a local file with the same name first.

## Checking them

`falsify`, `supervision`, `tradingview-backtesting`, `auto-evolve-agentic-system` and
`kani-proof-runs` ship self-checks. Run them all with:

```bash
./check-all.sh
```

It needs bash, python3 and node, changes nothing, and runs in under a minute. CI runs the same script on
every push and pull request.

## Writing more

Two conventions worth keeping:

1. **Every rule carries the failure that produced it.** "Never do X" gets ignored; "never do X, it
   cost ten days and here is the signature" does not.
2. **Tag what is evidence and what is belief.** A skill that cannot tell you which of its claims were
   actually observed will eventually be trusted about something nobody checked — which is the exact
   failure `falsify` exists to catch.
