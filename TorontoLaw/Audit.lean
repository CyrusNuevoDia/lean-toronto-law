import TorontoLaw.Generated

namespace TorontoLaw

def lookupChapter (xs : List Chapter) (n : Nat) : Option Chapter :=
  xs.find? (fun c => c.number == n)

def lookupBound (year : Nat) : Option BylawBound :=
  bylawSearchBounds.find? (fun b => b.year == year)

def lookupRule (id : String) : Option RuleAnchor :=
  ruleAnchors.find? (fun r => r.id == id)

def chapterNumbers (xs : List Chapter) : List Nat :=
  xs.map (·.number)

def amendmentEdges (xs : List Chapter) : Nat :=
  (xs.map (·.amendments.length)).sum

def unlinkedChapters (xs : List Chapter) : List Nat :=
  (xs.filter (·.url.isNone)).map (·.number)

def changedChapters : List Nat :=
  (clerkIndex.filter fun c => lookupChapter publicIndex c.number != some c).map (·.number)

def anchorsResolve (xs : List Chapter) : Bool :=
  ruleAnchors.all fun r =>
    match lookupChapter xs r.chapter with
    | none => false
    | some c => !c.reserved && c.url == some r.url && !r.sections.isEmpty

/-- The two snapshots agree on chapter IDs and order, not necessarily on contents. -/
theorem sameChapterInventory : chapterNumbers clerkIndex = chapterNumbers publicIndex := by decide

set_option maxRecDepth 4096 in
theorem clerkUniqueChapters : (chapterNumbers clerkIndex).Nodup := by decide
set_option maxRecDepth 4096 in
theorem publicUniqueChapters : (chapterNumbers publicIndex).Nodup := by decide

/-- The anchored rule PDFs agree in both catalogue views. -/
theorem clerkAnchorsResolve : anchorsResolve clerkIndex = true := by decide
theorem publicAnchorsResolve : anchorsResolve publicIndex = true := by decide

theorem bothList611WithoutPDF :
    (lookupChapter clerkIndex 611).map (·.url) = some none ∧
    (lookupChapter publicIndex 611).map (·.url) = some none := by decide

theorem onlyPublicOmits219PDF :
    (lookupChapter clerkIndex 219).any (·.url.isSome) = true ∧
    (lookupChapter publicIndex 219).map (·.url) = some none := by decide

theorem sourcesDisagreeOn832ReserveLabel :
    (lookupChapter clerkIndex 832).map (·.reserved) = some true ∧
    (lookupChapter publicIndex 832).map (·.reserved) = some false := by decide

end TorontoLaw
