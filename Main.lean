import TorontoLaw

open TorontoLaw

def chapterLine (c : Chapter) : IO Unit := do
  IO.println s!"Chapter {c.number}: {c.title} [part {c.part.number}, reserved label: {c.reserved}]"
  IO.println s!"  PDF: {c.url.getD "(not linked in this index)"}"
  if let some through := c.scheduleAmendmentsThrough then
    IO.println s!"  Schedule amendments through {through}, per index note"
  if c.amendments.isEmpty then
    IO.println "  Recent amendment links: none listed"
  else
    for a in c.amendments do
      IO.println s!"  {a.label}: {a.url}"

def showView (view : String) (n : Nat) (xs : List Chapter) : IO Unit := do
  IO.println s!"{view}:"
  match lookupChapter xs n with
  | some c => chapterLine c
  | none => IO.println "  Not listed in this snapshot"

def showAnchor (a : RuleAnchor) : IO Unit := do
  IO.println s!"{a.title} ({String.intercalate ", " a.sections})"
  IO.println s!"  Source: {a.url}#page={a.pdfPage} (edition {a.editionDate})"

def showExample (d : Demo) : IO Unit := do
  IO.println s!"{d.id}: {d.input}"
  IO.println s!"  Result: {reprStr d.actual} (selected model only)"
  if let some r := lookupRule d.anchor then
    showAnchor r

def notFound (message : String) : IO UInt32 := do
  IO.eprintln message
  pure 1

def printUsage : IO UInt32 := do
  IO.eprintln "Usage: toronto-law audit | chapter <id> | amendment <number-year> | bylaw-bound <year> | rules | cases | case <id> | rescue-fork | repeal-832 <YYYYMMDD>"
  pure 2

def main (args : List String) : IO UInt32 := do
  match args with
  | ["audit"] =>
    IO.println s!"City of Toronto index snapshots, {captureTime}"
    IO.println s!"Clerk: {clerkIndex.length} chapter rows, {amendmentEdges clerkIndex} recent amendment edges, unlinked PDFs: {unlinkedChapters clerkIndex}"
    IO.println s!"Public: {publicIndex.length} chapter rows, {amendmentEdges publicIndex} recent amendment edges, unlinked PDFs: {unlinkedChapters publicIndex}"
    IO.println s!"Differing chapter rows: {changedChapters}"
    IO.println s!"{bylawSearchBounds.length} search-form year bounds (not enactment counts); {ruleAnchors.length} modeled rules; {examples.length} verified examples"
    IO.println "Detailed links and classifications: results/audit.json"
    pure 0
  | ["chapter", key] =>
    match key.toNat? with
    | none => printUsage
    | some n =>
      if (lookupChapter clerkIndex n).isNone && (lookupChapter publicIndex n).isNone then
        notFound s!"Chapter {n} is not in either snapshot. This does not test existence outside these indexes."
      else
        showView "Clerk table" n clerkIndex
        showView "Public table" n publicIndex
        pure 0
  | ["amendment", label] =>
    let mentions := fun xs : List Chapter => (xs.filter fun c => c.amendments.any (·.label == label)).map (·.number)
    let c := mentions clerkIndex
    let p := mentions publicIndex
    if c.isEmpty && p.isEmpty then
      notFound s!"{label} has no recent-amendment edge in these chapter snapshots."
    else
      IO.println s!"{label}: Clerk chapters {c}; Public chapters {p}"
      pure 0
  | ["bylaw-bound", key] =>
    match key.toNat? with
    | none => printUsage
    | some year =>
      match lookupBound year with
      | none => notFound s!"{year} is outside the observed by-law form's year bounds."
      | some b =>
        IO.println s!"{year}: the captured lookup form admits numbers 1–{b.maxNumber}. This is not an enactment list."
        pure 0
  | ["repeal-832", key] =>
    match key.toNat? with
    | some day =>
      if key.length != 8 || !Temporal.isCalendarDay day then printUsage
      else
        IO.println s!"By-law {Temporal.chapter832.bylawId}, Chapter {Temporal.chapter832.chapter}: enacted {Temporal.chapter832.enacted}, effective {Temporal.chapter832.effective}."
        IO.println s!"At ordered ISO date key {day}, this specific repeal is effective: {Temporal.repealEffective Temporal.chapter832 day}."
        IO.println s!"Source: {Temporal.chapter832.url}"
        pure 0
    | none => printUsage
  | ["rescue-fork"] =>
    IO.println "TO-002: § 349-5C prints § 349-4B, not the six-cat cap § 349-5B."
    IO.println "Source: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10"
    IO.println "Only this cat-count rule is evaluated. The second reading is hypothetical, not a correction."
    let witness := AnimalRescue.sevenRescueCats
    let samples := [("Six qualifying rescue cats", { witness with cats := 6 }),
      ("Seven qualifying rescue cats", witness),
      ("Seven cats, rescue eligibility unknown", { witness with qualifyingRescue := .unknown }),
      ("Seven cats, established retention exception", { witness with qualifyingRescue := .no, legacyCoversExcess := .yes })]
    for (label, facts) in samples do
      IO.println s!"{label}:"
      IO.println s!"  Printed scope: {reprStr (AnimalRescue.assess .printedScope facts)}"
      IO.println s!"  Hypothetical cat reference: {reprStr (AnimalRescue.assess .hypotheticalCatReference facts)}"
    pure 0
  | ["rules"] =>
    for r in ruleAnchors do showAnchor r
    pure 0
  | ["cases"] =>
    for ex in examples do showExample ex
    pure 0
  | ["case", name] =>
    match examples.find? (fun d => d.id == name) with
    | none => notFound s!"Unknown example: {name}. Run toronto-law cases for valid IDs."
    | some d => showExample d; pure 0
  | _ => printUsage
