# Compile and read the chapter bodies

A page locator can take you to § 349-5. It can't tell Lean what text appears
there. To do that, the compiler puts the text in Lean values. In this
example, the heading starts on page 9 of the captured Animals chapter;
paragraphs C through F continue on page 10, including F(1) and F(2).

## Build the law snapshot

Install the repository's pinned Lean and Poppler versions. Obtain the
original PDFs using [the reproduction workflow](REPRODUCE-PROMPT.md).
From the repository root, point the compiler at the external directory
containing the matching `c<chapter>.pdf` files:

```sh
python3 tools/compile_law.py --raw /path/to/workspace/provisions/raw --name pinned
python3 tools/compile_law.py --inspect 349-5 --name pinned
```

The first command checks the pinned PDF sizes and SHA-256 hashes, converts
the captured text layer, generates Lean modules, and asks Lean to build
every shard. Lean then renders the text back to a byte-for-byte match for
the Poppler layout extraction. The second command imports the compiled
Lean values, not the JSON index. For this section, it reports the heading
on page 9 and both F clause paths on page 10. Add `--text` to display that
section's text locally. Do not publish the resulting text or files.

If you want a smaller check, add `--chapter 349` to the first command. Use
a new `--name` for each build. The compiler writes `.lean` files, compiled
`.olean` files, and a replay manifest in the Git-ignored
`.source-cache/compiled-law/<name>/` directory. A failed build can leave
partial output, but it does not write a success manifest. The checked-in
build does not depend on any of those files.

For example, with `LEAN_PATH` including the local shard directory as well
as the project library, this is valid Lean:

```lean
import C349.P1

open TorontoLaw.CompiledLaw

#eval (TorontoCompiled.C349.P1.captured.query "349-5").map fun (page, block) =>
  (page, block.role, block.clausePath)
```

## What the typed values contain

Each shard records the capture URL, digest, acquisition time, and printed
footer dates. Each physical page contains ordered blocks of extracted
text. A block records its first line, the recognized section heading and
all observed outline paths for that heading, visible clause-path labels, and any printed
by-law number mentions. Continuations retain their section across
physical pages. A date on a footer, an editorial mention of an
amending by-law, and a provision's operative date are different facts.

The verified December 9, 2026 UTC chapter run contains 128 PDFs, 2,742
physical pages, and 301 Lean shards. It associates text with 3,285
section-ID candidates, including 20,143 visibly marked clause starts
and 49,784 continuation lines. It also retains 18 unresolved heading
lines and 1,385 unassigned lines rather than assigning them to the
preceding provision or dropping them. The separate locator audit also
lists § 610-1.1 (contents only) and § 636-23.12F (outline only). The
compiler cannot attach body text to those two locators.

These counts describe the captured PDF text layer and its observed
layout, not a complete clause grammar or a guarantee about every
section. Blank lines, page furniture, notes, and unresolved text remain
recoverable. The converter does not infer new text from images, recover
map geometry, establish the meaning of a scanned table, or correct the
publisher's order. This run does not compile companion zoning HTML,
the separate traffic schedules, or amendments as a chronological set
of changes to the law.

## Execute a sourced rule

[§ 349-5E and F, physical page 10](https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10)
gives a combined rabbit-and-guinea-pig limit and a qualified exception
for retaining original animals. The checked-in Lean rule states what
it does with those facts. Try its boundary and exception cases:

```sh
lake exe toronto-law case rabbits-guinea-pigs-four
lake exe toronto-law case rabbits-guinea-pigs-five
lake exe toronto-law case rabbits-guinea-pigs-retain-eleven
```

The cases return `notTriggered`, `triggered`, and `triggered`,
respectively, for their stated facts and no rescue exception. The
[rule notes](MODELS.md#349-combined-rabbit-and-guinea-pig-limit) explain the
treatment of unknown and mixed cases. The typed capture gives Lean
the section's body; the separate model interprets this selected part.
Compiling text does not turn it into executable conditions on its own.
