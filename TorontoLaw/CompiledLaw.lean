namespace TorontoLaw.CompiledLaw

/-- Fingerprint of the independently retained PDF. The footer date, when
present in the captured PDF, is an edition label, not an operative date. -/
structure Capture where
  chapter : Nat
  url : String
  sha256 : String
  physicalPages : Nat
  retrievedUTC : String
  printedFooterDates : Array String
  deriving Repr

inductive Role where
  | frontMatter | pageFurniture | blank | divisionHeading | sectionHeading
  | unresolvedHeading | clause | continuation | editorial | unassigned
  deriving Repr, DecidableEq, BEq

/-- A publisher heading at a particular printed location. This is not a
certification that the chapter or any subdivision was in force. -/
structure Provision where
  id : String
  outlines : Array (Array String)
  evidence : Array String
  occasionPage : Nat
  occasionLine : Nat
  deriving Repr

/-- An enactment number printed in this run. A mention is not an
enactment or operative-date finding. -/
structure EnactmentMention where
  number : Nat
  year : Nat
  deriving Repr

/-- A contiguous run of the captured text layer. The physical page is
provided by the containing page; firstLine is one-based. Clause paths record
visible layout markers, not inferred semantic dependencies. -/
structure Block where
  firstLine : Nat
  role : Role
  provision : Option Provision
  clausePath : Array String
  lines : Array String
  mentionedEnactments : Array EnactmentMention
  deriving Repr

structure Page where
  number : Nat
  blocks : Array Block
  deriving Repr

structure Shard where
  capture : Capture
  pages : Array Page
  deriving Repr

/-- This rendering reverses the grouping into blocks without normalizing
characters or whitespace. It reproduces the extractor's page text, not
the rendered PDF, hidden metadata, OCR, or image geometry. -/
def Page.layout (page : Page) : String :=
  String.intercalate "\n" (page.blocks.toList.flatMap (fun block => block.lines.toList))

def Shard.layout (shard : Shard) : String :=
  String.intercalate "\x0c" (shard.pages.toList.map Page.layout) ++ "\x0c"

def Shard.query (shard : Shard) (id : String) : Array (Nat × Block) :=
  shard.pages.foldl (fun hits page =>
    page.blocks.foldl (fun xs block =>
      if block.provision.any (fun provision => provision.id == id) then
        xs.push (page.number, block)
      else xs) hits) #[]

def Shard.writeLayout (shard : Shard) : IO Unit := do
  let stream ← IO.getStdout
  stream.putStr shard.layout

end TorontoLaw.CompiledLaw
