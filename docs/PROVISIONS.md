# In-depth Municipal Code snapshot

**Frozen capture:** December 9, 2026 UTC. This is a publication audit, not an
official consolidation, statutory interpretation, or an in-force search.

| Layer | Observed | Exact boundary |
| --- | ---: | --- |
| Chapter denominator | 129 | Union of the chapter IDs in the [City Clerk catalogue](https://www.toronto.ca/legdocs/bylaws/lawmcode.htm) and [public catalogue](https://www.toronto.ca/city-government/by-laws-municipal-code/municipal-code/) |
| Linked consolidated chapter PDFs | 128/128, 2,742 physical PDF pages | Ch. 611 is listed without a chapter PDF in both indexes |
| Numbered heading identities | 3,287 | 3,442 page/context locator rows, including 100 front-contents observations; 119 chapters had such numbered headings and nine displayed Reserved without sections |
| Marked numeric citation candidates | 3,248 | Explicit section markers and directly continued fully numbered list or range endpoints; contextual candidates, not all textual or implicit references |
| Exact target/page certificates | 638 across 82 target chapters | 1,243 body candidate occurrences had a unique exact observed target |
| Published recent amendment PDF links | 88/88 distinct URLs | Full bytes/digests captured; all 88 first-page by-law headings match their listed IDs. This does not reenact them as a chronological patch set. 24 linked documents have a printed 2027 identifier; bytes alone do not settle enactment or law at a chosen date. |

## A real unresolved cross-reference

[Council Procedures, § 27-18.4, PDF page 89](https://www.toronto.ca/legdocs/municode/1184_027.pdf#page=89)
prints a reference to `591-10H`. The captured
[Noise chapter](https://www.toronto.ca/legdocs/municode/1184_591.pdf) has no
observed exact section identity `591-10H`; the same chapter has a verified
locator for [§ 591-3.2, exemption permits](https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=10).
That is a positive control, **not** a proposed substitution or conclusion
about delegated powers. The checker does not make up or renumber either ID.

The 20 unresolved body-candidate occurrences are a **review queue**, not 20
defective laws. The extract separates historical editor notes, grouped
reserved ranges, tabular labels, ambiguous locators, out-of-scope chapters,
and cases where the numbered parent but not its cited subdivision was found.
Chapter 489's editorial mention of renumbered `489-5` is not the same kind
of finding as Chapter 27's body cross-reference.

## The date matters

[By-law 507-2026, signed page 2](https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf#page=2)
says it was enacted May 21, 2026, and separately names September 30, 2026 as
the effective date. Sections 2 and 3 supply the repeal and date. Lean
checks false on May 21 and September 29 and true on September 30 for this
**specific repeal event**, without inferring what law applied before it.

    lake exe toronto-law repeal-832 20260929
    lake exe toronto-law repeal-832 20260930

## Method and reproducibility

- The source manifest records supplying index URLs, PDF capture times,
  SHA-256s and lengths, physical page counts, printed footer dates when
  detected, every missing/restricted input disposition, and the Poppler
  and QPDF versions. Footer dates date the printed document, not every rule.
- Structural locators use the chapter, normalized numeric identifier,
  outline path (article/appendix/schedule when available), and physical PDF
  page. QPDF reads publisher bookmarks; Poppler independently extracts text
  headings. Ordered repeated headings infer a front contents boundary.
  The repeated `950-1347` schedule/map heading on physical pages 67 and 68
  is preserved instead of pointing only to its page 6 contents listing.
  Lack of a bookmark is not lack of a provision.
- A citation candidate records source section/context if anchored, printed
  target, physical PDF page and line, and classification. Explicit list/range
  endpoints are indexed without interpreting unnamed intervening rules.
  Bare shorthand, semantic incorporation, arbitrary embedded references,
  image text, layout anomalies, other jurisdictions, and subclause existence
  are not exhaustively checked.
- Lean verifies that each distinct exact target/page claim is present in its
  finite observed locator list, and proves two bounded absence/control pairs.
  It does not establish parser recall, source currency, legal force, or
  correctness of legal interpretation.
- Manual controls compared 18 body locators, including six checked independently, older layouts,
  front-contents confusion and final traffic schedule pages. Nine complete
  selected pages supplied 25 candidate mentions from the supported grammar;
  the final extract matched all 25 with no extra observations on those
  pages. They are diagnostic controls, not a city-wide precision estimate.
  One initially mislocated traffic heading failed the control and drove a
  fix for repeated contents labels.
- Underlying PDFs are not committed. The [separate Lean release](COMPILED-LAW.md)
  contains the chapter PDF text layer, not the original files. Exact source-byte
  replay requires the original inputs or a fresh acquisition with identical
  source bytes. Zoning, printed traffic schedules and the City's open-data
  traffic export are covered by the [separately bounded companion audit](COMPANION.md).

Ordinary use, offline once Lean is installed:

    python3 tools/provisions.py audit
    python3 tools/provisions.py lookup 27-18.4
    python3 tools/provisions.py citations --target 591-10H
    python3 tools/provisions.py lookup 950-1347
    python3 tools/provision_certificates.py check
    ./tools/verify.sh

Capture is an explicit online step into a non-repository directory. The
512 MiB amendment and 32 MiB chapter limits are streamed, with no more than
four concurrent requests. Use a new output directory and inspect drift
before adopting a new baseline:

    python3 tools/capture_provision_sources.py /tmp/toronto-refresh
    python3 tools/provisions.py --dir /tmp/toronto-refresh/out generate \
      --raw /tmp/toronto-refresh/raw --capture-manifest /tmp/toronto-refresh/capture.json
    python3 tools/provisions.py diff /tmp/toronto-refresh/out/sources.json

Replay reconstructs the recorded input manifest. Use the original raw
filename convention from a matching local capture. If exact source bytes
changed, replay fails rather than treating the current URL as the old edition.

    python3 tools/provisions.py capture-manifest > /tmp/toronto-frozen-inputs.json
    python3 tools/provisions.py replay --raw /path/to/matching-raw-pdfs

Remaining boundaries: interpretation of every provision, text of the
37,151 inventory-only enactments, externally incorporated standards, zoning
map geometry and tribunal decisions, pre-amalgamation history, full
amendment effects in chronological order. None is silently counted complete.
