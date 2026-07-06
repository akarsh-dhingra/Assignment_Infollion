import json

rows = json.load(open("grid_log.json"))
grid = {(r["weight_kg"], r["distance_km"]): r["price"] for r in rows if r["tag"] == "grid"}

WEIGHTS = sorted(set(w for w, d in grid))
DISTANCES = sorted(set(d for w, d in grid))

print("=== raw grid (rows=weight, cols=distance) ===")
header = "w\\d".ljust(8) + "".join(str(d).rjust(10) for d in DISTANCES)
print(header)
for w in WEIGHTS:
    line = str(w).ljust(8)
    for d in DISTANCES:
        line += f"{grid[(w, d)]:10.2f}"
    print(line)

print()
print("=== additivity check: price(w,d) - price(w,100) - price(2,d) + price(2,100) ===")
base_w_100 = {w: grid[(w, 100)] for w in WEIGHTS}
base_2_d = {d: grid[(2, d)] for d in DISTANCES}
base_2_100 = grid[(2, 100)]
for w in WEIGHTS:
    line = str(w).ljust(8)
    for d in DISTANCES:
        resid = grid[(w, d)] - base_w_100[w] - base_2_d[d] + base_2_100
        line += f"{resid:10.2f}"
    print(line)

print()
print("=== ratio check: price(w,d) / (price(w,100)/price(2,100) * price(2,d)) ===")
for w in WEIGHTS:
    line = str(w).ljust(8)
    for d in DISTANCES:
        pred = (base_w_100[w] / base_2_100) * base_2_d[d]
        ratio = grid[(w, d)] / pred if pred else float('nan')
        line += f"{ratio:10.4f}"
    print(line)
