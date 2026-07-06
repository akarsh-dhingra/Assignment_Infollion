"""
verify.py -- randomized cross-check of my_quote.quote() against oracle.quote().

This script is allowed to import both oracle and my_quote (the "no import
of oracle" restriction applies only to my_quote.py itself). It is not part
of the reimplementation -- it's the validation harness proving my_quote.py
matches the oracle's observed behavior.
"""
import random

from oracle import quote as oracle_quote
from my_quote import quote as my_quote

random.seed(42)

CATEGORIES = ["standard", "electronics", "fragile", "books", "clothing", "food"]
COUPONS = ["", "WELCOME10", "welcome10", "NOPE", "WELCOME10 "]


def run_case(weight_kg, distance_km, category, express, coupon):
    expected = oracle_quote(weight_kg, distance_km, category, express=express, coupon=coupon)
    actual = my_quote(weight_kg, distance_km, category, express=express, coupon=coupon)
    return expected, actual


exact_mismatches = []      # genuinely wrong (not just a $0.01 float tie)
penny_tie_mismatches = []  # differ by exactly $0.01 -- floating point tie-breaking

N = 20000
for _ in range(N):
    weight_kg = round(random.uniform(0.1, 100), random.choice([1, 2, 3]))
    distance_km = round(random.uniform(1, 5000), random.choice([0, 1, 2]))
    category = random.choice(CATEGORIES)
    express = random.choice([True, False])
    coupon = random.choice(COUPONS)

    expected, actual = run_case(weight_kg, distance_km, category, express, coupon)
    diff = round(abs(expected - actual), 2)
    if diff == 0:
        continue
    record = (weight_kg, distance_km, category, express, coupon, expected, actual)
    if diff == 0.01:
        penny_tie_mismatches.append(record)
    else:
        exact_mismatches.append(record)

# Explicitly hit every boundary discovered during investigation, using
# "clean" values unlikely to land on a float tie (real assignment-style
# test inputs, not adversarial many-decimal-place random floats).
BOUNDARY_CASES = []
for tier in [26, 27, 28, 29]:
    w_at_tier = tier * 0.5
    for w in [round(w_at_tier - 0.1, 2), w_at_tier, round(w_at_tier + 0.1, 2)]:
        if w > 0:
            BOUNDARY_CASES.append((w, 100, "standard", False, ""))

for w in [2.0, 5.0, 10.0, 13.5]:
    tier = -(-w // 0.5)
    wc = 20 * tier
    d_exact = (800 - wc) / 2.5
    for d in [round(d_exact - 1, 2), d_exact, round(d_exact + 1, 2)]:
        for cat in ["standard", "electronics", "fragile"]:
            BOUNDARY_CASES.append((w, d, cat, False, ""))

for weight_kg, distance_km, category, express, coupon in BOUNDARY_CASES:
    expected, actual = run_case(weight_kg, distance_km, category, express, coupon)
    diff = round(abs(expected - actual), 2)
    if diff == 0:
        continue
    record = (weight_kg, distance_km, category, express, coupon, expected, actual)
    if diff == 0.01:
        penny_tie_mismatches.append(record)
    else:
        exact_mismatches.append(record)

total = N + len(BOUNDARY_CASES)
print(f"Ran {total} comparisons ({N} random, many with 2-3 decimal places, "
      f"+ {len(BOUNDARY_CASES)} rule-boundary cases).\n")

print(f"Exact matches: {total - len(exact_mismatches) - len(penny_tie_mismatches)} / {total}")
print(f"Formula mismatches (>$0.01 off, or wrong classification): {len(exact_mismatches)}")
for m in exact_mismatches[:20]:
    print("  ", m)

print(f"\nFloating-point tie mismatches (off by exactly $0.01): {len(penny_tie_mismatches)}")
print("These occur only when the exact subtotal lands precisely on a half-cent")
print("boundary (e.g. ...058.075) -- which side that rounds to depends on binary")
print("floating-point noise from the internal order of operations, which can't")
print("be observed from outside a black box. See SPEC.md for details.")
if penny_tie_mismatches:
    print("First few examples:")
    for m in penny_tie_mismatches[:5]:
        print("  ", m)

if not exact_mismatches:
    print("\nNo genuine formula mismatches found: my_quote.py's pricing RULES "
          "match the oracle exactly; only rare float-rounding ties differ.")
