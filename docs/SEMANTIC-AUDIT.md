# What this audit can prove

The useful goal isn't to put more law in Lean. It's to make every strong
claim independently reproducible, and make a plausible but false claim fail.

| Layer | What the check establishes | What it doesn't |
| --- | --- | --- |
| Compiled text | A captured text can be represented or reconstructed with its recorded structure. | What the text means, whether the capture is complete, or which version governs. |
| Source audit | Pinned records disagree, a locator is unresolved in a named snapshot, or coverage is missing. | That two legal obligations cannot both be met. |
| Semantic model | Given explicit interpretations and scope, a witness meets the modeled constraints, or no witness can. A model can also show two readings differ. | That Lean chose the correct interpretation, that a proposed correction was intended, or that someone complied with the law. |

Code, a reader, or an LLM can nominate a candidate. Report its discovery
separately from its verification. A nonempty evidence string is never a
semantic proof. None of the source-audit rows in [AUDIT.md](../AUDIT.md)
are reported as kernel-proved incompatibilities.

## Reproduce the failure that prompted this check

[21 CFR § 520.441(d)(4)(iii)(C)](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-E/part-520/section-520.441#p-520.441(d)(4)(iii)(C))
and the [FDA amendment as published](https://www.govinfo.gov/content/pkg/FR-2023-03-20/pdf/FR-2023-03-20.pdf#page=24)
give overlapping prohibitions for sponsor 069254. Under the reading that
both apply, the relevant variable is elapsed whole hours after the same
treatment event. The modeled propositions are `t ≥ 120` and `t ≥ 24`.
Lean produces **120** as the least common witness. It also checks that
119 fails. This refutes the claimed infeasibility of the two constraints;
it doesn't decide whether the 24-hour sentence is redundant or meant as
a special rule. Other clauses (including limits on duration of treatment)
aren't constraints on this same elapsed-time quantity.

The [Lean checker](../TorontoLaw/ConstraintAudit.lean) returns a witness with
proofs that it satisfies every bound and is minimal, or a proof that no
value satisfies the conjunction. The [test suite](../tests/ConstraintAudit.lean)
also requires the synthetic opposite-bound case `t ≥ 120 ∧ t ≤ 24` to be
impossible and distinguishes an inclusive from an exclusive boundary.
Verification mutates the 24-hour lower bound to an upper bound and
requires Lean to reject the otherwise unchanged 120-hour test.

```sh
./tools/check-constraint-audit.sh
# Included in ./tools/verify.sh.
```

This is a decision procedure for conjunctive bounds on one natural-number
quantity, not a general legal solver. Don't combine differently scoped
clauses, clocks, parties, dates, units, or versions. Record applicability,
exceptions, and precedence before constructing bounds. Leave unresolved
inputs unresolved. The federal example is a regression test, not a
municipal finding.

## Toronto: a citation that can change a modeled outcome

The printed rescue-group exception in §349-5C names §349-4B, not the
six-cat cap in §349-5B. The [source witness](../tests/AnimalRescueSource.lean)
checks the exact printed line in the pinned Chapter 349 capture. The
[separate model](../TorontoLaw/AnimalRescue.lean) compares the
printed-scope and hypothetical cat-reference readings. It proves exactly
which established facts can make the cat-count outcome flip. Six cats
trigger neither reading; seven qualifying rescue cats with no legacy
exception show a difference. Neither is evidence of a legal contradiction
or permission to keep particular animals.

```sh
lake exe toronto-law rescue-fork
# After ./tools/verify.sh has built the source witness:
python3 tools/test_rescue_mutants.py
```

## Release checklist for new semantic claims

1. Pin the primary source, exact clause and edition or effective/operative
   window. Corroborate important joins and read the signed source where
   available. Keep the words, the proposed interpretation, and the
   theorem separate.
2. State the actor, action, relevant facts and exceptions, normalized
   units, comparison direction, and event being measured. Make a
   competing plausible reading explicit rather than silently correcting text.
3. Show a nonvacuous applicable case. For incompatibility, exhibit the
   scoped constraints and a Lean proof that no solution exists, with
   individual feasibility witnesses so a malformed input can't pass
   as a conflict. A shared satisfying witness rebuts a contradiction;
   differing outcomes under alternative readings are sensitivity evidence.
4. Verify a decision against a separately stated proposition or a
   hand-derived witness. Test both sides of thresholds, exception and
   unknown paths; mutate at least one premise or comparison and require
   a named assertion to fail. Inspect theorem dependencies for proof shortcuts.
5. Report how many clauses were *modeled*, not the corpus size as
   semantic coverage. Keep the remaining interpretation and coverage gaps
   visible. A successful Lean build is not a legal opinion.

## Reuse this review prompt

```text
Take one consequential audit candidate from pinned primary source text.
Record the scope, date, triggering facts, exceptions, and alternate reading.
Encode the meaning as propositions, not strings. Find a satisfying witness,
a proved empty feasible set, or a precisely scoped difference between readings.
Leave unknowns open. Keep the finding label as narrow as the proof.

Pass only if a clean offline Lean build checks the named propositions, a
hand-derived source case agrees, and a plausible wrong mutant is rejected.
Do not claim Lean established the interpretation or modeled unencoded clauses.
```
