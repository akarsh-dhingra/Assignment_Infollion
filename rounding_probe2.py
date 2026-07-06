import math
import random
from oracle import quote as oracle_quote

random.seed(7)
CATEGORIES = ["standard", "electronics", "fragile", "books", "clothing", "food"]
COUPONS = ["", "WELCOME10"]


def tier_of(w):
    return math.ceil(w * 2 - 1e-9)


def variant_a(w, d, cat, coupon):
    """Single expression, no intermediate rounding (current approach)."""
    tier = tier_of(w)
    small = tier <= 27
    wc = (20 if small else 18) * tier
    dc = (2.5 if small else 2.25) * d
    sub = wc + dc
    if cat == "electronics":
        sub *= 1.3
    elif cat == "fragile":
        sub += 150 if small else 135
    if small and sub > 800:
        sub *= 0.9
    if coupon == "WELCOME10":
        sub -= 100
    return round(sub, 2)


def variant_b(w, d, cat, coupon):
    """Round to cents after every stage."""
    tier = tier_of(w)
    small = tier <= 27
    wc = (20 if small else 18) * tier
    dc = (2.5 if small else 2.25) * d
    sub = round(wc + dc, 2)
    if cat == "electronics":
        sub = round(sub * 1.3, 2)
    elif cat == "fragile":
        sub = round(sub + (150 if small else 135), 2)
    if small and sub > 800:
        sub = round(sub * 0.9, 2)
    if coupon == "WELCOME10":
        sub = round(sub - 100, 2)
    return sub


def variant_c(w, d, cat, coupon):
    """Compute distance first, then weight (addition order swapped)."""
    tier = tier_of(w)
    small = tier <= 27
    wc = (20 if small else 18) * tier
    dc = (2.5 if small else 2.25) * d
    sub = dc + wc
    if cat == "electronics":
        sub = sub * 1.3
    elif cat == "fragile":
        sub = sub + (150 if small else 135)
    if small and sub > 800:
        sub = sub * 0.9
    if coupon == "WELCOME10":
        sub = sub - 100
    return round(sub, 2)


def variant_d(w, d, cat, coupon):
    """Discount expressed as sub - sub*0.1 instead of sub*0.9."""
    tier = tier_of(w)
    small = tier <= 27
    wc = (20 if small else 18) * tier
    dc = (2.5 if small else 2.25) * d
    sub = wc + dc
    if cat == "electronics":
        sub *= 1.3
    elif cat == "fragile":
        sub += 150 if small else 135
    if small and sub > 800:
        sub = sub - sub * 0.1
    if coupon == "WELCOME10":
        sub -= 100
    return round(sub, 2)


variants = {"a_single_expr": variant_a, "b_round_each_stage": variant_b,
            "c_swap_add_order": variant_c, "d_discount_as_subtract": variant_d}

counts = {k: 0 for k in variants}
total = 8000
for _ in range(total):
    w = round(random.uniform(0.1, 100), random.choice([1, 2, 3]))
    d = round(random.uniform(1, 5000), random.choice([0, 1, 2]))
    cat = random.choice(CATEGORIES)
    coupon = random.choice(COUPONS)
    expected = oracle_quote(w, d, cat, coupon=coupon)
    for name, fn in variants.items():
        got = fn(w, d, cat, coupon)
        if abs(got - expected) > 1e-9:
            counts[name] += 1

for name, c in counts.items():
    print(f"{name}: {c} mismatches / {total}")
