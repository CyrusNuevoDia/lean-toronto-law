# Cold verifier: Lean Toronto Law

**Goal:** a reader can reproduce a structural audit from City sources and tell
exactly which claims are technically proved, which are interpretations and
which are unverified. The ladder is (1) a few compiled examples, (2) a
source-linked municipal index audit with models, (3) a pipeline that can expose
future source drift without editing the proofs. Deliver rung 2 with a reusable
drift check from rung 3, not a promise of exhaustive formalized law.

## Required checks

1. From a clean Git export, `lean-toolchain` pins the compiler and
   `./tools/verify.sh` builds and exercises the real CLI. No credentials or
   external product dependency. Axioms are audited; no `sorry`, external solver
   trust or custom axioms. Python regression tests must reject duplicate IDs or
   missing required proof references at intake.
2. Trace the exact UTC capture and hashes to both official chapter views.
   Compare every chapter ID across the three parts in each view. Walk the first
   chapter (1), the last (950), and a nonstandard filename/unlinked row (23 or
   611) back to the source. Preserve mismatches as observations.
3. `python3 tools/corpus.py check` compares byte-for-byte regeneration.
   A drift run against the same snapshot must show no changes; changing a
   valid input or duplicating an ID must fail the appropriate check.
4. `lake exe toronto-law chapter 591` resolves both source links;
   `lake exe toronto-law chapter 999999` returns not found. Check § 349-5 and
   § 591-2.3 or § 489-2A against source pages; verify that an inverted boundary
   example cannot satisfy the asserted expected result. Review model assumptions
   and explicit counterexamples, not just theorem names.
5. Code, snapshot metadata, City PDFs and legal conclusions are clearly
   distinguished. No blanket data license, finding of in-force status, legal
   advice, or full-text proof claim.

**Verdict:** report PASS/FAIL per check with counts, paths, and command outputs.
PASS only if every required check passes. More enactment metadata and a third
rule are additional evidence, not substitutes for the above checks.

## Ambitious build brief

```text
Build an independent Toronto municipal-law audit from municipal source bytes.
Reconcile the City's two published chapter views; model selected rules with
explicit scope, exceptions and counterexamples. Keep the audit reproducible
and the result readable. Judge it by a clean Lean kernel build, raw and
normalized source readback, deterministic code generation and adversarial
fixtures, not by calling the entire Code formalized.
```

## Depth verifier for the expanded publication audit

1. From a clean export before declaring success, run the ordinary verifier
   against the previous audit plus the provision and companion layers.
   Generated certificates must match the compact snapshots exactly.
2. Account for every publication denominator explicitly: all 129 chapter
   dispositions, all 128 linked chapter PDFs, all indexed recent amendment
   PDFs, the complete linked 950 schedule manifest, the entire bounded
   reachable zoning HTML graph, and all structured feed template IDs.
3. Reproduce the snapshotted bytes against source digests when the original
   inputs are available. Implement no hidden download in normal tests. Check
   manual PDF destinations and annotated citation pages, a wrong physical
   page, repeated contents, ambiguity, and explicit unresolved cases.
4. Look up several exact source links and compare the real 507-2026
   September 29/30 transition. Try to prove the deliberately false
   date, section locator, and Saturday rule; each must fail.
5. Outside the captured universe, say exactly what was not crawled, parsed,
   or proved. Presence, dates, and Reserved metadata are finite observations,
   not a legal advice engine.
