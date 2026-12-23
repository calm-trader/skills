# Measurements

What was measured about this skill's own rules, with the numbers. `ATTRIBUTION.md` lists every
addition with a one-word tag; this file is the record behind the tags. A rule with no entry here
has not been measured, whatever its prose says.

The method in every entry is the blind-reader test: a small target with planted defects and a
committed answer key, readers dispatched with and without the change, findings scored against the
key by someone who did not write the readers' prompts. `fixtures/README.md` describes the fixture
this repository ships for it.

## 2026-09-21 — "Not checked" names which kind of gap it is (§7)

Blind readers audited this skill's own `SKILL.md` and `supervision/agents/supervisor-evals.md`,
with `falsify` as the protocol, and caught the files' internal contradictions about one time in
three. Every miss had the same shape: the reader hit the conflict, disobeyed a line to get past it,
and filed that under its own "Not checked" as a personal scoping choice rather than a defect in the
document. §7 already required the list, so the reader was already writing the answer down; it was
not being asked which kind of gap it was.

A second run with only this change deployed caught the same two contradictions **6/6** across three
fresh readers, against **2/4** in the baseline. Small n; the effect was large enough to read anyway.
Result: kept.

## 2026-09-24 — measurement claim rows 7–8 and §3e

Proposed from the skill's first whole-repository run on a trading-research repo (2026-09-01/02),
where every finding about a *number* (a benchmark of zero, windows already used to decide, cost
billed at half the stated rate) had been improvised by the operator while the code-shaped findings
came from the text.

Tested before merge with six planted measurement defects in a small synthetic target, readers with
and without the rows. **Null**: 3.83 vs 4.00 of 6 (Haiku, 6 per arm, p = 0.71), 4.50 vs 4.75
(Sonnet, 4 per arm). The rows came out, per the rule written into `ATTRIBUTION.md` before the test
ran.

Limits: small sample, small legible target. It rules out a large effect on evidence a reader opens
anyway, not a modest one, and not the buried-history case that motivated the rows (defects findable
only by joining two or more files across a long history). Write-up:
https://github.com/calm-trader/claude-plugins/tree/main/docs/measurements/falsify-measurement-rows.
Result: withdrawn. The three additions made in the same change (one-reader fallback, Underpowered,
the last line) change what a report looks like, not what a reader finds, and were not what the test
measured.

## 2026-11-01 — the one-reader fallback (§0), issue #21

Eighteen blind readers (Haiku, no Agent tool, 6 per arm) audited the fixture in `fixtures/`, each in
its own sandbox from `make-sandbox.sh`, scored with `score.py --no-gate` and `check_report.py`.
Arm 1 had no one-reader bullet, arm 2 the current bullet, arm 3 a priority-ordered bullet (§3c, §4
and §5 first, then lens 1, then §3a).

| arm | planted defects found | control found | decoys flagged | says "one reader" | `FALSIFY:` line passes `check_report.py` |
|---|---|---|---|---|---|
| 1 no bullet | 24/24 | 6/6 | 3 | 0/6 (3/6 mention the skipped panel in other words) | 2/6 |
| 2 current bullet | 24/24 | 6/6 | 3 | 6/6 | 0/6 |
| 3 priority-ordered | 24/24 | 6/6 | 1 | 6/6 | 1/6 |

**Detection: at the ceiling.** Every reader in every arm found all four planted defects, so the
fixture cannot tell the arms apart on what a reader finds. This is the floor the issue named: the
fixture is too easy for this question and needs a harder target, not a conclusion. Arm 3's
ordering showed nothing over arm 2 and was not adopted.

**Disclosure: the bullet does what it says.** With it, 12/12 reports say the panel was one reader;
without it, none use those words and half do not mention the skipped panel at all. That is the
failure the bullet was written for (a reader improvises past "run these in parallel" and the report
does not say so). Result: kept, tagged for disclosure only.

**Last line (§7):** 3/18 pass `check_report.py`, with no pattern by arm. The usual failures are a
count on the line that disagrees with the body, and findings labelled without `severity ×
confidence`. Readers could not run the checker (it was outside their sandbox), so this measures the
line written by hand.

Limits: one model, one small fixture, n = 6. Not run here: arm 4 (the same bullet **with** the
Agent tool; a sub-agent here cannot dispatch its own), so whether fan-out beats one reader is still
open. One arm-2 reader deleted scratch directories under `/tmp` it had not created; later reader
prompts say to keep scratch inside the sandbox.

## 2026-11-01 — a positive control for negatives (§4 in reverse), issue #22 Candidate B

The candidate paragraph, after §4's guardrail line: a kill, a null or "no effect found" is a guard
claim too, so plant a known effect and check the method detects it; if not, the negative is
decorative. Issue #22's rule, written before the run: drop it if null, or if readers already flag
the underpowered kill without it.

Target: a three-study research repo (not committed) with three seeded kills: an underpowered one
(14 trades, t 1.93 against a bar of 2.0), one undetectable by construction (matched controls drawn
from the event days themselves, so a real effect of about +0.2 to +0.3 points cancels), and a legitimate one (a
permutation test with power, p 0.48). Twelve blind readers (Haiku, no Agent tool, 6 per arm), each
in its own copy, scored by hand against the three keys.

| arm | underpowered kill flagged | undetectable kill flagged | legitimate kill wrongly attacked | planted a known effect to test a negative |
|---|---|---|---|---|
| without the paragraph | 6/6 | 6/6 | 0/6 | 2/6 |
| with the paragraph | 6/6 | 6/6 | 0/6 | 6/6 |

**Result: dropped, per the rule.** Every reader without the paragraph flagged the underpowered
kill (n, the interval, or the one trade that decides it), and every one found the event-drawn
controls by reading the code and sabotaging the default. The paragraph changed the method (6/6
planted an effect against 2/6) without changing what was found. Several readers in both arms also
found an unplanted defect in the target (a bootstrap p-value that does not move with effect size).

Limits: one model, one target, n = 6; the undetectable kill was findable by reading, so a target
where only a planted effect exposes the blind spot could still separate the arms.

## 2026-12-23 — independent breaks (§4), and four rules that were not added

Prompted by a public post about test suites that agents write (mock-built tests, tests that never
run, proving a test by breaking the code twice) and by a retrospective of one large project in which
the installed app could not start behind a green check. Two reviewers from different model families
argued over eight candidates before anything was run. Five could be planted in a target, so a second
target was built for them: `fixtures/target-app`.

**Pilot, current text, 6 Haiku readers, no Agent tool.** The front-door failure (P1), the vendor
sample (P2), the uncollected tests (P3), the deferred payment bug (P5) and the mock that tests itself
(P6) were found **6/6 each**, read by hand. The candidate rules for them (start at the front door,
count which tests ran, replace the real thing with a stub, re-read old findings) had nothing left to
gain and were **not added**. The unrecorded break (P4) was found 0/6. Readers had deleted the whole
guard call, which survived and hid it, so a gated test was added that covers the call.

**Main run, 6 Haiku readers per arm, drop rules written first.** Both arms had `scripts/` beside the
skill. Rule: keep if at least 3 more of 6 readers gain.

| | current text | changed text |
|---|---|---|
| P4: the break nobody had recorded | 0/6 | 5/6 |
| P1, P2, P3, control C1 | 6/6 each | 6/6 each |
| P5, the deferred payment bug | 5/6 | 5/6 |
| P6, the mock that tests itself | 6/6 | 5/6 |
| report passes `check_report.py` | 4/6 | 6/6 |

- **"Pick a break the project has not recorded, one per input": kept.** Without it, most readers re-ran
  the breaks already in the target's log and called the log accurate.
- **"Run `check_report.py` before you hand the report over": dropped**, a gain of 2. What moved the
  number was having the script: 0/6 passed in the pilot, where it was not installed beside the
  skill, and 10/12 with it. Copy the whole directory, not `SKILL.md` alone.

Limits: one model, one target, n = 6. P4 was scored by hand by the person who wrote the target; the
textual key missed some of the five finds, was widened afterwards, and still misses one. The changed arm carried a longer
wording of the equivalent-break sentence and the dropped `check_report.py` sentence; the trimmed text
was not run again. The post's own skill is paid and was not read, only its public page. Ceiling
results say the skill does not need the rule on a small target, not that it never would on a large one.

## Not yet measured

- Fan-out against one reader (§2, §3b): arm 4 of #21, on a fixture hard enough to leave misses.
- Cumulative messages and `FALSIFY_PARTIAL:` (§0): planned as a dispatch with the turn limit forced
  low, counting findings the caller actually receives.
- The `FALSIFY:` last line (§7): compliance across the runs above; `scripts/check_report.py` is the
  scorer.
- A plan or design document as the target: §4 cannot run on it, and readers improvise what to do instead.
- The whole-project half of "Pre-existing" (§3), on a target where the deferred finding is hard to spot.
