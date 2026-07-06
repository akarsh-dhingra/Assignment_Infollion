from oracle import quote, reset_counter, queries_used

reset_counter()

print(f"{'w':>6}{'d':>7}{'standard':>10}{'electronics':>13}{'fragile':>10}{'elec_ratio':>12}{'frag_diff':>11}")
combos = [
    (2, 50), (2, 100), (2, 150), (2, 900), (2, 2000),
    (5, 50), (5, 100), (5, 700), (5, 2000),
    (10, 50), (10, 100), (10, 900),
    (20, 50), (20, 100), (20, 150), (20, 2000),
    (50, 50), (50, 100), (50, 150), (50, 2000),
    (100, 50), (100, 100), (100, 150),
]
for w, d in combos:
    s = quote(w, d, "standard")
    e = quote(w, d, "electronics")
    fr = quote(w, d, "fragile")
    print(f"{w:>6}{d:>7}{s:>10.2f}{e:>13.2f}{fr:>10.2f}{e/s:>12.4f}{fr-s:>11.2f}")

print("queries used:", queries_used())
