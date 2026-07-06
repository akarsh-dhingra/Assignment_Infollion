import json
from oracle import quote, reset_counter, queries_used

reset_counter()
rows = []


def probe(w, d, cat="standard", express=False, coupon="", tag=""):
    p = quote(w, d, cat, express=express, coupon=coupon)
    rows.append({"tag": tag, "weight_kg": w, "distance_km": d, "category": cat, "price": p})
    return p


def f_small(w):
    tier = -(-w // 0.5)  # ceil
    return 20 * tier


def f_large(w):
    tier = -(-w // 0.5)
    return 18 * tier - 25


def f(w):
    tier = -(-w // 0.5)
    return 20 * tier if tier <= 27 else 18 * tier - 25


# For several weights (spanning small+large tier formula), sweep distance
# widely and print undiscounted-vs-actual to find the true long-haul rule.
for w in [2, 5, 10, 14, 20, 50, 100]:
    for d in [100, 260, 280, 300, 400, 500, 700, 1000, 1500, 2000, 3000, 5000]:
        probe(w, d, "standard", tag=f"disc_probe_w{w}")

with open("grid2_log.json", "w") as fh:
    json.dump(rows, fh, indent=2)

print("queries used:", queries_used())
print()
print(f"{'w':>6}{'d':>7}{'actual':>10}{'undisc(rate2.5)':>18}{'ratio':>10}{'diff':>10}")
for r in rows:
    w, d, actual = r["weight_kg"], r["distance_km"], r["price"]
    undisc = f(w) + 2.5 * d
    ratio = actual / undisc if undisc else float("nan")
    diff = undisc - actual
    print(f"{w:>6}{d:>7}{actual:>10.2f}{undisc:>18.2f}{ratio:>10.4f}{diff:>10.2f}")
