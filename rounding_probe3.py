import math
import random
from oracle import quote as oracle_quote

random.seed(7)
CATEGORIES = ["standard", "electronics", "fragile", "books", "clothing", "food"]
COUPONS = ["", "WELCOME10"]


def tier_of(w):
    return math.ceil(w * 2 - 1e-9)


def variant_e(w, d, cat, coupon):
    """Percentages expressed as integer ratios (13/10, 9/10) instead of float literals."""
    tier = tier_of(w)
    small = tier <= 27
    wc = (20 if small else 18) * tier
    dc = (2.5 if small else 2.25) * d
    sub = wc + dc
    if cat == "electronics":
        sub = sub * 13 / 10
    elif cat == "fragile":
        sub += 150 if small else 135
    if small and sub > 800:
        sub = sub * 9 / 10
    if coupon == "WELCOME10":
        sub -= 100
    return round(sub, 2)


def variant_f(w, d, cat, coupon):
    """Distance rate as int/int ratio too (5/2, 9/4)."""
    tier = tier_of(w)
    small = tier <= 27
    wc = (20 if small else 18) * tier
    dc = d * 5 / 2 if small else d * 9 / 4
    sub = wc + dc
    if cat == "electronics":
        sub = sub * 13 / 10
    elif cat == "fragile":
        sub += 150 if small else 135
    if small and sub > 800:
        sub = sub * 9 / 10
    if coupon == "WELCOME10":
        sub -= 100
    return round(sub, 2)


def variant_g(w, d, cat, coupon):
    """weight*rate computed as tier*rate vs rate*tier (multiplication order)."""
    tier = tier_of(w)
    small = tier <= 27
    wc = tier * (20 if small else 18)
    dc = d * (2.5 if small else 2.25)
    sub = wc + dc
    if cat == "electronics":
        sub = sub * 1.3
    elif cat == "fragile":
        sub += 150 if small else 135
    if small and sub > 800:
        sub = sub * 0.9
    if coupon == "WELCOME10":
        sub -= 100
    return round(sub, 2)


variants = {"e_ratio_pct": variant_e, "f_ratio_rate": variant_f, "g_mul_order": variant_g}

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
