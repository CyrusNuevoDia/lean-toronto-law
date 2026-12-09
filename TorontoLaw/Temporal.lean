import TorontoLaw.Source

namespace TorontoLaw.Temporal

/-- Ordered YYYYMMDD key for the three ISO calendar dates observed below.
Not a calendar validator; the result concerns this one repeal event only. -/
abbrev IsoDay := Nat

structure RepealEvidence where
  chapter : Nat
  bylawId : String
  enacted : IsoDay
  effective : IsoDay
  url : String
  deriving DecidableEq, Repr

/-- City of Toronto, By-law 507-2026, signed page two:
s. 2 is the Chapter 832 repeal; s. 3 gives its date of effect.
The signature block on that same page supplies the date of enactment. -/
def chapter832 : RepealEvidence :=
  ⟨832, "507-2026", 20260521, 20260930,
   "https://www.toronto.ca/legdocs/bylaws/2026/law0507.pdf#page=2"⟩

def isCalendarDay (key : IsoDay) : Bool :=
  let year := key / 10000
  let month := (key / 100) % 100
  let day := key % 100
  let leap := year % 400 == 0 || (year % 4 == 0 && year % 100 != 0)
  let maxDay := if month == 2 then (if leap then 29 else 28)
                else if [4, 6, 9, 11].contains month then 30 else 31
  decide (0 < year ∧ 1 ≤ month ∧ month ≤ 12 ∧ 1 ≤ day ∧ day ≤ maxDay)

def repealEffective (event : RepealEvidence) (asOf : IsoDay) : Bool :=
  decide (event.effective ≤ asOf)

theorem enactmentPrecedesEffect : chapter832.enacted < chapter832.effective := by decide

theorem enactmentDateDoesNotTriggerRepeal :
    repealEffective chapter832 20260521 = false := by decide

theorem september29NotYetEffective :
    repealEffective chapter832 20260929 = false := by decide

theorem september30Effective :
    repealEffective chapter832 20260930 = true := by decide

theorem boundaryIsTheEffectiveDate (asOf : IsoDay) :
    repealEffective chapter832 asOf = true ↔ 20260930 ≤ asOf := by
  change decide (20260930 ≤ asOf) = true ↔ 20260930 ≤ asOf
  constructor
  · exact of_decide_eq_true
  · exact decide_eq_true

end TorontoLaw.Temporal
