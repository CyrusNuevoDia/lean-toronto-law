#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
python3 tools/corpus.py check
python3 tools/enactments.py audit
python3 tools/enactments.py crosscheck
python3 -m unittest discover -s tests -v
lake build
axioms="$(lake env lean tests/Axioms.lean)"
printf '%s\n' "$axioms"
if grep -Eq 'sorryAx|ofReduceBool|native_decide' <<<"$axioms"; then
  echo "A proof relies on an untrusted shortcut" >&2
  exit 1
fi
exact_lines="$(grep -Ec 'does not depend on any axioms|\[(propext|Quot.sound|Classical.choice)(, (propext|Quot.sound|Classical.choice))*\]' <<<"$axioms")"
test "$exact_lines" -eq "$(grep -c '^#print axioms ' tests/Axioms.lean)"
lake exe toronto-law audit
lake exe toronto-law chapter 611 | grep -F 'not linked in this index'
lake exe toronto-law chapter 591 | grep -F 'https://www.toronto.ca/legdocs/municode/1184_591.pdf'
lake exe toronto-law case turfgrass-length | grep -F 'Result: TorontoLaw.Finding.triggered'
lake exe toronto-law case construction-saturday-0900 | grep -F 'Result: TorontoLaw.Finding.notTriggered'
tmp="$(mktemp -d "${TMPDIR:-/tmp}/toronto-law-verify.XXXXXXXX")"
trap 'rm -f "$tmp/Missing.out" "$tmp/Contrary.lean" "$tmp/Contrary.out"; rmdir "$tmp"' EXIT
lookup_status=0
lake exe toronto-law chapter 999999 > "$tmp/Missing.out" 2>&1 || lookup_status=$?
test "$lookup_status" -eq 1
grep -F 'Chapter 999999 is not in either snapshot' "$tmp/Missing.out"
cat > "$tmp/Contrary.lean" <<'LEAN'
import TorontoLaw
open TorontoLaw
-- This deliberately wrong result is rejected by the kernel.
example : ConstructionNoise.assess ⟨.yes, .saturday, false, ⟨540, by decide⟩, .no⟩
    = .triggered := by decide
LEAN
if lake env lean "$tmp/Contrary.lean" > "$tmp/Contrary.out" 2>&1; then
  echo "A deliberately inverted Saturday boundary unexpectedly typechecked" >&2
  exit 1
fi
grep -F 'is false' "$tmp/Contrary.out"
