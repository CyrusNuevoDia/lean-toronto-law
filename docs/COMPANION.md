# Separate Toronto zoning and traffic sources

These layers do not become chapters of the general Municipal Code just
because the City publishes them. The frozen capture stores identifiers,
URLs, structured counts and source digests. It does not redistribute bulk
by-law text, parcels, staff/account fields, or the raw City data files.

## Zoning By-law 569-2013

The City's [office consolidation](https://www.toronto.ca/city-government/planning-development/zoning-by-law-preliminary-zoning-reviews/zoning-by-law-569-2013-2/)
identifies different cutoffs: April 30, 2026 for city-wide amendments and
July 31, 2024 for site-specific amendments. Starting at the official
[Chapter 1 root](https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter1.htm),
the capture followed and checked every reachable Chapter HTML source in
the same publisher namespace: **158 of 158 pages**, **11,315 page-and-anchor
identities** with **10,078 distinct labels**. It checked **2,185** explicit
numeric-fragment links. The frozen data distinguishes page-local duplicate
anchors, a matching hyperlink, a missing target, and an unavailable source.

The heuristic audit separately records **10,808** distinct
page/source-anchor/target triples. It catches the first qualified target
after explicit "regulation" / "regulations" text, associates it with the nearest
prior numeric anchor, and checks whether the exact, ambiguous, or only-parent
anchor is in the capture. It does not catch all subclauses, later list items,
implicit references, PDFs, map geometry, property applicability, all later
enactments, former-city zoning, or tribunal appeal status. Multiple occurrences
of a label across pages do not prove duplicate laws.

**[Confirmed source discrepancy (TO-001)](../AUDIT.md#to-001-zoning-exception-cites-an-unindexed-number):** [Exception CR 347](https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter900_11.htm#900.11.10(347))
prints **40.10.2040(1)**. The City-posted [By-law 333-2021 (LPAT), page 2](https://www.toronto.ca/legdocs/bylaws/2021/law0333.pdf#page=2)
prints the same identifier, so this is not only an HTML consolidation typo.
The captured official [CR permitted-building-types provision](https://www.toronto.ca/zoning/bylaw_amendments/ZBL_NewProvision_Chapter40_10.htm#40.10.20.40(1))
prints **40.10.20.40(1)**. The checker does not silently repair the first
identifier; the second is a plausible comparator, not a legal interpretation.
The generated Lean certificate proves only exact membership/nonmembership
in all captured named anchors with the same 40.10 prefix.

## Chapter 950 traffic schedules

The [68-page Chapter 950 source PDF](https://www.toronto.ca/legdocs/municode/1184_950.pdf)
links **45** distinct separate schedule documents (1–44 with 17 split into
17A and 17B). Poppler supplies those URL annotations. All **45 of 45** PDFs
were retrieved and hashed, totaling **3,786** pages. The snapshot records
every parent link page and printed first-page section locator; it does not
infer actual street restrictions from a PDF link or schedule title.

The independent [City open-data schedule export](https://open.toronto.ca/dataset/traffic-and-parking-by-law-schedules)
provides structured row-level evidence. Its full 814,137,060-byte JSON was
streamed; **78,617** observed records equal its declared count. All 45
export template IDs match the 45 linked PDF schedule IDs; there were no
missing or repeated raw record IDs. The source marks 14,484 rows with latest
action label "Repealed", so these are **not 78,617 active restrictions**.
Do not assume a latest-action status, publication label or effective date
makes a particular street rule operative. The compact export audit includes
no street restrictions, account names or geodata.

Contains information licensed under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-licence/).

## Use and replay

    python3 tools/companion.py check
    python3 tools/companion.py lookup zoning '900.2.10(994)'
    python3 tools/companion.py lookup schedule 17B
    python3 tools/schedule_feed.py check
    python3 tests/test_companion.py

The default checks are offline. To refresh into a new scratch directory, with
Poppler's pdfinfo and pdftotext available:

    python3 tools/companion.py capture --raw /tmp/toronto-companion-raw --output /tmp/companion-next.json

To replay the committed snapshot, pass the original raw source cache (all
filenames are in the snapshot; HTML and PDF files are not tracked). All
captured hashes, counts, and verdicts must reproduce:

    python3 tools/companion.py replay --raw /path/to/original-companion-cache
    python3 tools/companion.py generate-lean --output /tmp/CompanionZoning.lean

The schedule-feed JSON resource and package metadata URLs are in
data/schedule-feed-summary.json. To replay the full extract, pass both raw
files; different upstream bytes intentionally fail exact replay:

    python3 tools/schedule_feed.py replay --raw /path/to/files.json --metadata /path/to/package.json
