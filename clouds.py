"""Cloud shapes that cover exactly the reported share of the sky. Standard library only."""
import math, random


def field(seed, drift, fx, fy, xs, ys):
    rng = random.Random(seed)
    table = [rng.random() for _ in range(4096)]
    def noise(x, y):
        i, j = math.floor(x), math.floor(y)
        u, v = x - i, y - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        at = lambda a, b: table[(a * 157 + b * 311 + (a * b) % 13) % 4096]
        return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v
    return [[sum(noise((x * fx + drift) * 2 ** o + 40 + 17 * o, (y + 60) * fy * 2 ** o + 9 * o) / 2 ** o for o in range(3)) for x in xs] for y in ys]


# marching squares: which cell edges a contour joins, by which corners are inside
JOIN = {1: ("LB",), 2: ("BR",), 3: ("LR",), 4: ("TR",), 5: ("LB", "TR"), 6: ("TB",), 7: ("LT",), 8: ("LT",),
        9: ("TB",), 10: ("LT", "BR"), 11: ("TR",), 12: ("LR",), 13: ("BR",), 14: ("LB",)}


def contour(f, level, xs, ys):
    ny, nx = len(ys), len(xs)
    val = lambda i, j: f[j][i] if 0 < i < nx - 1 and 0 < j < ny - 1 else level - .06
    link, spot = {}, {}
    def cross(i, j, p, q):
        a, b = val(i, j), val(p, q)
        k = (level - a) / (b - a)
        return xs[i] + (xs[p] - xs[i]) * k, ys[j] + (ys[q] - ys[j]) * k
    for j in range(ny - 1):
        for i in range(nx - 1):
            code = sum(b for b, c in ((8, (i, j)), (4, (i + 1, j)), (2, (i + 1, j + 1)), (1, (i, j + 1))) if val(*c) > level)
            for pair in JOIN.get(code, ()):
                ids = []
                for e in pair:
                    key, ends = {"T": (("h", i, j), (i, j, i + 1, j)), "B": (("h", i, j + 1), (i, j + 1, i + 1, j + 1)),
                                 "L": (("v", i, j), (i, j, i, j + 1)), "R": (("v", i + 1, j), (i + 1, j, i + 1, j + 1))}[e]
                    spot[key] = cross(*ends); ids.append(key)
                link.setdefault(ids[0], []).append(ids[1]); link.setdefault(ids[1], []).append(ids[0])
    out, seen = [], set()
    for start in link:
        if start in seen: continue
        loop, cur = [], start
        while cur is not None:
            seen.add(cur); loop.append(spot[cur])
            cur = next((n for n in link[cur] if n not in seen), None)
        if len(loop) < 5: continue
        mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(loop, loop[1:] + loop[:1])]
        out.append(f"M{mids[-1][0]:.0f} {mids[-1][1]:.0f}" + "".join(f"Q{p[0]:.0f} {p[1]:.0f} {m[0]:.0f} {m[1]:.0f}" for p, m in zip(loop, mids)) + "Z")
    return "".join(out)


def layer(cover, seed, drift, fx, fy, height):
    """Nested outlines, faint edge first, and darker cores. The second outline covers `cover` of the sky."""
    xs, ys = list(range(-160, 1461, 20)), list(range(-50, height + 41, 14))
    f = field(seed, drift, fx, fy, xs, ys)
    seen = sorted((v for row, y in zip(f, ys) for v, x in zip(row, xs) if 0 <= x <= 1280 and 0 <= y <= height), reverse=True)
    def outline(share):
        return contour(f, seen[int(share * len(seen))] if share < 1 else min(map(min, f)) - .1, xs, ys)
    return [outline(cover * k) for k in (1.07, 1)], [outline(cover * k) for k in (.5,)]
