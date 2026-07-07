# Investigation summary

A concise account of how the oracle's pricing rules were reverse-engineered,
including the wrong turns along the way.

- **Setup first.** `oracle.py` ships its logic as a `marshal`-serialized
  bytecode blob, so it only imports under the exact Python minor version it
  was compiled for. Resolved by building Python 3.12 (`pyenv`) and rebuilding
  the venv; `oracle.py` was never read or modified.

- **Phase 1 - sweep approach.** Started with controlled one-variable-at-a-time
  sweeps (`investigate.py`, `grid_probe*.py`), holding all but one parameter
  fixed and using simple differencing to isolate each effect. This quickly
  revealed the clean pieces: weight is billed in **$20 per 0.5 kg block
  (rounded up)**, distance is **linear at $2.5/km**, `electronics` is a
  **x1.3** multiplier, `fragile` is a **flat +$150**, `WELCOME10` is a **flat
  -$100** (case-sensitive), and `express` has **no effect**.

- **Incorrect hypothesis #1 (a phantom second rate plan).** Because early
  heavy-weight tests were only ever paired with long distances, the data
  fit a theory that packages over ~13.5 kg used a *different* rate plan
  ($18 per block, $2.25/km). It matched dozens of points and looked solid.

- **Why it was wrong.** It was a confound: `20 x 0.9 = 18` and
  `2.5 x 0.9 = 2.25`, so a flat "10% off when subtotal > $800" rule is
  algebraically identical to that fake rate plan in any test that happens to
  already be over $800 - which every early heavy-weight case was. Testing
  **heavy weight + short distance** (`category_probe.py`) broke the pattern
  and exposed the real rule: a single rate plus a **subtotal > $800 -> x0.9**
  discount.

- **Incorrect hypothesis #2 (a phantom rounding bug).** While the two-rate
  theory was still assumed, ~6% of random cases were off by exactly $0.01,
  which looked like a floating-point rounding-tie issue. `rounding_probe*.py`
  tried `Decimal`, half-up, half-even, and different operation orders - none
  helped, because the mismatches were a *symptom of the wrong formula*, not
  rounding. They vanished entirely once the correct single-rate + threshold
  model replaced it.

- **Result of Phase 1.** The correct formula was implemented in
  `my_quote.py` and confirmed against 100,000+ random oracle calls with zero
  mismatches - but the investigation itself had cost ~22,000 queries and two
  dead ends of blind pattern-matching.

- **Phase 2 - adaptive structure identification.** Rebuilt the approach to
  exploit that the oracle is *deterministic* (every call is an exact
  equation - solve, don't fit) and *compositional*. `identify.py` probes
  structure directly: mixed second differences prove weight/distance are
  additively separable and localize the discount as the single conditional
  interaction; finite differences reveal the weight staircase and linear
  distance; **bisection** pins the tier width and the $800 threshold to the
  cent; and designed **operation-order contrasts** prove the order of
  operations (category applied *before* the discount check, coupon applied
  *last*, express inert).

- **Outcome.** Adaptive identification recovered the identical, exact formula
  in **106 queries** (vs. ~22,000) with no dead ends, and it explains *why*
  the price changes rather than just pattern-matching. It validates against a
  5,926-case principled coverage set (`verify.py`) with **0 mismatches**.

- **Takeaway.** For a noise-free, compositional black box, structure-first
  identification (differencing + change-point search + exact algebraic
  recovery) is dramatically more efficient and more insightful than dense
  sweeps or brute-force sampling - and it avoids the confounds that only
  become visible when you probe regime boundaries deliberately.
