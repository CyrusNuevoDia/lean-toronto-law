# Reproduce the Toronto snapshot

Use this prompt with a coding agent in a checkout of this repository:

> Run `./tools/verify.sh` first. Check for Python 3.10+, the pinned Lean
> toolchain, Poppler (`pdfinfo`, `pdftotext`), and QPDF (`qpdf`). If
> the original publisher files are available, replay them outside the
> checkout. Otherwise, use the capture command below to request the official
> City sources. Do not bypass access restrictions, use a mirror as if it were
> official, or add credentials. Report unavailable files or upstream changes
> separately from successful exact replay. Do not overwrite the pinned data,
> commit or upload raw inputs, or make repository settings changes.

## Run the commands

The build and checks use the committed structural data and do not fetch City
files. The online capture is a separate step. Allow several gigabytes of
scratch space and time to download the 128 chapter PDFs, linked amendments,
zoning pages, traffic schedules, and roughly 814 MB open-data export.

```sh
./tools/verify.sh
workspace="$(mktemp -d)"
python3 tools/reproduce.py capture --workspace "$workspace"
python3 tools/reproduce.py replay --workspace "$workspace"
```

To work with one set of files, add `--layer indexes`, `--layer provisions`,
`--layer companion`, or `--layer traffic-feed` to both commands. Each
capture requires a fresh layer directory, and no capture replaces files
already there. Check the command's exit status and the preserved diagnostics
before counting a layer as reproduced.

If you have the original inputs, use `replay` without `capture`. Put the
files in an external workspace with this layout:

```text
indexes/          clerk.html, public.html, bylaw_search.html, three by-laws-*.html files
provisions/raw/   c<chapter>.pdf and a<number>-<year>.pdf
companion/raw/    ZBL_NewProvision_Chapter*.htm, 1184_950.pdf, toronto-code-950-*.pdf
traffic-feed/     package.json and files.json
```

Replay recomputes the pinned projections from these files and checks the
recorded hashes. A publisher file can change without changing its URL or the
number of entries. A mismatch is drift, not a successful replay. To review a
fresh baseline, use the separate refresh instructions in the
[publication audit](AUDIT.md), [archive audit](ENACTMENTS.md),
[provision audit](PROVISIONS.md), and [companion audit](COMPANION.md).

Keep raw PDFs, HTML, and open-data JSON outside the checkout even after the
checks pass. `.gitignore` also excludes `.source-cache/`,
`publisher-exports/`, and raw file locations as a safeguard, not permission
to put original publisher files in Git. The [public Lean release](COMPILED-LAW.md)
is separate from the source cache. Read [the rights notice](../NOTICE.md) before
sharing any source material.
