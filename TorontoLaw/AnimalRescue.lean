import TorontoLaw.Rules

namespace TorontoLaw.AnimalRescue

/-! # Counterfactual audit of the rescue-group cross-reference

Chapter 349 (September 1, 2026 capture), § 349-5B, physical PDF page 9,
sets the six-cat limit and a retention exception. § 349-5C, page 10,
lists § 349-4B, not § 349-5B. § 349-4B, page 7, concerns certain
premises under the prohibited-animal rule. Neither reading below
adjudicates that separate exemption, the lawfulness of a particular
person's conduct, or how the printed cross-reference should be construed.
-/

/-- `printedScope` gives the printed reference no effect on § 349-5B.
`hypotheticalCatReference` asks what changes if the rescue exception
instead names § 349-5B. It is a counterfactual, not a correction. -/
inductive Reading where
  | printedScope
  | hypotheticalCatReference
  deriving Repr, DecidableEq, BEq

structure Facts where
  /-- The counted cats are kept in a single Toronto dwelling unit. -/
  inScope : Truth3
  cats : Nat
  /-- Established only if the individual is a rescue-group member and the
  cats at issue are kept for or on behalf of that group. Mixed cases are
  unresolved unless the supplied facts settle coverage. -/
  qualifyingRescue : Truth3
  /-- Already-established coverage by § 349-5B's legacy retention exception:
  lawful at the applicable statutory date and the same original cats. This
  model does not infer eligibility or settle the date or mixed ownership. -/
  legacyCoversExcess : Truth3
  deriving Repr

def rescueForCatCap (reading : Reading) (qualifies : Truth3) : Truth3 :=
  match reading with
  | .printedScope => .no
  | .hypotheticalCatReference => qualifies

/-- A local test of the cat cap only. `notTriggered` is not permission
to keep particular animals and `triggered` is not a legal judgment. -/
def assess (reading : Reading) (f : Facts) : Finding :=
  finding f.inScope ((rescueForCatCap reading f.qualifyingRescue).either f.legacyCoversExcess)
    (decide (6 < f.cats))

structure EstablishedFacts where
  inScope : Bool
  cats : Nat
  qualifyingRescue : Bool
  legacyCoversExcess : Bool

private def fromBool : Bool → Truth3
  | true => .yes
  | false => .no

def EstablishedFacts.asFacts (f : EstablishedFacts) : Facts :=
  ⟨fromBool f.inScope, f.cats, fromBool f.qualifyingRescue, fromBool f.legacyCoversExcess⟩

/-- Independently state the complete-facts condition as a conjunction of
scope, count, and absences of applicable exceptions. This is a proposition
about one rule, not a string search and not a claim about the entire by-law. -/
def ConditionsMet (reading : Reading) (f : EstablishedFacts) : Prop :=
  f.inScope = true ∧ 6 < f.cats ∧ f.legacyCoversExcess = false ∧
  (reading = .printedScope ∨ f.qualifyingRescue = false)

theorem decisionMatchesConditions (reading : Reading) (f : EstablishedFacts) :
    assess reading f.asFacts = .triggered ↔ ConditionsMet reading f := by
  rcases f with ⟨scope, cats, rescue, legacy⟩
  cases reading <;> cases scope <;> cases rescue <;> cases legacy <;>
    by_cases h : 6 < cats <;>
      simp [EstablishedFacts.asFacts, fromBool, assess, rescueForCatCap, finding,
        Truth3.either, ConditionsMet, h]

/-- When everything needed for a definite change is known, the two readings
differ in this precise direction and only under these premises. -/
theorem establishedFlipIff (f : Facts) :
    (assess .printedScope f = .triggered ∧
      assess .hypotheticalCatReference f = .exceptionApplies) ↔
    f.inScope = .yes ∧ 6 < f.cats ∧ f.qualifyingRescue = .yes ∧
      f.legacyCoversExcess = .no := by
  rcases f with ⟨scope, cats, rescue, legacy⟩
  cases scope <;> cases rescue <;> cases legacy <;>
    by_cases h : 6 < cats <;> simp [assess, rescueForCatCap, finding, Truth3.either, h]

/-- All differences, including cases where one reading returns `unknown`.
No finite bound on the number of cats is assumed. -/
theorem disagreementIff (f : Facts) :
    assess .printedScope f ≠ assess .hypotheticalCatReference f ↔
    f.inScope = .yes ∧ 6 < f.cats ∧
      ((f.qualifyingRescue = .yes ∧ f.legacyCoversExcess ≠ .yes) ∨
        (f.qualifyingRescue = .unknown ∧ f.legacyCoversExcess = .no)) := by
  rcases f with ⟨scope, cats, rescue, legacy⟩
  cases scope <;> cases rescue <;> cases legacy <;>
    by_cases h : 6 < cats <;> simp [assess, rescueForCatCap, finding, Truth3.either, h]

/-- Giving a rescue exception wider reach never creates a cat-count trigger. -/
theorem hypotheticalTriggerImpliesPrintedTrigger (f : Facts) :
    assess .hypotheticalCatReference f = .triggered → assess .printedScope f = .triggered := by
  rcases f with ⟨scope, cats, rescue, legacy⟩
  cases scope <;> cases rescue <;> cases legacy <;>
    by_cases h : 6 < cats <;> simp [assess, rescueForCatCap, finding, Truth3.either, h]

theorem noRescueBothAgree (f : Facts) (h : f.qualifyingRescue = .no) :
    assess .printedScope f = assess .hypotheticalCatReference f := by
  simp [assess, rescueForCatCap, h]

/-- Smallest integer count that can witness a definite effect of switching
the reference, with scope and rescue established and no legacy exception. -/
def sevenRescueCats : Facts := ⟨.yes, 7, .yes, .no⟩

theorem sevenRescueCatsFlips :
    assess .printedScope sevenRescueCats = .triggered ∧
      assess .hypotheticalCatReference sevenRescueCats = .exceptionApplies := by decide

theorem sixRescueCatsDoesNotTrigger :
    assess .printedScope { sevenRescueCats with cats := 6 } = .notTriggered ∧
      assess .hypotheticalCatReference { sevenRescueCats with cats := 6 } = .notTriggered := by decide

theorem sevenCatsWithUnknownRescue :
    assess .printedScope { sevenRescueCats with qualifyingRescue := .unknown } = .triggered ∧
      assess .hypotheticalCatReference { sevenRescueCats with qualifyingRescue := .unknown } = .unknown := by decide

theorem legacyExceptionIndependent (reading : Reading) (rescue : Truth3) :
    assess reading { sevenRescueCats with qualifyingRescue := rescue, legacyCoversExcess := .yes } = .exceptionApplies := by
  cases reading <;> cases rescue <;> decide

/-- A shared witness rules out the claim that no case can satisfy both
count tests. It is not a decision about all animal rules. -/
theorem jointNonTriggerExists :
    ∃ f : Facts, f.inScope = .yes ∧ f.cats = 6 ∧
      assess .printedScope f = .notTriggered ∧
      assess .hypotheticalCatReference f = .notTriggered :=
  ⟨{ sevenRescueCats with cats := 6 }, rfl, rfl, sixRescueCatsDoesNotTrigger⟩

end TorontoLaw.AnimalRescue
