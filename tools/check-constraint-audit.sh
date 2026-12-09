#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
model=TorontoLaw.ConstraintAudit
test_file=tests/ConstraintAudit.lean
lake build "$model"
trust=$(lake env lean "$test_file")
printf '%s\n' "$trust"
expected=$(grep -c '^#print axioms ' "$test_file")
actual=$(printf '%s\n' "$trust" | grep -Ec 'does not depend on any axioms|depends on axioms: \[(propext|Quot.sound|Classical.choice)(, (propext|Quot.sound|Classical.choice))*\]$')
test "$actual" -eq "$expected"

# Same input, one sign reversed. The mutated fixture has to fail on the
# unchanged named regression assertion, not on a broken import/syntax.
scratch=$(mktemp -d "${TMPDIR:-/tmp}/constraint-audit.XXXXXXXX")
trap 'rm -f -- "$scratch/Mutant.lean" "$scratch/mutation.log"; rmdir "$scratch"' EXIT
sed 's/\.atLeast (5 \* 24), \.atLeast 24/.atLeast (5 * 24), .atMost 24/' "$test_file" > "$scratch/Mutant.lean"
if lake env lean "$scratch/Mutant.lean" > "$scratch/mutation.log" 2>&1; then
  echo 'The reversed 24-hour comparator unexpectedly passed.' >&2
  exit 1
fi
# Pin the failure to the canary proof line and its false proposition.
canary=$(awk '/^theorem overlappingMinimumsHaveWitness :/{print NR + 1}' "$test_file")
grep -Eq "Mutant\.lean:${canary}:[0-9]+: error: Tactic .decide. proved that the proposition" "$scratch/mutation.log"
grep -Fxq "is false" "$scratch/mutation.log"
printf '%s\n' 'PASS: feasibility, infeasibility, boundary, and sign-reversal checks.'
