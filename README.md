# Lean Toronto Law

A reproducible audit of two official Toronto Municipal Code indexes, a separate
37,151-record City by-law archive inventory, and three source-linked Lean 4 models. The index tells us what Toronto links; the
proofs tell us what precisely stated models do. Neither tells us what the law
requires in a particular case.

## See it in a minute

With [Elan](https://github.com/leanprover/elan), Python 3.10+ and Git installed,
run from this repository. Elan reads the pinned Lean 4.33.1 toolchain; there are
no Mathlib, Python package or runtime network dependencies. First toolchain
installation may require network access.

```sh
lake build
lake exe toronto-law audit
lake exe toronto-law chapter 832
lake exe toronto-law chapter 611
lake exe toronto-law amendment 131-2026
lake exe toronto-law case construction-saturday-0859
lake exe toronto-law case construction-saturday-0900
python3 tools/enactments.py lookup 507-2026
./tools/verify.sh
```

Offline regeneration/check: `python3 tools/corpus.py generate` /
`python3 tools/corpus.py check`. For machine-readable results, read
[`results/audit.json`](results/audit.json) or run `python3 tools/corpus.py audit`.

## What the snapshot shows

Both Toronto's [City Clerk chapter index](https://www.toronto.ca/legdocs/bylaws/lawmcode.htm)
and the [public Municipal Code index](https://www.toronto.ca/city-government/by-laws-municipal-code/municipal-code/)
listed the same 129 chapter IDs (41 administrative, 79 general, 9 traffic and
parking) in the December 9, 2026 UTC capture. The Clerk view showed 83 recent
amendment links; the public view showed 97. There were 12 chapter rows with at
least one different field.

- **611** is listed without a chapter PDF by either view. Both do list By-law
  1513-2025 as a related amendment. [That by-law, § 2](https://www.toronto.ca/legdocs/bylaws/2025/law1513.pdf#page=1)
  states a May 1, 2027 coming-into-force date. The unlinked label alone tells
  us neither why the link is missing nor when the chapter applies.
- **219** has a working chapter PDF link on the Clerk index and none on the public index.
- **832** is labelled *Reserved* by the Clerk and *Videotape Stores, Licensing*
  by the public index. The [linked chapter PDF](https://www.toronto.ca/legdocs/municode/1184_832.pdf)
  says Reserved; [By-law 507-2026, §§ 2–3](https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf#page=2)
  names the repeal and its September 30, 2026 effective date. That is stronger
  evidence than a table title, not a general current-law guarantee.
- **24 recent amendment links** on the public index have a displayed 2027 year,
  past the capture year and absent from the Clerk form's annual search bounds.
  The project records the actual labels and links; it does not infer future
  enactment, the meaning of the date, or whether the documents exist or apply.

The [Clerk by-law lookup form](https://www.toronto.ca/legdocs/bylaws/lawlists.htm)
observably supplies 29 annual number bounds, from 1998 through 2026. These
bounds are **not enactment counts** or evidence of continuous numbering. The
separate [enactment archive inventory](docs/ENACTMENTS.md) has **37,151 listed
by-law IDs**, 1998–2026, of which nine are visible without a document link. All
83 Clerk chapter amendment links and all 73 public links inside that year span
match archive IDs and document paths. The 24 public 2027 links are outside the
archive scope, not counted as broken links. The archive is metadata, not the
text of every enactment. Traffic schedules, zoning texts, repeals, exceptions,
PDF hyperlinks, and intergovernmental legal dependencies are not exhaustively
modelled. Chapter 950's schedule note points to the separate
status registry. No City affiliation.

## Three proof surfaces

| Model | Primary source | What the proofs show |
| --- | --- | --- |
| Dwelling-unit dog limit | [Chapter 349, § 349-5A/C/D](https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=9) | Under the supplied facts, 3 counted dogs do not trigger the selected cap; 4 do. Adding required service dogs separately does not alter the result. A qualifying rescue or grandfathering exception is not the same as a cap violation. |
| Private-land turfgrass | [Chapter 489, §§ 489-1, 489-2A](https://www.toronto.ca/legdocs/municode/1184_489.pdf#page=2) | Growing above 200 mm in either measured dimension triggers this selected rule. Exactly 200 mm does not; growth not established as turfgrass is not counted as a violation. |
| Clearly audible construction | [Chapter 591, § 591-2.3](https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=6), [§§ 591-3.1/3.2](https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=10) | The model distinguishes Saturday 08:59/09:00, weekday 18:59/19:00, Sundays, statutory holidays, and a supplied applicable exception. |

[Model notes](docs/MODELS.md) distinguish snapshot-based transcriptions,
unknowns and interpretation choices. [Audit notes](docs/AUDIT.md) record input
provenance, drift workflow and three independently checked records.
[`GOAL.md`](GOAL.md) is the cold acceptance verifier.

## Method and data rights

Inspired by [Lean Montréal Law](https://github.com/hristovassilev/lean-montreal-law)
and [Lean Canadian Law](https://github.com/richardsondx/lean-canadian-law): use
official inputs, separate raw metadata and reviewed assertions, and count
coverage rather than imply complete formalization. The software here is
independent, not a fork of either project. See [NOTICE.md](NOTICE.md) for
attribution, narrow use of factual index metadata and limits on redistribution.
