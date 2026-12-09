# Working on Lean Toronto Law

This repository independently audits Toronto's published by-law material. It
is not an official consolidation, legal authority, or compliance engine. Start
with [the README](README.md) and [the acceptance checks](GOAL.md). Read the
relevant audit before changing extraction or proofs:

- [Reviewed findings and candidate queues](AUDIT.md).
- [Chapter indexes and drift](docs/AUDIT.md); [archive ID history](docs/ENACTMENTS.md).
- [Municipal Code PDFs, section locators, and citations](docs/PROVISIONS.md).
- [Separate zoning and traffic publications](docs/COMPANION.md).
- [Compiled Lean text, source replay, and limits](docs/COMPILED-LAW.md).
- [Handwritten Lean models and assumptions](docs/MODELS.md).

## Keep evidence and claims separate

- Follow official City sources. Record the exact URL, retrieval time, byte
  count, and SHA-256 as appropriate to the layer. Record the physical PDF page
  or exact HTML anchor and the edition or section context when known. Check
  representative locators against the original rendered source, including
  confusing contents/body matches and at least one negative case.
- Preserve conflicting titles, missing links, Reserved labels, ambiguous
  destinations, and out-of-scope cases. Do not guess missing data, silently
  fix a printed citation, or describe a candidate as defective law. Document
  the denominator, extraction grammar, and exclusions for each reported count.
- A posted listing, captured bytes, enacted date, effective date, and the law
  applicable to a situation are distinct. For a dated claim, cite the exact
  enacted source clause and test both sides of its effective boundary.
- State precisely what is from the publisher, what a parser observed, what
  Lean proves about the finite data or model, and what requires interpretation
  or is unknown. Do not claim legal currency, validity, parcel applicability,
  comprehensive historical coverage, or blanket City licensing.

## Develop and verify

- Use the Lean toolchain in `lean-toolchain`, Python 3.10+, and standard
  libraries. Keep ordinary checks offline. If you
  change the body compiler, run it on the exact pinned PDF captures and verify
  a real multi-page query with `python3 tools/compile_law.py --inspect 349-5`.
  A verified shard elaborates in Lean and reconstructs the corresponding
  Poppler layout exactly. Keep independent replays in the Git-ignored
  `.source-cache/compiled-law/` directory. The maintainer-authorized
  `TorontoCompiled/` release contains only generated Lean source and a source
  manifest. Run `python3 tools/release_chapters.py verify` after changing it.
  Expect an initial Elan toolchain download on an unprovisioned machine.
  Source refresh and raw replay may
  also require Poppler and QPDF; use the layer-specific flags in the audits.
- Do not edit generated `TorontoLaw/Generated.lean`,
  `TorontoLaw/ProvisionCertificates.lean`, `TorontoLaw/CompanionZoning.lean`,
  or `results/audit.json` by hand. Use the corresponding `generate` or
  `generate-lean` command from `tools/corpus.py`,
  `tools/provision_certificates.py`, or `tools/companion.py` after reviewing
  the input change. Preserve deterministic output and stable ordering.
- Use [the reproduction prompt and script](docs/REPRODUCE-PROMPT.md) to
  keep raw publisher inputs outside Git. Do not bypass access restrictions,
  commit the cache, or replace a missing source with an unofficial copy.
- For a data refresh, capture into a non-repository scratch directory, compare
  against the pinned snapshot, and review discrepancies before promotion.
  If the original bytes are available, run the relevant `replay` command.
  Different source bytes are drift, not a successful replay. Say which inputs
  and scope you verified and which you could not reproduce.
- Do not add `sorry`, `admit`, custom axioms, external proof oracles, or
  `native_decide`. Add substantive claims to the relevant axiom-audit test and
  pair changed boundary cases with a rejected false result. Do not replace a
  kernel check with a Python assertion; each tests a different link in the
  evidence chain.
- For a reviewed finding, preserve its stable ID and exact printed citation.
  Keep documented status separate from extraction outcomes. If the tracked
  evidence changes, inspect `python3 tools/audit_findings.py report` and recheck
  the publisher before updating `results/findings.json`.
- Run `./tools/verify.sh` from a clean checkout and exercise the actual
  `lake exe toronto-law` or Python command affected by the change. Include
  generated-data checks, negative fixtures, and any justified coverage change
  in your handoff.

## Keep the repository shareable

- Keep the checked-in full chapter text limited to the maintainer-authorized
  release. Do not add other publisher text, raw City PDFs/HTML, full export
  rows, city logos, or parcel/staff/account records to Git.
- Review the staged diff and outgoing history for third-party material,
  generated build files, local or personal paths, credentials, and raw
  captures. Keep `.lake/`, local caches, and raw replay sources out of Git.
- Preserve [the source-rights notice](NOTICE.md) and the separate open-data
  attribution for the traffic schedule feed. Do not grant or extend a license
  for the project's code or source material without maintainer approval.

## Semantic audit release bar

Follow [the proof contract](docs/SEMANTIC-AUDIT.md). Record the source and
the translation separately. For a claim of incompatible modeled rules,
require a common applicable case, a kernel-checked no-solution claim, and
tests that reject a nearby wrong result. A plausible reading, a present
citation, or an evidence string cannot stand in for any of these. Keep
counterexamples, legal uncertainty, structural defects, and coverage gaps
in separate categories.
