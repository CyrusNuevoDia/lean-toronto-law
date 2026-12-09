#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
python3 tools/corpus.py check
python3 tools/enactments.py audit
python3 tools/enactments.py crosscheck
python3 tools/provisions.py check
python3 tools/provision_certificates.py check
python3 tools/companion.py check
python3 tools/schedule_feed.py check
python3 tools/audit_findings.py check
python3 tools/release_chapters.py check
python3 -m unittest discover -s tests -v
lake build
lake build +TorontoCompiled.C349.P1
./tools/check-constraint-audit.sh
axioms="$(lake env lean tests/Axioms.lean && lake env lean tests/ProvisionAxioms.lean && lake env lean tests/CompanionTrust.lean && lake env lean tests/CompiledLaw.lean && lake env lean tests/AnimalRescueSource.lean)"
printf '%s\n' "$axioms"
if grep -Eq 'sorryAx|ofReduceBool|native_decide' <<<"$axioms"; then
  echo "A proof relies on an untrusted shortcut" >&2
  exit 1
fi
exact_lines="$(grep -Ec 'does not depend on any axioms|\[(propext|Quot.sound|Classical.choice)(, (propext|Quot.sound|Classical.choice))*\]' <<<"$axioms")"
test "$exact_lines" -eq "$(grep -h '^#print axioms ' tests/Axioms.lean tests/ProvisionAxioms.lean tests/CompanionTrust.lean tests/CompiledLaw.lean tests/AnimalRescueSource.lean | wc -l)"
python3 tools/test_rescue_mutants.py
lake exe toronto-law audit
lake exe toronto-law repeal-832 20260929 | grep -F 'repeal is effective: false'
lake exe toronto-law repeal-832 20260930 | grep -F 'repeal is effective: true'
python3 tools/provisions.py lookup 27-18.4 > /dev/null
python3 tools/provisions.py citations --target 591-10H --chapter 27 | grep -F 'unresolved_in_captured_chapter'
provision_status=0
python3 tools/provisions.py lookup 591-10H > /dev/null 2>&1 || provision_status=$?
test "$provision_status" -eq 1
calendar_status=0
lake exe toronto-law repeal-832 20260230 > /dev/null 2>&1 || calendar_status=$?
test "$calendar_status" -eq 2
lake exe toronto-law chapter 611 | grep -F 'not linked in this index'
lake exe toronto-law chapter 591 | grep -F 'https://www.toronto.ca/legdocs/municode/1184_591.pdf'
lake exe toronto-law case rabbits-guinea-pigs-retain-ten | grep -F 'Result: TorontoLaw.Finding.exceptionApplies'
lake exe toronto-law case rabbits-guinea-pigs-retain-eleven | grep -F 'Result: TorontoLaw.Finding.triggered'
lake exe toronto-law case turfgrass-length | grep -F 'Result: TorontoLaw.Finding.triggered'
lake exe toronto-law case construction-saturday-0900 | grep -F 'Result: TorontoLaw.Finding.notTriggered'
rescue="$(lake exe toronto-law rescue-fork)"
seven="$(grep -A2 -Fx 'Seven qualifying rescue cats:' <<<"$rescue")"
grep -Fx '  Printed scope: TorontoLaw.Finding.triggered' <<<"$seven"
grep -Fx '  Hypothetical cat reference: TorontoLaw.Finding.exceptionApplies' <<<"$seven"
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
-- A true legal source, but the wrong historical date for this event.
example : TorontoLaw.Temporal.repealEffective TorontoLaw.Temporal.chapter832 20260929 = true := by decide
-- Valid ID paired to the wrong PDF page: proves why ID existence alone is not enough.
example : TorontoLaw.ProvisionCertificates.covers
    TorontoLaw.ProvisionCertificates.chapter591Observed [("591-3.2", 1)] = true := by decide
-- The cap of ten applies even to a keeper who had twelve qualifying originals.
example : RabbitsAndGuineaPigs.assess ⟨.yes, 5, 6, .no, .verified 12 11⟩
    = .exceptionApplies := by decide
LEAN
if lake env lean "$tmp/Contrary.lean" > "$tmp/Contrary.out" 2>&1; then
  echo "A deliberately false rule or locator unexpectedly typechecked" >&2
  exit 1
fi
grep -F 'is false' "$tmp/Contrary.out"

test "$(grep -c 'is false' "$tmp/Contrary.out")" -eq 4
