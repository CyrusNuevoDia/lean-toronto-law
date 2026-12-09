# What the models mean

The Lean kernel checks the propositions in `TorontoLaw/Audit.lean` and
`TorontoLaw/Rules.lean`. It does not independently establish the law or turn a
natural-language provision into a theorem. `data/rule-anchors.json` records the
PDF edition date, precise section markers and the SHA-256 of each examined PDF.
The PDFs are not in this repository. None of these three chapter IDs had recent
amendment links *on either of the index views in this snapshot*. That does not
guarantee that the chapter, date or law is current in another context.

## Reading outcomes

- **triggered**: the supplied facts satisfy the selected test under this model;
  no modelled exception is established.
- **notTriggered**: the selected condition is not met; no inference about any
  other section, regulation or obligation.
- **exceptionApplies**: an input identifies an otherwise-triggering case as
  covered by the named exception. The program does not adjudicate the exception.
- **outsideScope**: a positive reason the selected modeled subject does not apply.
- **unknown**: a classification or relevant exception necessary for the
  conclusion was not established. Unknown is not treated as permission.

## 349: dog limit at a Toronto dwelling unit

[§ 349-5A, PDF page 9](https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=9)
sets the general three-dog limit and addresses the retention of specified
lawfully kept grandfathered animals. [§ 349-5C and D, page 10](https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10)
describe qualifying rescue-group members and the non-counting of service
animals required by persons with a disability. These predicates are input
facts, not guessed from raw dates or a claimed group affiliation. For example,
a general affinity with a rescue group is not enough to prove that the dogs
are kept on behalf of it. The rule requires the stay-in-scope condition to be
established. Cats, rabbits, guinea pigs, breeding, species restrictions and
licensing are not evaluated.

## 349: combined rabbit and guinea pig limit

[§ 349-5C, E, F(1), and F(2), PDF page 10](https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10)
supply the rescue-group exception, combined general cap of four, and
two alternatives for retaining original animals. The cutoff for lawful
keeping is December 1, 2022. A keeper originally above the general cap
can retain qualifying original animals; a keeper originally at ten or
more is limited to ten of those animals. Neither part creates slots
for replacements.

The model takes the combined rabbit and guinea pig counts, whether
the rescue exception covers this combination, and, if established,
the lawful cutoff count and the number of qualifying originals still
kept. It does not infer past ownership from a current count. It returns
`unknown` for conflicting evidence or mixed retained and new animals
when the supplied facts do not settle coverage below the legacy
ceiling. This evaluates the specified count rule only, not the general
legality of keeping any particular animal.

## 489: turfgrass cutting duty

[§§ 489-1 and 489-2A, PDF page 2](https://www.toronto.ca/legdocs/municode/1184_489.pdf#page=2)
supply the definition of turfgrass and the private-land cut threshold of more
than 20 centimetres in height or length. The fixture classifies “owner or
occupant, their private land, and actual turfgrass” as one scope predicate.
Whole millimetres avoid float rounding at the equality case; real measurements
near the threshold require evidence that the measurement itself is trustworthy.
[§ 489-4, page 5](https://www.toronto.ca/legdocs/municode/1184_489.pdf#page=5)
preserves independent highway rights/duties and provincial Weed Control Act
enforcement; those are not decided by this model. Height tests for all plants
or general garden legality are deliberately excluded.

## 591: clearly audible construction

[§ 591-2.3, PDF page 6](https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=6)
sets a nighttime window, extended to 09:00 Saturday, and an all-day rule Sunday
or on a statutory holiday. [§§ 591-3.1 and 591-3.2, page 10](https://www.toronto.ca/legdocs/municode/1184_591.pdf#page=10)
cover specified exempt activity and the permit mechanism. Inputs say whether
sound is clearly audible from construction or construction equipment in the
city, whether the day is a statutory holiday, and whether a relevant exception
applies. Merely applying for a permit does not establish the exception.

The encoded time window is half-open: 19:00 is included, and the morning cutoff
is not. That is a documented reading used for integer local-clock minutes, not
an independent judicial finding about endpoints or clock changes. No claim is
made about how to prove audibility, holiday calendars, other noise categories,
government authorizations, or the legality of any construction project.
