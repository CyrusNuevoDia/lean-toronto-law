# Published Toronto by-law index (1998–2026)

This second catalogue is **not** the consolidated Municipal Code. It inventories
37,151 entries on the City's three published by-law list pages:
[1998–2009](https://www.toronto.ca/city-government/by-laws-municipal-code/bylaws/by-laws-1998-to-2009/),
[2010–2019](https://www.toronto.ca/city-government/by-laws-municipal-code/bylaws/by-laws-2010-to-2019/),
and [2020–2026](https://www.toronto.ca/city-government/by-laws-municipal-code/bylaws/by-laws-2020s/).
Use the manifest for the capture time, inputs' SHA-256s, and source row counts.
A row is evidence of what the City **listed**, not proof of enactment, present
force, a valid PDF response, or applicability on a date. No by-law bodies,
subject descriptions, city logos, or raw pages are redistributed in this index.

From the repo root:

    python3 tools/enactments.py audit
    python3 tools/enactments.py audit --details
    python3 tools/enactments.py lookup 111-2005
    python3 tools/enactments.py lookup 999999-2026  # exits 1: not listed
    python3 tools/enactments.py crosscheck
    python3 tests/test_enactments.py

The Python audit compares the canonical CSV digest, ordering, unique visible
identifiers, source windows, and recomputed counters. It separately compares
amendment ID and URL data with the two City chapter catalogues: 83 exact
matches from the City Clerk view and 73 from the public City view. All 24
remaining edges have 2027 labels outside the captured archive window, not
broken links inferred from their absence. This archive comparison is
executable Python, **not a Lean proof**.

The input's displayed ID is the lookup key. For example, the raw label
“. 111-2005.” has a surrounding punctuation difference; the 861-2006 listing
has a sort value of 860 but links to the 861 PDF. The report also preserves
unlinked rows and unconventional paths instead of guessing URLs. None of
these indexing anomalies establish a mistake in the text of a by-law.

To independently refresh, capture the public pages into a new output directory
and inspect changes before replacing any checked-in data:

    python3 tools/enactments.py capture --out-dir /tmp/toronto-index-review

For strictly reproducible extraction from the exact input bytes, save the three
sources under the names in the manifest (outside the repo), then run:

    python3 tools/enactments.py replay --source-dir /path/to/frozen-html

Replay checks source hashes, canonical bytes, and every reported count.
It fails on upstream drift; don't treat a changed current page as proof the old
snapshot was wrong.
