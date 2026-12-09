import Lean

/-! Feasibility certificates for conjunctive bounds on one natural-number
quantity. The caller has to establish a common scope, unit, and event origin
before translating text to bounds. No source words or evidence labels enter
the solver, and its result cannot establish that the translation is correct. -/

namespace MunicipalAudit

inductive Bound where
  | atLeast (value : Nat)
  | atMost (value : Nat)
  | before (value : Nat)
  deriving DecidableEq, Repr

def Bound.holds (x : Nat) : Bound → Prop
  | .atLeast lo => lo ≤ x
  | .atMost hi => x ≤ hi
  | .before hi => x < hi

def Holds (x : Nat) (bounds : List Bound) : Prop :=
  ∀ b ∈ bounds, b.holds x

def floor : List Bound → Nat
  | [] => 0
  | .atLeast n :: rest => max n (floor rest)
  | .atMost _ :: rest | .before _ :: rest => floor rest

def upperPass (x : Nat) : List Bound → Bool
  | [] => true
  | .atLeast _ :: rest => upperPass x rest
  | .atMost hi :: rest => decide (x ≤ hi) && upperPass x rest
  | .before hi :: rest => decide (x < hi) && upperPass x rest

private theorem holds_iff (x : Nat) (bounds : List Bound) :
    Holds x bounds ↔ floor bounds ≤ x ∧ upperPass x bounds = true := by
  induction bounds with
  | nil => simp [Holds, floor, upperPass]
  | cons b rest ih =>
    change (∀ c ∈ b :: rest, Bound.holds x c) ↔ _
    rw [List.forall_mem_cons]
    change b.holds x ∧ Holds x rest ↔ _
    rw [ih]
    cases b <;> simp [Bound.holds, floor, upperPass, Nat.max_le, and_assoc, and_left_comm]

private theorem upperPass_down (bounds : List Bound) {x y : Nat}
    (hxy : x ≤ y) (hy : upperPass y bounds = true) : upperPass x bounds = true := by
  induction bounds with
  | nil => rfl
  | cons b rest ih =>
    cases b with
    | atLeast n => exact ih hy
    | atMost n =>
      simp only [upperPass, Bool.and_eq_true, decide_eq_true_eq] at hy ⊢
      exact ⟨Nat.le_trans hxy hy.1, ih hy.2⟩
    | before n =>
      simp only [upperPass, Bool.and_eq_true, decide_eq_true_eq] at hy ⊢
      exact ⟨Nat.lt_of_le_of_lt hxy hy.1, ih hy.2⟩

/-- A feasible result carries the least solution; conflict excludes every
value, not just the values at the cited thresholds. -/
inductive Certificate (bounds : List Bound) : Type where
  | feasible (value : Nat) (valid : Holds value bounds)
      (least : ∀ x, Holds x bounds → value ≤ x)
  | conflict (impossible : ∀ x, ¬ Holds x bounds)

def solve (bounds : List Bound) : Certificate bounds :=
  if h : upperPass (floor bounds) bounds = true then
    .feasible (floor bounds) ((holds_iff _ bounds).2 ⟨Nat.le_refl _, h⟩)
      (fun _ valid => ((holds_iff _ bounds).1 valid).1)
  else
    .conflict (fun x valid =>
      let hx := (holds_iff x bounds).1 valid
      h (upperPass_down bounds hx.1 hx.2))

def Certificate.witness? {bounds : List Bound} : Certificate bounds → Option Nat
  | .feasible x _ _ => some x
  | .conflict _ => none

/-- Against the mathematical predicate, not against the input text. -/
theorem witness_iff_feasible (bounds : List Bound) :
    (solve bounds).witness?.isSome = true ↔ ∃ x, Holds x bounds := by
  cases solve bounds with
  | feasible x h _ => exact ⟨fun _ => ⟨x, h⟩, fun _ => rfl⟩
  | conflict h => simp [Certificate.witness?, show ¬(∃ x, Holds x bounds) from
      fun ⟨x, hx⟩ => h x hx]

theorem incompatible_iff_no_witness (bounds : List Bound) :
    (solve bounds).witness? = none ↔ ∀ x, ¬ Holds x bounds := by
  cases solve bounds with
  | feasible x valid _ =>
    simp [Certificate.witness?, show ¬(∀ x, ¬ Holds x bounds) from fun h => h x valid]
  | conflict h => simp [Certificate.witness?, h]

end MunicipalAudit
