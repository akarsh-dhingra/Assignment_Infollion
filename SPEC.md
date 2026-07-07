# `oracle.quote()` pricing specification

This document describes every pricing rule discovered by black-box
experimentation against `oracle.quote()`. No rule here was derived by
reading `oracle.py`'s implementation -- every rule below is backed by
controlled `quote()` calls (see [Investigation process](#investigation-process)
and the scripts listed there). `my_quote.py` implements exactly this
specification and never imports `oracle`.

## Overall formula

```
tier      = ceil(weight_kg / 0.5)              # number of half-kg blocks, rounded up
subtotal  = 20 * tier + 2.5 * distance_km

if category == "electronics": subtotal *= 1.3
if category == "fragile":     subtotal += 150
# "standard", "books", "clothing", "food" leave subtotal unchanged

if subtotal > 800: subtotal *= 0.9             # bulk/long-shipment discount

if coupon == "WELCOME10": subtotal -= 100      # exact, case-sensitive match

# `express` has no effect on price

price = round(subtotal, 2)
```

Each piece is explained below with plain-English reasoning and example queries.

## Rule 1: Weight is billed in half-kilogram blocks, rounded up

The weight charge is not `rate * weight_kg` directly. Instead, the weight is
first rounded **up** to the next 0.5 kg block, and each block costs a flat
$20, i.e. `weight_charge = 20 * ceil(weight_kg / 0.5)`.

This was found by sweeping `weight_kg` from 0.1 to 100 kg at a fixed
distance and category, and observing that many different weights produced
the *exact same* price (a "plateau"), with the price jumping by $20 right
after crossing each 0.5 kg boundary.

**Example:** `quote(2.0, 100, "standard")` and `quote(2.01, 100, "standard")`
differ even though the weight barely changed, because 2.0 kg and 2.01 kg
round up to different tiers:

```python
quote(2.0, 100, "standard")   # -> 330.0  (tier = ceil(2.0/0.5) = 4)
quote(2.01, 100, "standard")  # -> 350.0  (tier = ceil(2.01/0.5) = 5, one block heavier)
```

## Rule 2: Distance is billed continuously at $2.5/km

Unlike weight, the distance charge is a plain linear rate with no
rounding or tiering: `distance_charge = 2.5 * distance_km`. Every 1 km
increase in distance increases the price by exactly $2.50 (before any
category/discount adjustments), at every distance tested from 1 km to
5000 km.

**Example:**

```python
quote(2.0, 99, "standard")   # -> 327.5
quote(2.0, 100, "standard")  # -> 330.0   (+2.5 for the extra km)
```

## Rule 3: Category adjustments

- **`electronics`**: multiplies the subtotal (weight + distance charge) by
  **1.3** (a 30% surcharge).
- **`fragile`**: adds a flat **$150** handling fee to the subtotal.
- **`standard`, `books`, `clothing`, `food`**: no adjustment at all --
  these four categories are priced identically to each other.

**Example** (all at `weight_kg=2.0, distance_km=100`, subtotal = $80 + $250 = $330):

```python
quote(2.0, 100, "standard")     # -> 330.0
quote(2.0, 100, "electronics")  # -> 429.0   (330 * 1.3)
quote(2.0, 100, "fragile")      # -> 480.0   (330 + 150)
quote(2.0, 100, "books")        # -> 330.0   (same as standard)
quote(2.0, 100, "clothing")     # -> 330.0   (same as standard)
quote(2.0, 100, "food")         # -> 330.0   (same as standard)
```

Important: the category adjustment is applied to the subtotal **before**
the bulk-discount check in Rule 4 -- so a category surcharge can itself
push an order over the discount threshold (see Rule 4's example).

## Rule 4: Orders over $800 (after category adjustment) get 10% off

If the subtotal, **after** applying the category adjustment, is strictly
greater than $800, the entire amount is multiplied by 0.9 (a 10% discount).
At exactly $800 there is no discount; the threshold is strict ("> 800",
not ">= 800").

**Example:** at `weight_kg=20, distance_km=100` the base subtotal
(weight + distance) is `20*40 + 2.5*100 = 800 + 250 = 1050`, which is over
$800, so it gets discounted:

```python
quote(20, 100, "standard")  # -> 945.0   (1050 * 0.9)
```

This rule can also be triggered *by* a category surcharge even when the
base subtotal alone would not have crossed $800 -- e.g. at
`weight_kg=10, distance_km=100` the base subtotal is exactly `650`, but the
`electronics` surcharge pushes it to `650 * 1.3 = 845`, which *does* cross
the threshold and gets the 10% discount applied on top:

```python
quote(10, 100, "standard")     # -> 650.0    (845 would exceed 800, but standard has no surcharge)
quote(10, 100, "electronics")  # -> 760.5    (650 * 1.3 = 845 > 800, so 845 * 0.9 = 760.5)
```

The exact boundary (verified for several weights):

```python
quote(2, 288.0, "standard")   # -> 800.0    (subtotal exactly 800: no discount)
quote(2, 288.01, "standard")  # -> 720.02   (subtotal 800.025: discount applies)
```

## Rule 5: Coupon `"WELCOME10"` is a flat $100 off, applied last

If `coupon` is the exact, case-sensitive string `"WELCOME10"`, $100 is
subtracted from the price -- **after** the category adjustment and the
bulk discount from Rule 4. It is a flat dollar amount, not a percentage,
and it is applied regardless of how large or small the order is. There is
**no floor at zero** -- if the discount exceeds the order total, the
result is a negative price.

Any other string (wrong case like `"welcome10"`, an unknown code, or a
code with extra whitespace) has no effect at all -- there's no partial
matching or normalization.

**Example:**

```python
quote(2.0, 100, "standard", coupon="WELCOME10")  # -> 230.0   (330 - 100)
quote(2.0, 100, "standard", coupon="welcome10")  # -> 330.0   (case-sensitive: no discount)
quote(1.0, 1.0, "standard", coupon="WELCOME10")  # -> -57.5   (goes negative, not clamped)
```

## Rule 6: `express` has no effect on price

Across every combination tested (different weights, distances,
categories, and combined with the coupon), setting `express=True` never
changed the returned price compared to `express=False`. This flag appears
to be a documented part of the API surface that simply doesn't affect
pricing in this implementation.

```python
quote(2.0, 100, "standard")                 # -> 330.0
quote(2.0, 100, "standard", express=True)    # -> 330.0   (identical)
```

## Rule 7: Rounding

The final price is rounded to 2 decimal places, matching the docstring
("Price, rounded to 2 decimals"). `my_quote.py`'s implementation, using
plain Python floats and `round(x, 2)` in the same order of operations as
above, matched the oracle exactly across 100,000+ randomized test cases
(see `verify.py`) -- no rounding discrepancies were observed once the
formula itself was correct.

---

## Investigation process

- Started from the 10 example `quote()` calls already in `tasks.md`, which
  hinted that `electronics` looked like a 1.3x multiplier and
  `"WELCOME10"` looked like a discount, but weren't enough data points to
  be sure of anything (e.g. `express=True` looked like a no-op, but only
  one input combination had been tried).
- Built `investigate.py`, a harness that sweeps each parameter
  (`weight_kg`, `distance_km`, `category`, `express`, `coupon`) one at a
  time while holding the others fixed, logging every `(inputs, output)`
  pair to `investigation_log.json` for reproducibility.
- The weight sweep showed clear "plateaus" (many different weights giving
  the identical price), which led directly to the half-kilogram
  ceiling-rounding rule (Rule 1); the distance sweep showed a perfectly
  clean $2.5/km linear rate with no such plateaus (Rule 2).
- **Incorrect hypothesis (later disproved):** early testing only combined
  heavy weights with *long* distances, and all of those cases fit a theory
  that packages heavier than 13.5 kg used an entirely different rate plan
  ($18 per half-kg block, $2.25/km, instead of $20/$2.5). This looked very
  solid at first -- it matched dozens of test points (`grid_probe.py`,
  `grid_probe2.py`). It was only disproved after testing *heavy weight +
  short distance* combinations (`category_probe.py`), which broke the
  pattern. The real explanation: $20 x 0.9 = $18 and $2.5 x 0.9 = $2.25,
  so a flat 10%-off-over-$800 rule (Rule 4) is *algebraically
  indistinguishable* from a different rate plan in any test case that
  happens to already be over the $800 threshold -- which every one of the
  initial "heavy weight" tests was, purely by coincidence of the distances
  chosen.
- Chased a second red herring while the two-rate-plan theory was still
  believed: roughly 6% of random test inputs disagreed with the model by
  exactly $0.01, which looked like a floating-point rounding-tie problem.
  `rounding_probe.py`/`rounding_probe2.py`/`rounding_probe3.py` tried
  `Decimal` arithmetic, `ROUND_HALF_UP`, `ROUND_HALF_EVEN`, and several
  operation orderings to chase it down. Once the real single-rate-plus-
  threshold formula (above) replaced the two-rate-plan theory, *all* of
  these "rounding" mismatches disappeared -- they were symptoms of the
  wrong formula, not actual floating-point issues.
- Used `threshold_probe.py` to binary-search the exact discount boundary
  and confirmed it is a strict "`> 800`" (not "`>= 800`") on the
  category-adjusted subtotal.
- Used `category_probe.py` to confirm the `electronics` multiplier (1.3x)
  and `fragile` fee ($150) are constants that don't depend on weight or
  distance, and that all category effects apply to the subtotal *before*
  the $800 discount check (explaining the `(10, 100, "electronics")`
  anomaly above).
- Confirmed `express` never changes price across 15+ varied
  weight/distance/category/coupon combinations, and that the coupon match
  is an exact, case-sensitive string comparison with no floor on the
  resulting price.
- Final implementation (`my_quote.py`) was validated with `verify.py`
  against 20,000+ randomized inputs plus explicit boundary-condition
  cases, then a follow-up 100,000-iteration stress test, both with **zero**
  mismatches against `oracle.quote()`.

## Files

- `investigate.py`, `grid_probe.py`, `grid_probe2.py`, `threshold_probe.py`,
  `category_probe.py`, `analyze.py`, `rounding_probe.py`,
  `rounding_probe2.py`, `rounding_probe3.py` -- investigation scripts (in
  the order they were used), all calling only `oracle.quote()`.
- `investigation_log.json`, `grid_log.json`, `grid2_log.json` -- raw
  logged `(inputs, output)` pairs from the sweeps.
- `my_quote.py` -- the independent reimplementation (does not import
  `oracle`).
- `verify.py` -- randomized + boundary-case cross-check of `my_quote.py`
  against `oracle.quote()`.


