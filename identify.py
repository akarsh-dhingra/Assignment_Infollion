"""
identify.py -- Adaptive Structure Identification of the oracle pricing engine.

This is an alternative to the brute-force sweep approach (investigate.py,
grid_probe*.py, ...). Instead of pattern-matching after tens of thousands
of samples, it exploits two facts about the oracle:

  1. It is DETERMINISTIC and noise-free -> every query yields an *exact*
     equation, so we can SOLVE for constants rather than statistically fit
     them. No replication is ever needed.
  2. It is COMPOSITIONAL from a tiny operator set (linear terms, a tier /
     step function, a categorical multiplier-or-fee, one conditional
     threshold, one coupon offset). So its structure can be identified
     directly with finite differences + change-point bisection.

The result: the full formula is recovered EXACTLY in ~100 queries, with
query cost scaling as O(#factors x #breakpoints) -- additive in the number
of parameters and independent of the sampling resolution m. Compare to the
m^n "parameter explosion" of grid search.

Every routine below calls oracle.quote() ONLY. oracle.py is never read or
imported by my_quote.py; this file is investigation tooling and is allowed
to import the oracle, exactly like verify.py.

Run:  python identify.py
"""
import json
import math

from oracle import quote as _oracle_quote

# ---------------------------------------------------------------------------
# Instrumented oracle wrapper: counts every query so we can report the exact
# query budget the identification consumed.
# ---------------------------------------------------------------------------
_QUERY_COUNT = 0
_QUERY_LOG = []


def probe(weight_kg, distance_km, category="standard", express=False, coupon=""):
    global _QUERY_COUNT
    _QUERY_COUNT += 1
    price = _oracle_quote(weight_kg, distance_km, category, express=express, coupon=coupon)
    _QUERY_LOG.append({
        "n": _QUERY_COUNT,
        "weight_kg": weight_kg, "distance_km": distance_km, "category": category,
        "express": express, "coupon": coupon, "price": price,
    })
    return price


def queries_used():
    return _QUERY_COUNT


# Two tolerances:
#  _EPS       -- "exactly equal price" (sub-cent): used for effects that are
#                supposed to be zero / perfectly constant.
#  _BIG_DROP  -- a change large enough to be a real structural effect (a
#                regime switch), not cent-level rounding. The discount is
#                ~10% of a >$500 bill, i.e. tens of dollars, so $0.50 cleanly
#                separates "discount fired" from "rounding noise".
_EPS = 1e-6
_BIG_DROP = 0.5


# ---------------------------------------------------------------------------
# Stage 1: Separability / interaction map via mixed second differences.
#
# For a two-input response f(w, d), the "mixed second difference"
#     M = f(w+hw, d+hd) - f(w+hw, d) - f(w, d+hd) + f(w, d)
# is exactly zero iff f is additively separable in that neighbourhood, i.e.
# f(w,d) = g(w) + h(d) with no w*d coupling. A NON-zero M that appears only
# in some region is precisely the signature of a conditional interaction
# ("weight matters differently once the bill crosses a threshold").
# ---------------------------------------------------------------------------
def stage_separability():
    print("=" * 70)
    print("STAGE 1: Separability / interaction map (mixed 2nd differences)")
    print("=" * 70)

    def mixed_diff(w, d, hw, hd):
        f00 = probe(w, d)
        f10 = probe(w + hw, d)
        f01 = probe(w, d + hd)
        f11 = probe(w + hw, d + hd)
        return f11 - f10 - f01 + f00

    # Cells entirely inside the low-subtotal regime: expect M == 0.
    low_cells = [(1.0, 10.0), (3.0, 50.0)]
    # A cell whose far corner crosses into the discounted regime: expect the
    # discount to break additivity in that region (M != 0).
    straddle_cells = [(2.0, 280.0)]
    h = (1.0, 40.0)

    low = [mixed_diff(w, d, *h) for (w, d) in low_cells]
    straddle = [mixed_diff(w, d, *h) for (w, d) in straddle_cells]
    print(f"  low-regime mixed diffs : {[round(x, 4) for x in low]}  (0 => separable)")
    print(f"  straddling mixed diffs : {[round(x, 4) for x in straddle]}  (!=0 => interaction)")

    additively_separable = all(abs(x) < _EPS for x in low)
    interaction_present = any(abs(x) > _BIG_DROP for x in straddle)
    print(f"  => base price additively separable in (weight, distance)? {additively_separable}")
    print(f"  => localized interaction in the high-subtotal region?      {interaction_present}")
    print("     (that interaction is the conditional discount, pinned down in Stage 4)")

    # Confirm coupon/express act independently of the operating point by
    # checking their marginal effect is identical at two different cells.
    def effect_delta(mut):
        return (probe(2.0, 50.0, **mut) - probe(2.0, 50.0),
                probe(4.0, 120.0, **mut) - probe(4.0, 120.0))

    coupon_eff = effect_delta({"coupon": "WELCOME10"})
    express_eff = effect_delta({"express": True})
    print(f"  coupon marginal @2 cells : {tuple(round(x, 4) for x in coupon_eff)} (constant => flat/additive)")
    print(f"  express marginal @2 cells: {tuple(round(x, 4) for x in express_eff)} (zero => inert)")

    return {
        "additively_separable": additively_separable,
        "interaction_present": interaction_present,
        "coupon_constant_flat": abs(coupon_eff[0] - coupon_eff[1]) < _EPS,
        "express_inert": all(abs(x) < _EPS for x in express_eff),
    }


# ---------------------------------------------------------------------------
# Stage 2a: Weight structure via finite differences + bisection.
#
# At a fixed low distance (discount never fires), a fine weight sweep's first
# differences reveal a STAIRCASE: runs of zero punctuated by uniform jumps
# => ceil tiering. Jump height = per-tier price. Bisecting two adjacent jump
# locations recovers the tier width exactly.
# ---------------------------------------------------------------------------
def stage_weight(base_distance):
    print("=" * 70)
    print("STAGE 2a: Weight structure (finite differences + bisection)")
    print("=" * 70)

    xs = [round(0.1 * i, 4) for i in range(1, 14)]  # 0.1 .. 1.3 kg
    prices = [probe(x, base_distance) for x in xs]
    first_diff = [round(prices[i + 1] - prices[i], 4) for i in range(len(prices) - 1)]
    jump_idx = [i for i, dd in enumerate(first_diff) if dd > _EPS]
    per_tier_price = min(first_diff[i] for i in jump_idx)
    print(f"  weights {xs}")
    print(f"  first differences: {first_diff}")
    print(f"  => staircase; per-tier jump = {per_tier_price}; jumps between "
          f"indices {jump_idx}")

    def price_w(x):
        return probe(x, base_distance)

    def bisect_edge(lo, hi):
        # Precondition: price_w(lo) < price_w(hi). Returns the boundary where
        # price first increases, within (hi - lo) / 2**iters.
        p_lo = price_w(lo)
        for _ in range(9):  # 0.1-wide bracket -> ~0.0002 kg precision, ample
            mid = (lo + hi) / 2
            if price_w(mid) > p_lo + _EPS:
                hi = mid
            else:
                lo = mid
        return (lo + hi) / 2

    # Tight brackets straight from the coarse-scan jump indices.
    b1 = bisect_edge(xs[jump_idx[0]], xs[jump_idx[0] + 1])
    b2 = bisect_edge(xs[jump_idx[1]], xs[jump_idx[1] + 1])
    tier_width = round(b2 - b1, 2)
    print(f"  tier boundaries ~ {round(b1, 4)}, {round(b2, 4)} => tier width = {tier_width} kg")
    return {"per_tier_price": per_tier_price, "tier_width": tier_width, "first_boundary": b1}


# ---------------------------------------------------------------------------
# Stage 2b: Distance structure via finite differences (expect linear).
# ---------------------------------------------------------------------------
def stage_distance(base_weight):
    print("=" * 70)
    print("STAGE 2b: Distance structure (finite differences)")
    print("=" * 70)
    ds = [10.0, 11.0, 20.0, 50.0, 100.0]
    prices = [probe(base_weight, d) for d in ds]
    slopes = [round((prices[i + 1] - prices[i]) / (ds[i + 1] - ds[i]), 6)
              for i in range(len(ds) - 1)]
    linear = max(slopes) - min(slopes) < _EPS
    print(f"  distances {ds}")
    print(f"  segment slopes ($/km): {slopes}")
    print(f"  => linear? {linear}; distance rate = {slopes[0]} $/km")
    return {"per_km": slopes[0], "linear": linear}


# ---------------------------------------------------------------------------
# Stage 3: Category effect -- multiplier vs. flat fee, solved in a
# confound-free (sub-threshold) regime.
#   multiplier k: price/base constant across two bases
#   flat fee c  : price-base constant across two bases
# ---------------------------------------------------------------------------
def stage_categories():
    print("=" * 70)
    print("STAGE 3: Category effects (multiplier vs. flat fee, confound-free)")
    print("=" * 70)
    p1, p2 = (1.0, 20.0), (3.0, 60.0)
    base1, base2 = probe(*p1), probe(*p2)
    results = {}
    for cat in ["standard", "electronics", "fragile", "books", "clothing", "food"]:
        c1, c2 = probe(p1[0], p1[1], cat), probe(p2[0], p2[1], cat)
        ratio1, ratio2 = c1 / base1, c2 / base2
        add1, add2 = c1 - base1, c2 - base2
        if abs(ratio1 - ratio2) < _EPS and abs(ratio1 - 1.0) > _EPS:
            results[cat] = ("multiplier", round(ratio1, 6))
            desc = f"multiplier x{round(ratio1, 6)}"
        elif abs(add1 - add2) < _EPS and abs(add1) > _EPS:
            results[cat] = ("fee", round(add1, 6))
            desc = f"flat fee +{round(add1, 6)}"
        else:
            results[cat] = ("none", 0.0)
            desc = "no effect (== standard)"
        print(f"  {cat:12s}: {desc}")
    return results


# ---------------------------------------------------------------------------
# Stage 4: Discount threshold + multiplier via bisection.
#
# Hold weight fixed; raise distance until the price drops by a LARGE amount
# (the discount switching on -- detected with _BIG_DROP so cent-level
# rounding never triggers a false positive). Bisect the switch, then combine
# with the known base formula to read off the exact subtotal cutoff and the
# multiplier, and test strict (>) vs non-strict (>=) at the boundary.
# ---------------------------------------------------------------------------
def stage_threshold(weight_rate, tier_width, per_km):
    print("=" * 70)
    print("STAGE 4: Discount threshold (bisection) + multiplier")
    print("=" * 70)
    w = 2.0
    tier = math.ceil(w / tier_width - 1e-9)
    weight_term = weight_rate * tier

    def undiscounted(d):
        return weight_term + per_km * d

    def is_discounted(d):
        # A real discount removes ~10% (tens of dollars); rounding is < 1c.
        return probe(w, d) < undiscounted(d) - _BIG_DROP

    lo, hi = 1.0, 5000.0
    assert not is_discounted(lo) and is_discounted(hi)
    for _ in range(20):  # 5000-wide bracket -> ~0.005 km precision, ample
        mid = (lo + hi) / 2
        if is_discounted(mid):
            hi = mid
        else:
            lo = mid
    threshold = round((undiscounted(lo) + undiscounted(hi)) / 2)
    print(f"  bracket subtotals: last-undiscounted={round(undiscounted(lo),4)}, "
          f"first-discounted={round(undiscounted(hi),4)}")
    print(f"  => threshold subtotal = {threshold}")

    # Strictness: evaluate exactly AT the threshold subtotal.
    d_at = (threshold - weight_term) / per_km
    price_at = probe(w, d_at)
    strict = abs(price_at - threshold) < _EPS  # equal => no discount at ==, so '>'
    print(f"  price at subtotal=={threshold}: {price_at} "
          f"=> {'strict >' if strict else 'non-strict >='}")

    # Multiplier from a point safely above threshold.
    d_hi = d_at + 200
    multiplier = round(probe(w, d_hi) / undiscounted(d_hi), 6)
    print(f"  => discount multiplier = {multiplier}")
    return {"threshold": threshold, "multiplier": multiplier, "strict": strict}


# ---------------------------------------------------------------------------
# Stage 5: Coupon -- flat vs percentage, case sensitivity, unknown codes.
# ---------------------------------------------------------------------------
def stage_coupon():
    print("=" * 70)
    print("STAGE 5: Coupon effect")
    print("=" * 70)
    b1, c1 = probe(1.0, 20.0), probe(1.0, 20.0, coupon="WELCOME10")
    b2, c2 = probe(3.0, 60.0), probe(3.0, 60.0, coupon="WELCOME10")
    flat1, flat2 = b1 - c1, b2 - c2
    is_flat = abs(flat1 - flat2) < _EPS
    print(f"  flat deltas: {round(flat1, 4)}, {round(flat2, 4)} (equal => flat ${round(flat1,2)} off)")
    print(f"  ratio deltas: {round(c1/b1, 4)}, {round(c2/b2, 4)} (unequal => not a percentage)")

    case_sensitive = abs(probe(1.0, 20.0, coupon="welcome10") - b1) < _EPS
    unknown_ignored = abs(probe(1.0, 20.0, coupon="NOPE") - b1) < _EPS
    print(f"  lowercase 'welcome10' ignored? {case_sensitive}")
    print(f"  unknown code ignored?          {unknown_ignored}")
    return {"amount": round(flat1, 6), "flat": is_flat,
            "case_sensitive": case_sensitive, "unknown_ignored": unknown_ignored}


# ---------------------------------------------------------------------------
# Stage 6: Operation-order contrasts (the "why", not just the "which").
# ---------------------------------------------------------------------------
def stage_operation_order(model):
    print("=" * 70)
    print("STAGE 6: Operation-order contrasts")
    print("=" * 70)
    wr, tw, pk = model["weight_rate"], model["tier_width"], model["per_km"]
    thr, mult = model["threshold"], model["multiplier"]
    elec = model["categories"]["electronics"][1]
    coupon_amt = model["coupon_amount"]

    def base_subtotal(w, d):
        return wr * math.ceil(w / tw - 1e-9) + pk * d

    # (a) Is the category surcharge applied BEFORE the discount check?
    #     Choose a cell where base < threshold but base*elec > threshold.
    #     - if category applied first: threshold sees base*elec (>thr) => discount
    #       => price = base*elec*mult
    #     - if applied after: threshold sees base (<thr) => no discount
    #       => price = base*elec
    w = 2.0
    wt = wr * math.ceil(w / tw - 1e-9)
    target_base = (thr / elec + thr) / 2      # in (thr/elec, thr)
    d = (target_base - wt) / pk
    base = base_subtotal(w, d)
    obs = probe(w, d, "electronics")
    pred_cat_first = round(base * elec * mult, 2)
    pred_cat_after = round(base * elec, 2)
    cat_first = abs(obs - pred_cat_first) < 1e-2
    print(f"  cell: base={round(base,2)} (<{thr}), base*elec={round(base*elec,2)} (>{thr})")
    print(f"  observed electronics price = {obs}")
    print(f"  pred if category-then-discount = {pred_cat_first}; "
          f"pred if discount-ignores-category = {pred_cat_after}")
    print(f"  => category applied BEFORE threshold check? {cat_first}")

    # (b) Is the coupon applied AFTER the discount (in a discounted cell)?
    w2, d2 = 2.0, 1000.0
    b2 = base_subtotal(w2, d2)
    obs2 = probe(w2, d2, "standard", coupon="WELCOME10")
    pred_after = round(b2 * mult - coupon_amt, 2)
    pred_before = round((b2 - coupon_amt) * mult, 2)
    coupon_after = abs(obs2 - pred_after) < 1e-2
    print(f"  discounted cell w/coupon observed = {obs2}")
    print(f"  pred coupon-after-discount = {pred_after}; pred coupon-before = {pred_before}")
    print(f"  => coupon applied AFTER discount? {coupon_after}")

    # (c) express inert even in a discounted + couponed + surcharged cell.
    express_inert = abs(
        probe(w2, d2, "electronics", express=True, coupon="WELCOME10")
        - probe(w2, d2, "electronics", express=False, coupon="WELCOME10")
    ) < _EPS
    print(f"  express inert (discounted+coupon+surcharge cell)? {express_inert}")

    return {"category_before_threshold": cat_first,
            "coupon_after_discount": coupon_after,
            "express_inert": express_inert}


# ---------------------------------------------------------------------------
# Assemble recovered constants into a synthesized quote().
# ---------------------------------------------------------------------------
def synthesize(model):
    wr, tw, pk = model["weight_rate"], model["tier_width"], model["per_km"]
    thr, mult = model["threshold"], model["multiplier"]
    cats, coupon_amt = model["categories"], model["coupon_amount"]

    def quote(weight_kg, distance_km, category, express=False, coupon=""):
        subtotal = wr * math.ceil(weight_kg / tw - 1e-9) + pk * distance_km
        kind, val = cats.get(category, ("none", 0.0))
        if kind == "multiplier":
            subtotal *= val
        elif kind == "fee":
            subtotal += val
        if subtotal > thr:
            subtotal *= mult
        if coupon == "WELCOME10":
            subtotal -= coupon_amt
        return round(subtotal, 2)

    return quote


def main():
    print("\nADAPTIVE STRUCTURE IDENTIFICATION OF oracle.quote()\n")

    sep = stage_separability()
    weight = stage_weight(base_distance=10.0)      # low distance => discount off
    distance = stage_distance(base_weight=2.0)
    categories = stage_categories()
    threshold = stage_threshold(weight["per_tier_price"], weight["tier_width"],
                                distance["per_km"])
    coupon = stage_coupon()

    model = {
        "weight_rate": weight["per_tier_price"],
        "tier_width": weight["tier_width"],
        "per_km": distance["per_km"],
        "threshold": threshold["threshold"],
        "multiplier": threshold["multiplier"],
        "strict_threshold": threshold["strict"],
        "categories": categories,
        "coupon_amount": coupon["amount"],
    }
    model["operation_order"] = stage_operation_order(model)

    quote = synthesize(model)

    print("=" * 70)
    print("RECOVERED MODEL")
    print("=" * 70)
    print(json.dumps(model, indent=2))
    print(f"\nTOTAL ORACLE QUERIES USED: {queries_used()}")

    checks = [
        (2.0, 100, "standard", {}, 330.0),
        (2.0, 100, "electronics", {}, 429.0),
        (2.0, 100, "fragile", {}, 480.0),
        (10.0, 100, "electronics", {}, 760.5),   # surcharge pushes over threshold
        (20.0, 100, "standard", {}, 945.0),
        (2.0, 100, "standard", {"coupon": "WELCOME10"}, 230.0),
    ]
    print("\nself-check on canonical examples:")
    all_ok = True
    for w, d, c, kw, expected in checks:
        got = quote(w, d, c, **kw)
        ok = abs(got - expected) < 1e-6
        all_ok = all_ok and ok
        print(f"  quote({w}, {d}, {c!r}, {kw}) = {got}  expected {expected}  "
              f"{'OK' if ok else 'MISMATCH'}")
    print(f"\nall canonical checks passed: {all_ok}")

    # Coverage-based validation of the SYNTHESIZED model, reusing the same
    # principled set my_quote.py is validated against (see verify.py).
    print("=" * 70)
    print("COVERAGE-BASED VALIDATION OF THE IDENTIFIED MODEL")
    print("=" * 70)
    from verify import build_coverage_cases, compare_against_oracle
    cases = build_coverage_cases()
    mismatches = compare_against_oracle(quote, cases)
    print(f"  identification queries used : {queries_used()}")
    print(f"  validation cases            : {len(cases)} (principled coverage set)")
    print(f"  exact matches               : {len(cases) - len(mismatches)} / {len(cases)}")
    print(f"  mismatches                  : {len(mismatches)}")
    for m in mismatches[:10]:
        print("     ", m)
    validated = not mismatches
    print(f"  => identified model reproduces oracle.quote() exactly: {validated}")

    with open("identify_model.json", "w") as f:
        json.dump({"model": model, "separability": sep,
                   "queries_used": queries_used(),
                   "validation_cases": len(cases),
                   "validation_mismatches": len(mismatches),
                   "validated": validated}, f, indent=2)
    with open("identify_query_log.json", "w") as f:
        json.dump(_QUERY_LOG, f, indent=2)
    print("\nwrote identify_model.json and identify_query_log.json")


if __name__ == "__main__":
    main()
