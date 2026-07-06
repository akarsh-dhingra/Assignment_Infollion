from oracle import quote, reset_counter, queries_used

reset_counter()


def f(w):
    tier = -(-w // 0.5)
    return 20 * tier if tier <= 27 else 18 * tier - 25


def undisc(w, d):
    return f(w) + 2.5 * d


def is_discounted(w, d):
    actual = quote(w, d, "standard")
    u = undisc(w, d)
    return abs(actual - u) > 1e-6, actual, u


for w, lo, hi in [(2, 280, 300), (5, 100, 260), (10, 100, 260), (13, 100, 260), (13.5, 100, 400)]:
    # binary search smallest d in (lo, hi] where discount kicks in, using distance
    # steps of 0.01 precision via float bisection
    a, b = lo, hi
    for _ in range(40):
        mid = (a + b) / 2
        disc, actual, u = is_discounted(w, mid)
        if disc:
            b = mid
        else:
            a = mid
    disc_b, actual_b, u_b = is_discounted(w, b)
    disc_a, actual_a, u_a = is_discounted(w, a)
    print(f"w={w}: last-no-discount d={a:.4f} subtotal={u_a:.4f} price={actual_a:.4f} | "
          f"first-discount d={b:.4f} subtotal={u_b:.4f} price={actual_b:.4f}")

print("queries used:", queries_used())
