"""
verify.py -- cross-check a candidate quote() against oracle.quote().

This module is allowed to import oracle (the "no import of oracle"
restriction applies only to my_quote.py). It exposes two reusable helpers:

  build_coverage_cases()      -> a PRINCIPLED validation set
  compare_against_oracle(fn)  -> list of mismatches for a quote() function

The coverage set deliberately replaces the old "100,000 random samples"
sledgehammer with a structured set that is both smaller and more targeted:

  1. A systematic factorial over representative levels of every parameter
     (so all category x coupon x express x weight-regime x distance-regime
     interactions are hit at least once).
  2. Every structural BOUNDARY we identified, probed at +/- 1 cent:
     the half-kg weight tier edges and the $800 discount threshold
     (evaluated per-category, since the surcharge shifts the crossing).
  3. Coupon edge cases (wrong case, unknown code, stray whitespace).
  4. A modest random tail for anything the structure missed.

Both my_quote.py (run this file directly) and identify.py (the adaptive
identification pipeline) validate against this same set.

Run:  python verify.py
"""
import math
import random

from oracle import quote as oracle_quote

CATEGORIES = ["standard", "electronics", "fragile", "books", "clothing", "food"]


def _tier(weight_kg):
    return math.ceil(weight_kg * 2 - 1e-9)


def build_coverage_cases(seed=42, n_random=5000):
    """Return a list of (weight, distance, category, express, coupon) cases."""
    cases = []

    # 1. Systematic factorial over representative levels. The weight levels
    #    straddle several tier edges and both sides of the discount regime;
    #    the distance levels include the standard threshold crossing (288 km
    #    at ~2 kg) and both extremes.
    weights = [0.1, 2.0, 10.0, 13.5, 20.0, 100.0]
    distances = [1.0, 100.0, 288.0, 500.0, 2000.0, 5000.0]
    coupons = ["", "WELCOME10"]
    for w in weights:
        for d in distances:
            for c in CATEGORIES:
                for cp in coupons:
                    for ex in (False, True):
                        cases.append((w, d, c, ex, cp))

    # 2a. Weight tier boundaries +/- 1 cent (staircase edges).
    for k in range(1, 8):
        edge = k * 0.5
        for w in (round(edge - 0.01, 3), edge, round(edge + 0.01, 3)):
            if w > 0:
                cases.append((w, 100.0, "standard", False, ""))

    # 2b. Discount threshold crossing per category. For a given weight the
    #     base subtotal is 20*tier + 2.5*d; the standard crossing is at
    #     subtotal == 800. Electronics crosses earlier (surcharge), fragile
    #     later shape -- we probe the standard crossing for all three and let
    #     the +/- epsilon expose any off-by-one in the strict comparison.
    for w in [2.0, 5.0, 10.0, 13.5, 20.0]:
        wt = 20 * _tier(w)
        d = (800 - wt) / 2.5
        if d > 0:
            for dd in (round(d - 0.01, 4), d, round(d + 0.01, 4)):
                for c in ("standard", "electronics", "fragile"):
                    cases.append((w, dd, c, False, ""))

    # 3. Coupon edge cases -- must all be treated as "no coupon".
    for cp in ("welcome10", "NOPE", "WELCOME10 ", " WELCOME10", "WELCOME"):
        cases.append((2.0, 100.0, "standard", False, cp))

    # 4. Random tail.
    rnd = random.Random(seed)
    for _ in range(n_random):
        w = round(rnd.uniform(0.1, 100), rnd.choice([1, 2, 3]))
        d = round(rnd.uniform(1, 5000), rnd.choice([0, 1, 2]))
        c = rnd.choice(CATEGORIES)
        ex = rnd.choice([True, False])
        cp = rnd.choice(["", "WELCOME10", "welcome10", "NOPE"])
        cases.append((w, d, c, ex, cp))

    return cases


def compare_against_oracle(quote_fn, cases, tol=1e-9):
    """Return a list of mismatch tuples (w, d, cat, express, coupon, expected, got)."""
    mismatches = []
    for (w, d, c, ex, cp) in cases:
        expected = oracle_quote(w, d, c, express=ex, coupon=cp)
        got = quote_fn(w, d, c, express=ex, coupon=cp)
        if abs(expected - got) > tol:
            mismatches.append((w, d, c, ex, cp, expected, got))
    return mismatches


def report(name, quote_fn, cases=None):
    if cases is None:
        cases = build_coverage_cases()
    mismatches = compare_against_oracle(quote_fn, cases)
    print(f"{name}: {len(cases) - len(mismatches)} / {len(cases)} exact matches "
          f"({len(mismatches)} mismatches)")
    for m in mismatches[:20]:
        print("   ", m)
    return mismatches


def main():
    from my_quote import quote as my_quote
    cases = build_coverage_cases()
    print(f"Coverage set: {len(cases)} principled cases "
          f"(systematic factorial + boundaries + coupon edges + random tail).\n")
    mismatches = report("my_quote.py", my_quote, cases)
    if not mismatches:
        print("\nmy_quote.py matches oracle.quote() exactly across the coverage set.")


if __name__ == "__main__":
    main()
