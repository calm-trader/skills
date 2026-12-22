#!/usr/bin/env bash
# Run one agent turn at a time, but only while a sealed list has open rows.
#
#   SCOPE_SHA256=<digest printed by `scope_check.py seal`> \
#   proof_loop.sh <SCOPE.md> <max-runs> -- <command that does ONE bounded agent turn>
#
# One fresh directory per assignment, owned by whoever assigns the work. The loop claims it
# once (it creates logs/); a second start, or a restart after any stop, is refused, so a
# restart cannot hand out a fresh cap. A new assignment is a new directory and a new decision.
#
# It stops, and says why in a marker file beside SCOPE.md:
#   DONE         no row is open                                        exit 0
#   SCOPE_BROKEN the list or its seal changed, or cannot be read       exit 2
#   USAGE_LIMIT  the provider refused the turn for quota               exit 3
#   CAPPED       <max-runs> turns were used and rows are still open    exit 4
#   STOP         someone created the file STOP                         exit 5
#   FAILED       a turn failed for a reason nobody classified          exit 6
# It never sleeps and retries. A loop that waits out a quota and then carries on unattended
# resumes at full speed exactly when a person wanted to decide what to spend it on.
#
# It cleans up after itself. Each turn gets CARGO_TARGET_DIR and TMPDIR inside work/, a
# directory this loop creates beside SCOPE.md and removes however it ends (only kill -9 or a
# power cut leaves it behind). Nothing else is ever removed: logs/, the marker, SCOPE.md and any
# receipt copied beside it stay. A work/ that already exists is refused, because it is not ours.
#
# Quota: the command should exit 3 when the provider refuses for quota (map the provider's
# structured error in a small wrapper). As a fallback only, the last 20 lines of a FAILED
# turn are matched against known refusal messages; the whole log is never searched, because
# a log that begins with the prompt contains whatever the prompt says.
set -u
usage() { sed -n '2,6p' "$0" >&2; exit 64; }
[ "$#" -ge 4 ] && [ "$3" = -- ] || usage
scope=$1
max=$2
shift 3
[[ "$max" =~ ^[1-9][0-9]{0,8}$ ]] || usage
here=$(cd "$(dirname "$0")" && pwd) || exit 2
dir=$(cd "$(dirname "$scope")" && pwd) || exit 2
logs="$dir/logs"
umask 077
n=0
stop() {
  printf '%s attempts=%s cap=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$n" "$max" > "$dir/$1" || exit 74
  echo "proof_loop: $1 after $n runs ${3:-}"
  exit "$2"
}
check_stop() {
  [ ! -e "$dir/STOP" ] || exit 5
  [ ! -e "$dir/USAGE_LIMIT" ] || exit 3
  [ ! -e "$dir/SCOPE_BROKEN" ] || exit 2
  [ ! -e "$dir/FAILED" ] || exit 6
  [ ! -e "$dir/DONE" ] || exit 0
  [ ! -e "$dir/CAPPED" ] || exit 4
}
check_stop
# Atomic, single-use claim. Interrupted or concurrent controllers cannot reset a cap.
mkdir "$logs" || { echo 'proof_loop: assignment already claimed or inaccessible' >&2; exit 75; }
work="$dir/work"
mkdir "$work" || { echo 'proof_loop: work/ already exists beside SCOPE.md; it is not mine to remove' >&2; exit 75; }
trap 'rm -rf "$work" || echo "proof_loop: could not remove $work" >&2' EXIT
mkdir "$work/target" "$work/tmp" || exit 74
export CARGO_TARGET_DIR="$work/target" TMPDIR="$work/tmp"
pattern='hit your usage limit|usage limit reached|rate_limit_exceeded|insufficient_quota|429 Too Many Requests'
while :; do
  check_stop
  summary=$(python3 "$here/scope_check.py" check "$scope" 2>&1); state=$?
  [ "$state" = 0 ] && stop DONE 0 "$summary"
  # An interpreter error may also exit 1. Require the checker's positive open count.
  if [ "$state" != 1 ] || ! [[ "$summary" =~ ^rows\ [0-9]+.*\ open\ [1-9][0-9]* ]]; then
    stop SCOPE_BROKEN 2 "$summary"
  fi
  [ "$n" -ge "$max" ] && stop CAPPED 4 "$summary"
  check_stop
  n=$((n + 1))
  log="$logs/run-$n.log"
  echo "proof_loop: run $n of at most $max · $summary"
  (set -C; exec "$@" > "$log" 2>&1 < /dev/null)
  code=$?
  if [ "$code" = 3 ] || { [ "$code" != 0 ] && tail -n 20 "$log" | grep -qiE "$pattern"; }; then
    stop USAGE_LIMIT 3 "exit $code"
  fi
  [ "$code" = 0 ] || stop FAILED 6 "exit $code"
done
