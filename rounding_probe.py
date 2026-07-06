import math
import random
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN
from oracle import quote as oracle_quote

random.seed(7)


def raw_subtotal(weight_kg, distance_km, category, coupon):
    tier = math.ceil(weight_kg * 2 - 1e-9)
    small = tier <= 27
    if small:
        wc = 20 * tier
        dc = 2.5 * distance_km
    else:
        wc = 18 * tier
        dc = 2.25 * distance_km
    sub = wc + dc
    if category == "electronics":
        sub *= 1.3
    elif category == "fragile":
        sub += 150 if small else 135
    if small and sub > 800:
        sub *= 0.9
    if coupon == "WELCOME10":
        sub -= 100
    return sub


def round_plain(x):
    return round(x, 2)


def round_half_up_float(x):
    return math.floor(x * 100 + 0.5) / 100 if x >= 0 else -math.floor(-x * 100 + 0.5) / 100


def round_half_up_decimal_from_float(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def round_half_even_decimal_from_float(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))


strategies = {
    "plain_round": round_plain,
    "half_up_float": round_half_up_float,
    "half_up_decimal_from_repr": round_half_up_decimal_from_float,
    "half_even_decimal_from_repr": round_half_even_decimal_from_float,
}

counts = {name: 0 for name in strategies}
total = 5000
CATEGORIES = ["standard", "electronics", "fragile", "books", "clothing", "food"]
COUPONS = ["", "WELCOME10"]

for _ in range(total):
    w = round(random.uniform(0.1, 100), random.choice([1, 2, 3]))
    d = round(random.uniform(1, 5000), random.choice([0, 1, 2]))
    cat = random.choice(CATEGORIES)
    coupon = random.choice(COUPONS)
    expected = oracle_quote(w, d, cat, coupon=coupon)
    sub = raw_subtotal(w, d, cat, coupon)
    for name, fn in strategies.items():
        got = fn(sub)
        if abs(got - expected) > 1e-9:
            counts[name] += 1

for name, c in counts.items():
    print(f"{name}: {c} mismatches / {total}")
