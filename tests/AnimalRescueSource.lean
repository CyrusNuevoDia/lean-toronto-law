import TorontoLaw.AnimalRescue
import TorontoCompiled.C349.P1

open TorontoLaw.CompiledLaw
open TorontoLaw.AnimalRescue

private def capture := TorontoCompiled.C349.P1.captured

private def lineOf (page line : Nat) : String :=
  let pg := capture.pages.find? (·.number == page)
  (pg.bind fun p => p.blocks.findSome? fun b =>
    if line < b.firstLine then none else b.lines[line - b.firstLine]?).getD ""

private def hasFragment (fragment : List Char) : List Char → Bool
  | [] => fragment.isEmpty
  | c :: cs => fragment.isPrefixOf (c :: cs) || hasFragment fragment cs

private def prints (page line : Nat) (fragment : String) : Bool :=
  hasFragment fragment.toList (lineOf page line).toList

/-- Only this checked-in City text capture is used as source evidence here. -/
theorem reviewedChapter349Evidence :
    capture.capture.sha256 = "cd0e0ef37e88d020ff2a616d2aa271febf0962613df0c0c0ce1c4d20cf1544ca" ∧
    prints 10 4 "349-5A, 349-4B or 349-5E" = true ∧
    prints 10 4 "349-5B" = false ∧
    prints 9 42 "more than six cats" = true ∧
    prints 7 39 "349-2 does not apply" = true ∧
    prints 7 43 "affiliate or branch" = true := by decide

/-- See both independently checked layers together, without treating the
first as a proof that the second is the intended interpretation. -/
theorem reviewedCaseHasEvidenceAndDifferentOutcomes :
    prints 10 4 "349-4B" = true ∧
    assess .printedScope sevenRescueCats = .triggered ∧
    assess .hypotheticalCatReference sevenRescueCats = .exceptionApplies :=
  ⟨by decide, sevenRescueCatsFlips⟩

#print axioms reviewedChapter349Evidence
#print axioms reviewedCaseHasEvidenceAndDifferentOutcomes
