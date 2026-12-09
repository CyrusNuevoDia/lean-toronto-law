namespace TorontoLaw

/-- Part numbers retain the City Clerk's classification. -/
inductive Part where
  | part1 | part2 | part3
  deriving Repr, DecidableEq, BEq

def Part.number : Part → Nat
  | .part1 => 1
  | .part2 => 2
  | .part3 => 3

structure Amendment where
  label : String
  url : String
  deriving Repr, DecidableEq, BEq

/-- A row of an official index. A missing link is an observation, not a repeal. -/
structure Chapter where
  number : Nat
  part : Part
  title : String
  url : Option String
  reserved : Bool
  scheduleAmendmentsThrough : Option String
  amendments : List Amendment
  deriving Repr, DecidableEq, BEq

/-- A client-side input bound, NOT a count of enacted or in-force by-laws. -/
structure BylawBound where
  year : Nat
  maxNumber : Nat
  deriving Repr, DecidableEq, BEq

/-- Locator and digest for the edition selected for manual rule review. -/
structure RuleAnchor where
  id : String
  chapter : Nat
  title : String
  url : String
  sections : List String
  pdfPage : Nat
  editionDate : String
  sha256 : String
  deriving Repr, DecidableEq, BEq

end TorontoLaw
