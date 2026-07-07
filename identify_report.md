# Adaptive Structure Identification: report

This documents the alternative reverse-engineering approach implemented in
[identify.py](identify.py), why it is better than both the original sweep
approach and classical Design of Experiments (DOE) for *this* problem, and
the measured results.

## TL;DR

- Recovers the oracle's **exact** formula in **106 oracle queries**.
- Validates the recovered model against a **5,926-case principled coverage
  set** ([verify.py](verify.py)) with **0 mismatches**.
- Query cost scales as **O(#factors x #breakpoints)** -- additive in the
  number of parameters and independent of sampling resolution -- so it does
  not suffer the `m^n` parameter explosion of grid search.

## The core idea

Two properties of the oracle make brute force unnecessary:

1. **Deterministic and noise-free.** Every query is an *exact* equation, so
   we can *solve* for constants instead of statistically *fitting* them. No
   replication is ever needed.
2. **Compositional from a tiny operator set:** a linear distance term, a
   `ceil` weight-tier step, a per-category multiplier-or-fee, one
   conditional discount, and one coupon offset.

So instead of sampling densely and pattern-matching afterwards, we probe
*structure directly*: finite differences reveal the shape of each factor,
change-point bisection locates breakpoints to the cent, and a handful of
solved equations recover the constants exactly.

```mermaid
flowchart TD
    A["Stage 1: separability (mixed 2nd differences)"] --> B["Stage 2: 1-D structure via finite differences"]
    B --> C["Stage 2/4: change-point bisection for exact breakpoints"]
    C --> D["Stage 3/5: exact algebraic recovery of constants"]
    D --> E["Stage 6: regime / operation-order contrasts"]
    E --> F["Coverage-based validation (not 100k random)"]
```

## Recovered model (identical to my_quote.py)

```
tier      = ceil(weight_kg / 0.5)
subtotal  = 20 * tier + 2.5 * distance_km
electronics: subtotal *= 1.3      (multiplier)
fragile    : subtotal += 150      (flat fee)
if subtotal > 800: subtotal *= 0.9   (strict '>', applied AFTER category)
if coupon == "WELCOME10": subtotal -= 100   (flat, applied LAST)
express: no effect
price = round(subtotal, 2)
```

Structural facts each stage establishes (the "why", not just the "what"):

- **Stage 1 (separability):** mixed second differences are exactly 0 in the
  low-subtotal regime -> the base price is additively separable in
  (weight, distance); a non-zero mixed difference appears only once a corner
  crosses into the high-subtotal region -> the single interaction in the
  system is a *conditional* one (the discount), localized rather than a
  smooth weight x distance coupling. Coupon marginal is a constant -$100 at
  two different cells; express marginal is 0.
- **Stage 2a (weight):** first differences form a staircase (runs of 0 then
  a uniform +$20) -> `ceil` tiering; bisecting two adjacent edges gives the
  0.5 kg tier width exactly.
- **Stage 2b (distance):** first differences are constant -> linear at
  $2.5/km.
- **Stage 3 (category):** solved in a sub-$800 regime so the discount cannot
  confound it; `price/base` constant -> electronics is a x1.3 multiplier;
  `price-base` constant -> fragile is a +$150 fee; the other four equal
  standard.
- **Stage 4 (threshold):** bisection on a *large* price drop (robust to
  cent rounding) locates the cutoff at subtotal = 800; evaluating exactly at
  800 shows no discount -> strict `>`; the discounted/undiscounted ratio is
  0.9.
- **Stage 5 (coupon):** flat -$100 (not a percentage), case-sensitive,
  unknown codes ignored.
- **Stage 6 (operation order):** designed contrast cells prove the category
  surcharge is applied **before** the threshold test (an item under $800
  base but over $800 after the electronics surcharge *does* get discounted),
  the coupon is applied **after** the discount, and express stays inert even
  in a discounted + couponed + surcharged cell.

## Measured query budget

| Stage | Purpose | Queries |
|-------|---------|--------:|
| 1 | Separability / interaction map | 20 |
| 2a | Weight staircase (diffs + 2 bisections) | 33 |
| 2b | Distance slope | 5 |
| 3 | Category (multiplier vs fee) | 14 |
| 4 | Discount threshold + multiplier | 24 |
| 5 | Coupon | 6 |
| 6 | Operation-order contrasts | 4 |
| **Total** | | **106** |

## Comparison with the original sweep approach

Oracle queries consumed during investigation (from each script's own
counter):

| Script | Queries |
|--------|--------:|
| investigate.py | 176 |
| grid_probe.py | 369 |
| grid_probe2.py | 84 |
| threshold_probe.py | 210 |
| category_probe.py | 69 |
| rounding_probe.py | 5,000 |
| rounding_probe2.py | 8,000 |
| rounding_probe3.py | 8,000 |
| **Sweep total** | **21,908** |

Plus a historical validation step of **100,000** random calls.

- Structural sweeps alone: **908** queries; the remaining ~21,000 were spent
  in the `rounding_probe*` dead-end chasing "off-by-a-cent" mismatches that
  were actually a symptom of a *wrong hypothesis* (a spurious second
  weight-rate tier), not a rounding bug. The adaptive method never enters
  that dead-end because Stage 6's operation-order contrast and Stage 4's
  regime-aware threshold search test the conditional discount directly.
- Adaptive identification: **106** queries, then a **5,926-case** principled
  coverage validation (systematic factorial over representative levels + all
  structural boundaries at +/-1 cent + coupon edge cases + a 5,000 random
  tail) instead of 100,000 blind random samples.

## Why this beats DOE here

Classical DOE (2^k / fractional factorial / RSM / Taguchi) is built to
estimate **smooth** main effects and interactions amid **random noise**,
using replication and regression. This oracle has neither noise nor
smoothness:

- A 2-level factorial samples only corner points, so it cannot see the
  `ceil` staircase or locate the $800 threshold; RSM polynomial surfaces
  cannot represent a discontinuity at all.
- Corner-only data is vulnerable to the exact confound this problem
  contains: `20 * 0.9 == 18` and `2.5 * 0.9 == 2.25`, so multiple models fit
  the endpoints. DOE would not reliably disambiguate; the structure-aware
  bisection in Stage 4 and the contrasts in Stage 6 do.

DOE fractional-factorial **screening** is still useful as an optional cheap
first pass to confirm which factors are active (it would correctly flag
express as inert), and **symbolic regression** (e.g. PySR / gplearn) is a
reasonable *automated* cross-check. Both are secondary here: screening
doesn't recover the functional form, and symbolic regression is stochastic,
can overfit, and needs the conditional/step primitives supplied to have any
chance on the threshold and tier structure.

## Scalability

The reason this does not explode: query cost is **O(#factors x
#breakpoints)**, not `m^n`. Each factor is characterized locally
(diffs + bisection) rather than by crossing it with every other factor at
every resolution level. Adding a 6th parameter costs a *constant* handful of
additional probes (one separability check + one 1-D identification), not a
multiplicative `x m` blow-up. Higher-order interactions are found only where
the separability test flags them, so effort is spent exactly where the
structure is, not uniformly across an exponential grid.

## How to run

```bash
python identify.py   # adaptive identification + coverage validation
python verify.py     # validate my_quote.py against the same coverage set
```

Outputs: `identify_model.json` (recovered constants + query count +
validation result) and `identify_query_log.json` (every query made).
`oracle.py` is never modified, and `my_quote.py` never imports it.
