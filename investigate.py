"""
investigate.py -- systematic black-box probing of oracle.quote().

Runs controlled sweeps that vary one dimension at a time (holding the
others at a fixed baseline) so that each factor's effect on price can be
isolated by simple differencing, then dumps every (inputs, output) pair
to investigation_log.json for later analysis and for submission.

This script only ever CALLS oracle.quote() -- it never reads oracle.py's
source or its internals.
"""
import json
from oracle import quote, queries_used, reset_counter

reset_counter()

log = []


def probe(weight_kg, distance_km, category, express=False, coupon="", tag=""):
    price = quote(weight_kg, distance_km, category, express=express, coupon=coupon)
    log.append({
        "tag": tag,
        "weight_kg": weight_kg,
        "distance_km": distance_km,
        "category": category,
        "express": express,
        "coupon": coupon,
        "price": price,
    })
    return price


CATEGORIES = ["standard", "electronics", "fragile", "books", "clothing", "food"]

# ---------------------------------------------------------------------------
# 1. Weight sweep (distance, category, express, coupon held at baseline)
# ---------------------------------------------------------------------------
for w in [0.1, 0.2, 0.5, 0.9, 1.0, 1.1, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0,
          8.0, 9.0, 9.9, 10.0, 10.1, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0,
          75.0, 90.0, 99.0, 100.0]:
    probe(w, 100.0, "standard", tag="weight_sweep")

# ---------------------------------------------------------------------------
# 2. Distance sweep (weight, category, express, coupon held at baseline)
# ---------------------------------------------------------------------------
for d in [1.0, 2.0, 5.0, 9.0, 10.0, 11.0, 25.0, 49.0, 50.0, 51.0, 75.0, 99.0,
          100.0, 101.0, 150.0, 200.0, 250.0, 299.0, 300.0, 301.0, 500.0, 750.0,
          999.0, 1000.0, 1001.0, 1500.0, 2000.0, 2500.0, 3000.0, 4000.0, 5000.0]:
    probe(2.0, d, "standard", tag="distance_sweep")

# ---------------------------------------------------------------------------
# 3. Category sweep at multiple (weight, distance) baselines, to distinguish
#    a flat per-category surcharge from a multiplicative one.
# ---------------------------------------------------------------------------
for (w, d) in [(2.0, 100.0), (1.0, 1.0), (5.0, 500.0), (10.0, 1000.0), (0.1, 1.0), (50.0, 2000.0)]:
    for cat in CATEGORIES:
        probe(w, d, cat, tag=f"category_sweep_w{w}_d{d}")

# ---------------------------------------------------------------------------
# 4. Express sweep across multiple (weight, distance, category) combos.
# ---------------------------------------------------------------------------
for (w, d, cat) in [
    (2.0, 100.0, "standard"), (1.0, 1.0, "standard"), (10.0, 1000.0, "standard"),
    (50.0, 2500.0, "standard"), (2.0, 100.0, "electronics"), (2.0, 100.0, "fragile"),
    (5.0, 500.0, "food"), (0.1, 1.0, "standard"), (100.0, 5000.0, "standard"),
    (2.0, 5.0, "standard"), (2.0, 4999.0, "standard"),
]:
    probe(w, d, cat, express=False, tag=f"express_sweep_off")
    probe(w, d, cat, express=True, tag=f"express_sweep_on")

# ---------------------------------------------------------------------------
# 5. Coupon sweep -- known coupon at various price points, plus unknown/empty.
# ---------------------------------------------------------------------------
for (w, d, cat) in [
    (2.0, 100.0, "standard"), (1.0, 1.0, "standard"), (10.0, 1000.0, "standard"),
    (50.0, 2500.0, "standard"), (2.0, 100.0, "electronics"), (2.0, 100.0, "fragile"),
    (100.0, 5000.0, "food"),
]:
    probe(w, d, cat, coupon="", tag="coupon_none")
    probe(w, d, cat, coupon="WELCOME10", tag="coupon_welcome10")
    probe(w, d, cat, coupon="NOT_A_REAL_CODE", tag="coupon_unknown")
    probe(w, d, cat, coupon="welcome10", tag="coupon_lowercase")

# ---------------------------------------------------------------------------
# 6. Interaction / order-of-operations probes on asymmetric inputs so
#    effects can't accidentally cancel out.
# ---------------------------------------------------------------------------
for (w, d, cat) in [(7.0, 333.0, "electronics"), (13.0, 777.0, "fragile"), (3.0, 42.0, "food")]:
    probe(w, d, cat, express=False, coupon="", tag="interaction_base")
    probe(w, d, cat, express=True, coupon="", tag="interaction_express_only")
    probe(w, d, cat, express=False, coupon="WELCOME10", tag="interaction_coupon_only")
    probe(w, d, cat, express=True, coupon="WELCOME10", tag="interaction_both")

# ---------------------------------------------------------------------------
# 7. Boundary / rounding probes -- fine-grained fractional values to detect
#    step/tier boundaries and ceil()-like rounding.
# ---------------------------------------------------------------------------
for w in [0.95, 0.99, 1.0, 1.01, 1.05, 1.99, 2.0, 2.01]:
    probe(w, 100.0, "standard", tag="weight_boundary")
for d in [9.5, 9.99, 10.0, 10.01, 10.5, 99.5, 99.99, 100.0, 100.01]:
    probe(2.0, d, "standard", tag="distance_boundary")

print(f"Total probes used: {queries_used()}")

with open("investigation_log.json", "w") as f:
    json.dump(log, f, indent=2)

print(f"Logged {len(log)} probes to investigation_log.json")
