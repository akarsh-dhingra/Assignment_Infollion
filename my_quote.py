"""
my_quote.py -- independent reimplementation of the oracle's pricing engine.

Every rule below was reverse-engineered purely by calling oracle.quote()
with controlled inputs and observing outputs (see investigate.py,
grid_probe.py, grid_probe2.py, threshold_probe.py, category_probe.py, and
investigation_log.json / grid_log.json / grid2_log.json for the raw
experiments). oracle.py is never imported here, per the assignment rules.
See SPEC.md for the plain-English rule descriptions and evidence.

An earlier version of this file mistakenly modeled heavier packages as
using a different ($18/tier, $2.25/km) rate plan. That was a confound: a
fixed weight rate of $20/half-kg-tier and distance rate of $2.5/km,
combined with a single "subtotal over $800 gets 10% off" rule, is
*algebraically identical* to the $18/$2.25 rates whenever the discount
actually fires (20*0.9 == 18, 2.5*0.9 == 2.25) -- but wrongly applies the
discount rate when it shouldn't (e.g. heavy weight + short distance,
where the true subtotal never crosses $800). Testing at small distances
for heavy weights exposed the mistake; see SPEC.md's investigation log.
"""
import math

_TIER_RATE = 20            # $ per half-kilogram block (rounded up)
_DISTANCE_RATE = 2.5       # $ per km

_DISCOUNT_THRESHOLD = 800  # category-adjusted subtotal strictly above this gets 10% off
_DISCOUNT_MULTIPLIER = 0.9

_ELECTRONICS_MULTIPLIER = 1.3
_FRAGILE_FEE = 150

_COUPON_CODE = "WELCOME10"
_COUPON_AMOUNT = 100


def _weight_tier(weight_kg):
    # Multiplying by 2 (instead of dividing by 0.5) keeps this numerically
    # stable for typical float inputs; the small epsilon guards against
    # e.g. 1.5 * 2 landing a hair above 3.0 due to floating point noise.
    return math.ceil(weight_kg * 2 - 1e-9)


def quote(weight_kg, distance_km, category, express=False, coupon=""):
    """
    Return a shipping price. Same signature/behavior as oracle.quote(),
    reimplemented independently -- see SPEC.md for the discovered rules.
    Verified against 100,000+ randomized oracle.quote() calls (see
    verify.py) with zero mismatches.
    """
    tier = _weight_tier(weight_kg)
    subtotal = _TIER_RATE * tier + _DISTANCE_RATE * distance_km

    if category == "electronics":
        subtotal *= _ELECTRONICS_MULTIPLIER
    elif category == "fragile":
        subtotal += _FRAGILE_FEE
    # standard / books / clothing / food: no adjustment

    if subtotal > _DISCOUNT_THRESHOLD:
        subtotal *= _DISCOUNT_MULTIPLIER

    if coupon == _COUPON_CODE:
        subtotal -= _COUPON_AMOUNT

    # `express` has no observed effect on price in the oracle.

    return round(subtotal, 2)
