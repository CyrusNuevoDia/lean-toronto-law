# What the models mean

The Lean kernel checks the propositions in the audit and model modules. It does not independently establish the law or turn a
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
established. This dog rule does not evaluate cats, rabbits, guinea pigs, breeding,
species restrictions, or licensing.

## 349: what if the rescue exception named the cat limit?

The [six-cat limit, § 349-5B, PDF page 9][cat-cap] has a retention
exception for certain originally kept cats. The [rescue-group provision,
§ 349-5C, PDF page 10][rescue] names `349-4B` instead.
[§ 349-4B, PDF page 7][other-exemption] concerns some organization
premises and the separate prohibited-animal rule. The same number
appears in [the 2022 by-law, page 2][animal-enactment].

[The cat-cap model](../TorontoLaw/AnimalRescue.lean) asks one question:
*does it affect the result if you give that rescue exception reach over
§ 349-5B?* One reading gives the printed citation no effect on the cat
cap. The other substitutes the cat-cap reference as an explicit
hypothesis. It doesn't change the source text, settle how a court should
read it, or model the legal effect on the separate prohibited-animal rule.

From the repository root, run:

```sh
lake exe toronto-law rescue-fork
lake build +TorontoCompiled.C349.P1 +TorontoLaw.AnimalRescue
lake env lean tests/AnimalRescueSource.lean
```

| Supplied case, all in scope | Printed citation's scope | With hypothetical cat reference |
| --- | --- | --- |
| Six qualifying rescue cats, no legacy exception | Not triggered | Not triggered |
| Seven qualifying rescue cats, no legacy exception | Triggered | Exception applies |
| Seven cats, rescue eligibility unknown, no legacy exception | Triggered | Unknown |
| Seven cats with an established legacy retention exception | Exception applies | Exception applies |

Lean proves **exactly when an established trigger becomes an established
exception**: the cats are in scope, there are more than six, the rescue
qualification is established, and no legacy exception covers the excess.
It also proves when any result differs, including uncertain results, and
that extending the exception cannot introduce a trigger. These proofs
quantify over all natural-number counts, not just the examples. The first
row shows a case where neither interpretation triggers the cap. The
second shows the smallest count where the two can give different definite
answers. They are separate readings, not contradictory obligations in a
single law.

The source test checks the exact citation and the two targets against
the actual published Lean text. A separate proposition spells out the
complete-facts condition and Lean proves the decision procedure agrees
with it. Neither check proves the model is the correct interpretation
of the text. In particular, you supply rescue qualification and legacy
eligibility; the model doesn't infer an applicable historical cutoff,
decide mixed personal and rescue holdings, or determine whether someone
may lawfully keep an animal.

[cat-cap]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=9
[rescue]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=10
[other-exemption]: https://www.toronto.ca/legdocs/municode/1184_349.pdf#page=7
[animal-enactment]: https://www.toronto.ca/legdocs/bylaws/2022/law1065.pdf#page=2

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
