# Snapshot and source audit

See the [reviewed findings and candidate queues](../AUDIT.md) for individual
discrepancies and the limits of each result.

The pinned capture is 2026-12-09 UTC. This index audit tracks factual
extracted metadata, not copies of the website or its enactment texts.
[Chapter text is published separately as Lean](COMPILED-LAW.md). The exact
byte hashes and lengths of each independently fetched page are in
[`data/catalogue.json`](../data/catalogue.json). The data is normalized:
whitespace and Unicode are canonical, City PDF links are upgraded to HTTPS,
and the one schedule-currency annotation is captured as a date. Relative
locators resolve against the source view. If the website evolves, keep a new
snapshot separate; do not silently rewrite a source-pinned proof.

## Triple check

1. Compare the rows of all three chapter tables on the [Clerk page](https://www.toronto.ca/legdocs/bylaws/lawmcode.htm)
   and [public page](https://www.toronto.ca/city-government/by-laws-municipal-code/municipal-code/).
   The table parser cross-checks its extracted chapter-ID list against a separate
   text/link inventory pass that includes visibly unlinked chapter labels.
2. Review the factual edge list in [`results/audit.json`](../results/audit.json).
   Table disagreements are data, not deletions. Two missing opening row tags were
   tolerated as browser-implied rows in the Clerk view. Thirteen empty or
   punctuation-only hyperlinks in the public amendment column were counted as
   decorative anchors, not legal references. Visible unlinked amendment labels
   fail intake rather than disappearing. No duplicate chapter IDs or duplicate
   per-chapter amendment IDs are silently collapsed.
3. Independently read the beginning, end and odd-shaped entries:
   [Chapter 1](https://www.toronto.ca/legdocs/municode/1184_001.pdf) is General
   Provisions, [Chapter 950](https://www.toronto.ca/legdocs/municode/1184_950.pdf)
   is Traffic and Parking, and [Chapter 23](https://www.toronto.ca/legdocs/municode/toronto-code-023.pdf)
   uses a non-`1184_` source filename. Chapter 611 is an unlinked chapter
   label with an attached [By-law 1513-2025 link](https://www.toronto.ca/legdocs/bylaws/2025/law1513.pdf)
   in both chapter-table snapshots. The chapter PDF for 832 is the same link in
   both tables, despite the conflicting title/Reserved label. The PDF says
   Reserved; [By-law 507-2026 §§ 2–3](https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf#page=2)
   states the repeal took effect on September 30, 2026. [By-law 1513-2025 § 2](https://www.toronto.ca/legdocs/bylaws/2025/law1513.pdf#page=1)
   states a May 1, 2027 effective date for the new Chapter 611. The indexed
   title, the attached enacted text and an effective date are distinct facts.
   [Spot-check hashes](../data/spot-checks.json) record the exact PDF bytes
   independently inspected on December 9; the PDFs themselves are not bundled.

The independently published [by-law archive inventory](ENACTMENTS.md) supplies
a separate label/path cross-check for the three listed publication decades.

A by-law label's number and year are compared to its target path and to the
observed client-side search-form bounds. A match is *not* verification of
enactment, publication, effective date, or present validity. An out-of-bound
value is a pointer for investigation. The 2027 links are literal metadata from
the public view, not additions to the captured 1998–2026 form bounds.

## Re-run with the pinned bytes, or check a new snapshot

```sh
# Optional: capture live official HTML to /tmp, not to the repo.
curl -fsSL https://www.toronto.ca/legdocs/bylaws/lawmcode.htm -o /tmp/toronto-clerk.htm
curl -fsSL https://www.toronto.ca/city-government/by-laws-municipal-code/municipal-code/ -o /tmp/toronto-public.htm
curl -fsSL https://www.toronto.ca/legdocs/bylaws/lawlists.htm -o /tmp/toronto-bylaw-search.htm
shasum -a 256 /tmp/toronto-{clerk,public,bylaw-search}.htm

# Parse into a fresh snapshot without modifying the repository.
python3 tools/corpus.py capture --clerk /tmp/toronto-clerk.htm \
  --public /tmp/toronto-public.htm --bylaw-search /tmp/toronto-bylaw-search.htm \
  --out /tmp/toronto-review.json
python3 tools/corpus.py drift --against /tmp/toronto-review.json --fail-on-drift

# Direct comparison against the live official indexes, no local file output:
python3 tools/corpus.py drift

# Check the three pinned rule PDFs and the independently inspected PDFs:
python3 tools/corpus.py check-pdfs
```

Use `--as-of 2026-12-09T06:43:58+00:00` only when replaying byte-identical
pinned inputs. By design a legitimate later HTML response can differ from a
snapshot. `drift` lists semantic chapter differences and whether the bounds
changed; `--fail-on-drift` exits with status 1 on those differences. An invalid
snapshot or schema failure exits with status 2. A change in markup or a model's
linked source should receive manual review.
