# Toronto by-law audit

A rescue-group rule tells you which animal limits don't apply. But one
of its citations leads to a different exemption, not the six-cat limit.
Both the original by-law and the published chapter print that number.
This audit shows you where to look and what the sources leave unanswered.

**Snapshot: December 9, 2026 UTC.** This is a review of the City's
published text and indexes, not an official correction or a ruling on
the law. Source links can change. The [machine-readable findings](results/findings.json)
record the reviewed locators and source hashes.

## Findings at a glance

| ID | What you can check | Status |
| --- | --- | --- |
| [TO-001](#to-001-zoning-exception-cites-an-unindexed-number) | A zoning exception prints a number missing from the captured zoning anchors. | Source discrepancy · Open |
| [TO-002](#to-002-rescue-group-clause-cites-a-different-exemption) | The rescue-group clause names a prohibited-animal exemption instead of the adjacent six-cat limit. | Cross-reference candidate · Open |
| [TO-003](#to-003-council-delegation-cites-an-unindexed-noise-section) | The council delegation clause names a section not found in the captured Noise chapter. | Cross-reference candidate · Open |
| [TO-004](#to-004-chapter-832-has-a-stale-public-index-label) | The public index still names the videotape-store chapter after the repeal in the pinned sources. | Source discrepancy · Closed, explained |
| [TO-005](#to-005-chapter-219-links-to-a-pdf-in-only-one-index) | The Clerk index links to a chapter PDF; the public index doesn't. | Source discrepancy · Open |
| [TO-006](#to-006-chapter-611-lacks-a-consolidated-pdf-link-in-both-indexes) | Both indexes list a chapter without linking a consolidated PDF. | Coverage gap · Open |

A **source discrepancy** is a directly observable disagreement in or
between publications. A **cross-reference candidate** needs further
review even when the printed number is certain. A **coverage gap**
describes a source this project can't include through its stated
collection method. **Closed, explained** means the evidence explains
the difference for this snapshot, not that the City corrected its site.
Open findings do not imply that the City was notified.

None of the findings below claim a contradiction in the law. A reproduced
source mismatch is not a semantic proof. See the
[proof contract and adversarial checks](docs/SEMANTIC-AUDIT.md).

## TO-001: Zoning exception cites an unindexed number

[By-law 333-2021 (LPAT), section 5, PDF page 2][cr347-law] prints
`40.10.2040(1)`. The same number appears in [Exception CR 347(B)
in the HTML consolidation][cr347] and in the [July 31, 2024 office
consolidation with city-wide amendments through April 30, 2026, Part 3,
PDF page 333 (printed page 2053)][cr347-pdf]. The captured zoning pages
have no anchor with that exact identifier. The [Commercial Residential building-types rule][cr-building]
has the anchor `40.10.20.40(1)`, with an extra dot.

**Why it matters:** Following the printed number doesn't take you to
the building-types rule. The dotted number is a plausible comparator,
not an authorized correction. The Lean certificate proves presence and
absence of the two exact identifiers in the captured anchors with the
`40.10` prefix. It doesn't decide how to apply the exception.

## TO-002: Rescue-group clause cites a different exemption

The September 1, 2026 consolidation of [§ 349-5C, PDF page 10][animal-c]
names `349-4B` alongside `349-5A` and `349-5E`. The printed target,
[§ 349-4B, PDF page 7][animal-4b], exempts premises of an affiliate or
branch of the Ontario Society for the Prevention of Cruelty to Animals
from § 349-2, which restricts prohibited animals. The nearby
[§ 349-5B, PDF page 9][animal-5b], sets the six-cat limit, subject to
its own exception for certain cats already kept lawfully.

The same reference appears in [By-law 803-2013, PDF page 8][animal-2013]
and [By-law 1065-2022, section 1B, PDF page 2][animal-2022]. The 2022
by-law [lists December 1, 2022 as the effective date of section 1B][animal-date].
This is not an extraction error or a typo introduced only by the
consolidation.

**Why it matters:** The clause mentions cats but doesn't name the
subsection that limits their number. The audit records the mismatch
without changing the citation or deciding whether a particular rescue
keeper qualifies for an exception.

## TO-003: Council delegation cites an unindexed noise section

The June 25, 2026 edition of [§ 27-18.4A(3), PDF page 89][noise-ref]
cites `591-10H` for noise by-law exemptions. The November 14, 2024
[Noise chapter][noise] has no observed target with that exact number.
[§ 591-3.2, PDF page 10][noise-permit], is a confirmed locator for
exemption permits, not a replacement citation. In that section,
[subsection E, PDF pages 13–14][noise-appeal] addresses appeals and
authorizes a community council to decide an appeal under delegated
authority.

**Why it matters:** If you follow the two provisions for the source
of that delegation, the printed cross-reference doesn't resolve in
this capture. The audit doesn't conclude that the delegation is
ineffective. That requires checking the earlier versions and later
enactments, not substituting a section with a similar subject.

## TO-004: Chapter 832 has a stale public index label

In the capture, the [City Clerk index][clerk] says *Reserved* and the
[public chapter index][public] says *Videotape Stores, Licensing*.
Both link to [the same PDF][reserved], which says *Reserved*.
[By-law 507-2026, sections 2–3, PDF page 2][repeal] names September 30,
2026 as the effective date of the repeal. The snapshot preserves both
index labels. It doesn't treat the public label as evidence that the
chapter remains in force.

## TO-005: Chapter 219 links to a PDF in only one index

In the capture, the [City Clerk index][clerk] links to the
[Records, Corporate (Local Boards) chapter PDF][records]. The
[public chapter index][public] displays the same chapter label with
no PDF link. The chapter is in the compiled corpus because the Clerk
provided the link. This is a navigation difference, not missing text
in the compiled corpus.

## TO-006: Chapter 611 lacks a consolidated PDF link in both indexes

Both indexes display *Pest Management on Private Property* without
a consolidated chapter link. They link to [By-law 1513-2025,
PDF page 1][pest-law]. Section 2 gives May 1, 2027 as the coming-into-force
date. The audit counts Chapter 611 in the index, not among the captured
consolidated chapter PDFs. Don't read the missing link as absence of
enacted text.

## What the counts cover

| Check | Pinned result | Boundary |
| --- | --- | --- |
| Chapter catalogue | **12 differing rows out of 129 shared chapter IDs** | Any compared field may differ, including a title, link, or amendment list. A difference isn't necessarily an error, and a row can differ in more than one field. |
| Municipal Code PDFs | **128 of 129 listed chapters**, 2,742 physical pages | All 128 available chapter PDF links across the two indexes. Chapter 611 has no chapter PDF link. |
| Municipal Code citations | **20 unresolved and 37 ambiguous out of 2,670 marked body candidates** | The 3,248 marked occurrences also include notes, table labels, and reserved text. The parser doesn't comprehensively check bare numbers like the one in TO-002 or validate every subsection. |
| Zoning citations | **45 unindexed and 4,506 ambiguous out of 10,808 heuristic triples** | This counts distinct source page, source anchor, and target combinations across 158 captured pages. It is separate from the **2,185 explicit numeric links**, which all resolve in the capture. |
| Other publications | [Archive](docs/ENACTMENTS.md), [traffic schedules](docs/COMPANION.md#chapter-950-traffic-schedules), and [recent amendments](docs/PROVISIONS.md) have separate checks | The capture doesn't establish land or permit applicability, case history, or the effect of every amendment. |

Don't add the queue counts to the reviewed findings. A candidate can
appear more than once, and a reviewed finding can also appear in a
queue. An unmatched number can reflect older numbering or a parser
boundary. Neither a match nor a miss decides whether a by-law is valid.

## Reproduce a finding

From the repository root, use Python 3.10 or later. These commands use
the committed metadata and don't need an internet connection:

```sh
python3 tools/audit_findings.py check
python3 tools/audit_findings.py report
python3 tools/audit_findings.py queue municipal
python3 tools/audit_findings.py queue zoning
python3 tools/audit_findings.py queue municipal --category ambiguous
```

The first command checks that the evidence and counts regenerate the
same [JSON report](results/findings.json). Queue entries give an
official link, a printed target, and the extractor's outcome. Check
the source page before promoting a queue entry to a reviewed finding.
If the pinned data changes, inspect the report diff and recheck the
affected sources before updating the baseline.

To inspect TO-002 directly in Lean, run
`python3 tools/compile_law.py --inspect 349-5 --published --text` against
the [checked-in chapter corpus](docs/COMPILED-LAW.md). For TO-001's bounded assertions and TO-003's locator
controls, run `./tools/verify.sh`. To separately replay the printed citations from four public source PDFs:

```sh
raw="$(mktemp -d)"
for spec in 2013/law0803 2021/law0333 2022/law1065; do
  curl -fLsS "https://www.toronto.ca/legdocs/bylaws/$spec.pdf" \
    -o "$raw/${spec%/*}-${spec#*/}.pdf"
done
curl -fLsS "https://www.toronto.ca/wp-content/uploads/2018/07/90a5-City-Planning-Zoning-Zoning-By-law-Part-3.pdf" \
  -o "$raw/zoning-consolidation-part-3.pdf"
python3 tools/audit_findings.py replay-pdfs --raw "$raw"
```

The PDF replay requires Poppler's `pdftotext`. It checks the exact
PDF bytes before extracting each selected page. If the publisher
changes the bytes, replay fails rather than treating the new file as
the old one. See the [source methods](docs/AUDIT.md) and
[reproduction prompt](docs/REPRODUCE-PROMPT.md) for the other captures.

[clerk]: https://www.toronto.ca/legdocs/bylaws/lawmcode.htm
[public]: https://www.toronto.ca/city-government/by-laws-municipal-code/municipal-code/
[cr347]: https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter900_11.htm#900.11.10(347)
[cr347-law]: https://www.toronto.ca/legdocs/bylaws/2021/law0333.pdf#page=2
[cr347-pdf]: https://www.toronto.ca/wp-content/uploads/2018/07/90a5-City-Planning-Zoning-Zoning-By-law-Part-3.pdf#page=333
[cr-building]: https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter40_10.htm#40.10.20.40(1)
[animal-c]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10
[animal-4b]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=7
[animal-5b]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=9
[animal-2013]: https://www.toronto.ca/legdocs/bylaws/2013/law0803.pdf#page=8
[animal-2022]: https://www.toronto.ca/legdocs/bylaws/2022/law1065.pdf#page=2
[animal-date]: https://www.toronto.ca/legdocs/bylaws/2022/law1065.pdf#page=7
[noise-ref]: https://www.toronto.ca/legdocs/municode/1184_027.pdf#page=89
[noise]: https://www.toronto.ca/legdocs/municode/1184_591.pdf
[noise-permit]: https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=10
[noise-appeal]: https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=13
[reserved]: https://www.toronto.ca/legdocs/municode/1184_832.pdf#page=1
[repeal]: https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf#page=2
[records]: https://www.toronto.ca/legdocs/municode/1184_219.pdf#page=1
[pest-law]: https://www.toronto.ca/legdocs/bylaws/2025/law1513.pdf#page=1
