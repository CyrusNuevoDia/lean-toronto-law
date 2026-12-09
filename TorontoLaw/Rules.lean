import TorontoLaw.Audit

namespace TorontoLaw

/-- Facts are supplied from outside the model. Unknown does not become false. -/
inductive Truth3 where
  | yes | no | unknown
  deriving Repr, DecidableEq, BEq

def Truth3.either : Truth3 → Truth3 → Truth3
  | .yes, _ | _, .yes => .yes
  | .no, .no => .no
  | _, _ => .unknown

inductive Finding where
  | triggered
  | notTriggered
  | exceptionApplies
  | outsideScope
  | unknown
  deriving Repr, DecidableEq, BEq

/-- Only the named rule is evaluated. A result is not an overall compliance finding. -/
def finding (inScope exception : Truth3) (condition : Bool) : Finding :=
  match inScope with
  | .no => .outsideScope
  | .unknown => .unknown
  | .yes =>
    if condition then
      match exception with
      | .no => .triggered
      | .yes => .exceptionApplies
      | .unknown => .unknown
    else .notTriggered

namespace Dogs

/-! Ch. 349, § 349-5A, C, D. Source edition and location are in ruleAnchors. -/

structure Facts where
  /-- Dogs kept in or about the same Toronto dwelling unit. -/
  inScope : Truth3
  /-- Number of dogs other than service animals required by persons with a disability. -/
  countedDogs : Nat
  requiredServiceDogs : Nat
  /-- Applicant is a rescue group member keeping the dogs for or on behalf of the group. -/
  rescueException : Truth3
  /-- Excess dogs are the lawfully kept, individually grandfathered dogs still retainable. -/
  grandfatheredExcess : Truth3

def assess (f : Facts) : Finding :=
  finding f.inScope (f.rescueException.either f.grandfatheredExcess) (decide (3 < f.countedDogs))

/-- Holding the counted dogs and case facts fixed, required service dogs do not alter this rule. -/
theorem requiredServiceDogsDoNotChangeResult (f : Facts) (n : Nat) :
    assess { f with requiredServiceDogs := n } = assess f := rfl

theorem baselineCap (n : Nat) :
    assess ⟨.yes, n, 0, .no, .no⟩ = .triggered ↔ 3 < n := by
  by_cases h : 3 < n <;> simp [assess, finding, Truth3.either, h]

theorem qualifyingRescueAtFour :
    assess ⟨.yes, 4, 0, .yes, .no⟩ = .exceptionApplies := by decide

theorem unknownGrandfatheringAtFour :
    assess ⟨.yes, 4, 0, .no, .unknown⟩ = .unknown := by decide

end Dogs

namespace RabbitsAndGuineaPigs

/-! § 349-5C, E, F(1)–(2), September 1, 2026 capture, physical PDF page 10.
Counts and eligibility are facts supplied to a bounded rule, not adjudications. -/

inductive Legacy where
  | none
  | unknown
  /-- The cutoff count is the number lawfully kept on December 1, 2022.
  The retained count identifies original animals still kept; it excludes replacements. -/
  | verified (cutoff : Nat) (retained : Nat)
  deriving Repr, DecidableEq, BEq

structure Facts where
  /-- All counted animals are in or about the same Toronto dwelling unit. -/
  inScope : Truth3
  rabbits : Nat
  guineaPigs : Nat
  /-- An individual rescue-group member keeps this combination of animals for
  or on behalf of the group. Unresolved mixed cases are supplied as unknown. -/
  rescueCoversCombination : Truth3
  legacy : Legacy
  deriving Repr

/-- For the excess-count exception, distinguish retaining the actual original
animals from filling a slot with replacements. The model doesn't settle mixed
retained and new animals below the legacy ceiling. -/
def retentionCovers (total : Nat) : Legacy → Truth3
  | .unknown => .unknown
  | .none => .no
  | .verified cutoff retained =>
    if retained > total ∨ retained > cutoff then .unknown
    else if cutoff ≤ 4 ∨ retained = 0 then .no
    else if 10 ≤ cutoff ∧ 10 < retained then .no
    else if retained = total then .yes else .unknown

def assess (f : Facts) : Finding :=
  let total := f.rabbits + f.guineaPigs
  finding f.inScope (f.rescueCoversCombination.either (retentionCovers total f.legacy))
    (decide (4 < total))

theorem combinedGeneralBoundary (rabbits guineaPigs : Nat) :
    assess ⟨.yes, rabbits, guineaPigs, .no, .none⟩ = .triggered ↔
      4 < rabbits + guineaPigs := by
  by_cases h : 4 < rabbits + guineaPigs <;> simp [assess, finding, Truth3.either, retentionCovers, h]

theorem exactlyFourCombined :
    assess ⟨.yes, 2, 2, .no, .none⟩ = .notTriggered := by decide

theorem originalTenStillCovered :
    assess ⟨.yes, 5, 5, .no, .verified 12 10⟩ = .exceptionApplies := by decide

theorem originalElevenNotCovered :
    assess ⟨.yes, 5, 6, .no, .verified 12 11⟩ = .triggered := by decide

theorem noInventedReplacementPermission :
    assess ⟨.yes, 3, 3, .no, .verified 7 5⟩ = .unknown := by decide

theorem qualifyingRescueAtFive :
    assess ⟨.yes, 2, 3, .yes, .none⟩ = .exceptionApplies := by decide

theorem inconsistentRetainedCountIsUnknown :
    assess ⟨.yes, 4, 2, .no, .verified 5 6⟩ = .unknown := by decide

end RabbitsAndGuineaPigs

namespace Turfgrass

/-! Ch. 489, §§ 489-1, 489-2A. Dimensions are measured in whole millimetres. -/

structure Facts where
  /-- Owner or occupant, their private land, and growth is turfgrass as defined in § 489-1. -/
  inScope : Truth3
  heightMm : Nat
  lengthMm : Nat

def assess (f : Facts) : Finding :=
  finding f.inScope .no (decide (200 < f.heightMm ∨ 200 < f.lengthMm))

theorem exceedsEitherDimension (h l : Nat) :
    assess ⟨.yes, h, l⟩ = .triggered ↔ 200 < h ∨ 200 < l := by
  by_cases hv : 200 < h ∨ 200 < l <;> simp [assess, finding, hv]

theorem exactlyTwentyCentimetresNotTrigger :
    assess ⟨.yes, 200, 200⟩ = .notTriggered := by decide

theorem excessLengthIsSufficient :
    assess ⟨.yes, 100, 201⟩ = .triggered := by decide

theorem otherGrowthOutsideScope :
    assess ⟨.no, 800, 800⟩ = .outsideScope := by decide

end Turfgrass

namespace ConstructionNoise

/-! Ch. 591, § 591-2.3 and selected exemptions. See docs/MODELS.md for boundaries. -/

inductive Day where
  | ordinaryWeekday | saturday | sunday
  deriving Repr, DecidableEq, BEq

abbrev Minute := Fin 1440

structure Facts where
  /-- Clearly audible construction or construction-equipment sound, in Toronto. -/
  inScope : Truth3
  day : Day
  statutoryHoliday : Bool
  localMinute : Minute
  /-- An applicable § 591-3.1 exemption or valid covering permit under § 591-3.2. -/
  exception : Truth3

def restrictedHours (day : Day) (holiday : Bool) (minute : Minute) : Bool :=
  if holiday then true else
    match day with
    | .sunday => true
    | .saturday => decide (minute.val < 9 * 60 ∨ 19 * 60 ≤ minute.val)
    | .ordinaryWeekday => decide (minute.val < 7 * 60 ∨ 19 * 60 ≤ minute.val)

def assess (f : Facts) : Finding :=
  finding f.inScope f.exception (restrictedHours f.day f.statutoryHoliday f.localMinute)

theorem statutoryHolidayAllDay (day : Day) (minute : Minute) :
    restrictedHours day true minute = true := rfl

theorem sundayAllDay (holiday : Bool) (minute : Minute) :
    restrictedHours .sunday holiday minute = true := by cases holiday <;> rfl

theorem saturdayToTheMinute :
    restrictedHours .saturday false ⟨539, by decide⟩ = true ∧
    restrictedHours .saturday false ⟨540, by decide⟩ = false := by decide

theorem eveningToTheMinute :
    restrictedHours .ordinaryWeekday false ⟨1139, by decide⟩ = false ∧
    restrictedHours .ordinaryWeekday false ⟨1140, by decide⟩ = true := by decide

theorem validExceptionAtNight (d : Day) (h : Bool) :
    assess ⟨.yes, d, h, ⟨1200, by decide⟩, .yes⟩ = .exceptionApplies := by
  cases d <;> cases h <;> decide

end ConstructionNoise

structure Demo where
  id : String
  anchor : String
  input : String
  expected : Finding
  actual : Finding
  deriving Repr

def examples : List Demo :=
  [
    ⟨"dogs-boundary", "dogs-cap", "3 counted dogs plus 2 required service dogs; no exceptions", .notTriggered,
      Dogs.assess ⟨.yes, 3, 2, .no, .no⟩⟩,
    ⟨"dogs-four", "dogs-cap", "4 counted dogs; no exceptions", .triggered,
      Dogs.assess ⟨.yes, 4, 0, .no, .no⟩⟩,
    ⟨"dogs-rescue", "dogs-cap", "4 counted dogs; rescue conditions established", .exceptionApplies,
      Dogs.assess ⟨.yes, 4, 0, .yes, .no⟩⟩,
    ⟨"dogs-unknown", "dogs-cap", "4 counted dogs; retained-dog exception unknown", .unknown,
      Dogs.assess ⟨.yes, 4, 0, .no, .unknown⟩⟩,
    ⟨"rabbits-guinea-pigs-four", "rabbits-guinea-pigs-cap", "2 rabbits and 2 guinea pigs; no exceptions", .notTriggered,
      RabbitsAndGuineaPigs.assess ⟨.yes, 2, 2, .no, .none⟩⟩,
    ⟨"rabbits-guinea-pigs-five", "rabbits-guinea-pigs-cap", "2 rabbits and 3 guinea pigs; no exceptions", .triggered,
      RabbitsAndGuineaPigs.assess ⟨.yes, 2, 3, .no, .none⟩⟩,
    ⟨"rabbits-guinea-pigs-retain-ten", "rabbits-guinea-pigs-cap", "10 of 12 original lawful animals retained; no rescue exception", .exceptionApplies,
      RabbitsAndGuineaPigs.assess ⟨.yes, 5, 5, .no, .verified 12 10⟩⟩,
    ⟨"rabbits-guinea-pigs-retain-eleven", "rabbits-guinea-pigs-cap", "11 of 12 original lawful animals retained; no rescue exception", .triggered,
      RabbitsAndGuineaPigs.assess ⟨.yes, 5, 6, .no, .verified 12 11⟩⟩,
    ⟨"turfgrass-equality", "turfgrass-cut", "200 mm height, 200 mm length; qualifying private turf", .notTriggered,
      Turfgrass.assess ⟨.yes, 200, 200⟩⟩,
    ⟨"turfgrass-length", "turfgrass-cut", "100 mm height, 201 mm length; qualifying private turf", .triggered,
      Turfgrass.assess ⟨.yes, 100, 201⟩⟩,
    ⟨"turfgrass-unknown", "turfgrass-cut", "450 mm growth; turfgrass classification unknown", .unknown,
      Turfgrass.assess ⟨.unknown, 450, 450⟩⟩,
    ⟨"construction-saturday-0859", "construction-noise", "Saturday 08:59, clearly audible, no exception", .triggered,
      ConstructionNoise.assess ⟨.yes, .saturday, false, ⟨539, by decide⟩, .no⟩⟩,
    ⟨"construction-saturday-0900", "construction-noise", "Saturday 09:00, clearly audible, no exception", .notTriggered,
      ConstructionNoise.assess ⟨.yes, .saturday, false, ⟨540, by decide⟩, .no⟩⟩,
    ⟨"construction-holiday", "construction-noise", "Statutory holiday at noon, clearly audible, no exception", .triggered,
      ConstructionNoise.assess ⟨.yes, .ordinaryWeekday, true, ⟨720, by decide⟩, .no⟩⟩,
    ⟨"construction-permit", "construction-noise", "Saturday 20:00, clearly audible, valid covering permit", .exceptionApplies,
      ConstructionNoise.assess ⟨.yes, .saturday, false, ⟨1200, by decide⟩, .yes⟩⟩
  ]

theorem allExamplesVerified :
    (examples.all fun c => c.actual == c.expected && (lookupRule c.anchor).isSome) = true := by decide

end TorontoLaw
