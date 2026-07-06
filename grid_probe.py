"""
grid_probe.py -- dense (weight, distance) grid for category="standard",
plus targeted probes to pin down the weight tier transition zone and
verify whether the long-distance discount is distance-based, price-based,
or something else. Appends results to investigation_log.json under new
tags, and also writes a standalone grid_log.json for analysis.
"""
import json
from oracle import quote, reset_counter, queries_used

reset_counter()
rows = []


def probe(w, d, cat="standard", express=False, coupon="", tag=""):
    p = quote(w, d, cat, express=express, coupon=coupon)
    rows.append({"tag": tag, "weight_kg": w, "distance_km": d, "category": cat,
                 "express": express, "coupon": coupon, "price": p})
    return p


# Dense weight x distance grid, standard category
WEIGHTS = [0.1, 0.5, 1, 2, 3, 5, 7, 10, 10.5, 11, 12, 13, 14, 14.5, 15, 16,
           18, 20, 30, 50, 75, 100]
DISTANCES = [1, 50, 100, 150, 200, 249, 250, 251, 260, 300, 500, 1000, 2000,
             3000, 5000]

for w in WEIGHTS:
    for d in DISTANCES:
        probe(w, d, "standard", tag="grid")

# Fine transition zone for weight (10 to 15) at a clean d=100 (no distance discount)
for w in [10.0, 10.1, 10.2, 10.3, 10.5, 10.7, 11.0, 11.5, 12.0, 12.5, 13.0,
          13.5, 14.0, 14.5, 14.9, 15.0, 15.1]:
    probe(w, 100, "standard", tag="weight_transition")

# Fine transition zone for distance (240 to 260) at a clean w=2 (weight tier stable)
for d in [240, 245, 249, 249.5, 250, 250.5, 251, 252, 255, 260]:
    probe(2, d, "standard", tag="distance_transition")

# Category at a weight ABOVE the (suspected) tier-vs-continuous transition,
# combined with distance both below and above 250, to isolate interaction
for w in [20, 50]:
    for d in [100, 2000]:
        for cat in ["standard", "electronics", "fragile"]:
            probe(w, d, cat, tag=f"category_large_w{w}_d{d}")

print("queries used:", queries_used())
with open("grid_log.json", "w") as f:
    json.dump(rows, f, indent=2)
print(f"wrote {len(rows)} rows to grid_log.json")
