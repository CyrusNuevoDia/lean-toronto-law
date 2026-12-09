# Lean Toronto Law

Open a by-law and you can read its words, not just its section number.
This project turns the captured words of Toronto's chapter PDFs into
typed Lean values, with pages, sections, and visible clause labels.
For selected rules, it also gives Lean exact inputs and outcomes to
check.

[Read the audit findings and review queues](AUDIT.md). The audit shows
where the City's publications disagree, where a citation doesn't lead to
the expected rule, and where the sources don't support a conclusion.

## What is actually proved?

**Text is data.** The body compiler preserves text and clause structure in
Lean values. A successful build does not certify meaning, extraction
completeness, or currency. **A source discrepancy is not a legal
contradiction.** The audit compares pinned records, and citation candidates
still require review. **A semantic proof is conditional.** The kernel checks
a stated result over an explicit interpretation and facts, not whether the
interpretation is authoritative.

[Read the proof contract and run the adversarial checks](docs/SEMANTIC-AUDIT.md).

## Read a compiled rule

In the [Animals chapter, page 10][animals], the section on rabbits and
guinea pigs counts both kinds of animal together. Under the basic cap,
two of each gives four, which does not trigger the rule. Add one guinea
pig and the outcome changes if no exception applies. Install [Elan][elan],
then run these commands from the repository root:

```sh
lake exe toronto-law case rabbits-guinea-pigs-four
lake exe toronto-law case rabbits-guinea-pigs-five
```

[Read the compiled chapter text](TorontoCompiled/) in GitHub, or query
the section in Lean from a fresh checkout:

```sh
python3 tools/compile_law.py --inspect 349-5 --published --text
```

The checked-in release contains 301 Lean shards from all 128 pinned
chapter PDFs. Run `lake build TorontoCompiled` to build every shard.
[Verify or rebuild the release](docs/COMPILED-LAW.md) to check it against
the pinned evidence. Raw PDFs, source caches, and compiled objects stay
out of Git.

## Try the citation check

Toronto's [zoning exception CR 347][exception] points to `40.10.2040(1)`.
The [City-posted by-law, on page 2][signed], prints the same number.
The [consolidated zoning text][dotted] has `40.10.20.40(1)`, with one
more dot. Lean can check what each captured text contains. It doesn't
decide which number the drafters meant.

Use Python 3.10 or later for the citation checks. Elan reads the pinned Lean version on the first build; it
might need to download the toolchain. The checks use no third-party Python
or Lean packages and run offline once the toolchain is installed.

```sh
python3 tools/companion.py lookup zoning '40.10.2040(1)'
```

```text
Not indexed in the frozen companion sources; not a legal finding.
```

The lookup exits with status 1. Change the input to the dotted number:

```sh
python3 tools/companion.py lookup zoning '40.10.20.40(1)'
```

```json
[
  {
    "url": "https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter40_10.htm#40.10.20.40(1)",
    "duplicateAnchorOnPage": false
  }
]
```

To check the two exact membership claims in Lean:

```sh
lake build
lake env lean tests/CompanionTrust.lean
```

```text
'TorontoLaw.CompanionZoning.printedCitationNotIndexed' does not depend on any axioms
'TorontoLaw.CompanionZoning.dottedComparatorIndexed' does not depend on any axioms
```

## What the snapshot covers

The December 9, 2026 UTC capture keeps different publications separate:

| Publication | What the audit captured |
| --- | --- |
| [Municipal Code](docs/PROVISIONS.md) | All 128 chapter PDFs linked from the 129 chapter rows in the City's two indexes. Chapter 611 has no chapter PDF link in either index. The PDFs contain 3,287 observed numbered section IDs and 3,248 marked citation candidates. Lean checks 638 distinct exact section-and-page claims against those observations. |
| [Recent amendments](docs/PROVISIONS.md) | All 88 distinct linked amendment PDFs, with the printed by-law numbers checked against the indexes. The set includes 24 documents labelled 2027. Those labels do not establish when the amendments apply. |
| [Zoning By-law 569-2013](docs/COMPANION.md#zoning-by-law-569-2013) | All 158 zoning chapter pages reachable from the City Planning index in the capture, with 11,315 page-and-anchor pairs. All 2,185 explicit numeric links resolve to an anchor in that capture. |
| [Traffic and parking schedules](docs/COMPANION.md#chapter-950-traffic-schedules) | All 45 schedule PDFs linked from Chapter 950. The separate City data export contains 78,617 rows across the same 45 schedules, including repealed entries. The row count is not a count of active restrictions. |
| [By-law archive, 1998–2026](docs/ENACTMENTS.md) | 37,151 listed by-law IDs, including nine without a document link. This is a publication inventory, not a copy of each by-law. |

The source indexes can disagree. One labels Chapter 832 *Reserved*; the other
still calls it *Videotape Stores, Licensing*. The [repealing by-law][repeal]
gives the effective date, September 30, 2026. Run the two dates around that
boundary to see the result change from `false` to `true` for that repeal:

```sh
lake exe toronto-law repeal-832 20260929
lake exe toronto-law repeal-832 20260930
```

## Look up a source or verify the build

```sh
python3 tools/audit_findings.py report
lake exe toronto-law audit
lake exe toronto-law chapter 591
python3 tools/provisions.py lookup 27-18.4
python3 tools/provisions.py citations --target 591-10H --chapter 27
python3 tools/enactments.py lookup 507-2026
./tools/verify.sh
```

The [model notes](docs/MODELS.md) describe the interpreted dog limit,
combined rabbit and guinea pig limit, turfgrass height and length, and
construction noise. For source URLs, capture times, and file hashes, start with the
[publication audit](docs/AUDIT.md), [provision audit](docs/PROVISIONS.md),
and [companion audit](docs/COMPANION.md).
[Reproduce the snapshot](docs/REPRODUCE-PROMPT.md) with the script and
copyable agent prompt. The raw publisher inputs stay outside Git.
[`AGENTS.md`](AGENTS.md) lists the checks for changes.

**Read the result at the right level.** An index tells you what its publisher
listed. A locator takes you to a source page. A compiled section contains the
captured text. A proof checks a claim about that data or a stated model. None of them tells you on its own
what law applies to your situation. The project does not formalize every
provision, replay every historical amendment, or evaluate zoning maps and
parcel applicability. It is not a City publication or legal advice.

## Attribution

[Lean Montréal Law][montreal] and [Lean Canadian Law][canadian] inspired
this independent project. See [`NOTICE.md`](NOTICE.md) for City-source
attribution and reuse limits. The repository contains chapter text represented as Lean, structural
metadata, and proof inputs, not the underlying City PDFs, source HTML,
or separate data exports.

Traffic schedule summary source: Toronto's
[Traffic and parking by-law schedules][traffic]. Contains information
licensed under the [Open Government Licence – Toronto][ogl]. That licence
applies to this open-data source, not to every linked City publication.

[animals]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10
[exception]: https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter900_11.htm#900.11.10(347)
[signed]: https://www.toronto.ca/legdocs/bylaws/2021/law0333.pdf#page=2
[dotted]: https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter40_10.htm#40.10.20.40(1)
[repeal]: https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf#page=2
[elan]: https://github.com/leanprover/elan
[montreal]: https://github.com/hristovassilev/lean-montreal-law
[canadian]: https://github.com/richardsondx/lean-canadian-law
[traffic]: https://open.toronto.ca/dataset/traffic-and-parking-by-law-schedules
[ogl]: https://open.toronto.ca/open-data-licence/
