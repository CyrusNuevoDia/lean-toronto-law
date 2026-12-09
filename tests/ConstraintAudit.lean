import TorontoLaw.ConstraintAudit
open MunicipalAudit

-- Federal regression, not a municipal legal finding. One sponsor, one
-- elapsed-time clock, in whole hours. Both prohibitions are minimum waits.
-- https://www.ecfr.gov/current/title-21/chapter-I/subchapter-E/part-520/section-520.441#p-520.441(d)(4)(iii)(C)
private def overlappingMinimums : List Bound := [.atLeast (5 * 24), .atLeast 24]

theorem overlappingMinimumsHaveWitness :
    (solve overlappingMinimums).witness? = some 120 := by decide

theorem witnessSatisfiesFederalBounds : Holds 120 overlappingMinimums := by
  simp [overlappingMinimums, Holds, Bound.holds]

theorem precedingHourFailsFederalBounds : ¬ Holds 119 overlappingMinimums := by
  simp [overlappingMinimums, Holds, Bound.holds]

-- Synthetic positive control. Neither restriction alone is impossible.
theorem oppositeBoundsConflict : ∀ x, ¬ Holds x [.atLeast 120, .atMost 24] := by
  apply (incompatible_iff_no_witness _).mp
  decide

example : (solve [.atLeast 120]).witness? = some 120 := by decide
example : (solve [.atMost 24]).witness? = some 0 := by decide

-- Inclusive endpoint and exclusive endpoint are not interchangeable.
theorem closedIntervalContainsItsOnlyPoint :
    (solve [.atMost 24, .atLeast 24]).witness? = some 24 := by decide

theorem halfOpenIntervalIsEmpty :
    (solve [.atLeast 24, .before 24]).witness? = none := by decide

example : (solve [.before 0]).witness? = none := by decide

#print axioms MunicipalAudit.witness_iff_feasible
#print axioms MunicipalAudit.incompatible_iff_no_witness
#print axioms overlappingMinimumsHaveWitness
#print axioms witnessSatisfiesFederalBounds
#print axioms precedingHourFailsFederalBounds
#print axioms oppositeBoundsConflict
#print axioms closedIntervalContainsItsOnlyPoint
#print axioms halfOpenIntervalIsEmpty
