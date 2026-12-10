"""
Turn data/drawings.csv (exported from the Google Sheet) into data/triangles.json
for modeling.

Each triangle is reduced to its shape (the three angles) and assigned one of 7
"atoms": the finest categories (angle type x side type).

Also writes Monte Carlo samples of *random* triangles (vertices uniform on the
canvas, same too-small rejection rule as the experiment). These give each atom's
size in shape space, e.g. for a size-principle or random-triangle baseline.

Run:  python3 analysis/preprocess.py
"""
import csv, json, math, random, collections, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "drawings.csv"
OUT = ROOT / "data" / "triangles.json"

TOL = 5.0                 # degrees: "equal" angles / "right" angle tolerance
MIN_AREA_FRAC = 0.02      # same as CONFIG.MIN_AREA_FRAC in index.html
N_BASE_SAMPLES = 5000
PILOT_DATES = {"11/21/2026"}  # saved before the 11/25 wording changes

ATOMS = ["equilateral", "acute-isosceles", "acute-scalene",
         "right-isosceles", "right-scalene", "obtuse-isosceles", "obtuse-scalene"]

# Concepts a learner might infer from a set of examples (unions of atoms).
HYPOTHESES = {
    "triangle":    ATOMS,
    "acute":       ["equilateral", "acute-isosceles", "acute-scalene"],
    "right":       ["right-isosceles", "right-scalene"],
    "obtuse":      ["obtuse-isosceles", "obtuse-scalene"],
    "isosceles":   ["equilateral", "acute-isosceles", "right-isosceles", "obtuse-isosceles"],
    "scalene":     ["acute-scalene", "right-scalene", "obtuse-scalene"],
    "equilateral": ["equilateral"],
}


def angles(v):
    out = []
    for i in range(3):
        a, b, c = v[i], v[(i + 1) % 3], v[(i + 2) % 3]
        u = (b[0] - a[0], b[1] - a[1]); w = (c[0] - a[0], c[1] - a[1])
        cos = (u[0] * w[0] + u[1] * w[1]) / (math.hypot(*u) * math.hypot(*w))
        out.append(math.degrees(math.acos(max(-1.0, min(1.0, cos)))))
    return sorted(out)


def atom(A):
    if all(abs(a - 60) < TOL for a in A):
        return "equilateral"
    iso = (A[1] - A[0] < TOL) or (A[2] - A[1] < TOL)
    kind = "right" if abs(A[2] - 90) < TOL else ("obtuse" if A[2] > 90 else "acute")
    return f"{kind}-{'isosceles' if iso else 'scalene'}"


def dist_from_equilateral(A):
    """0 for equilateral; ~1 for very degenerate triangles."""
    return math.sqrt(sum((a - 60) ** 2 for a in A)) / 60 / math.sqrt(6)


def has_horizontal_side(v):
    for i in range(3):
        p, q = v[i], v[(i + 1) % 3]
        ang = abs(math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))) % 180
        if min(ang, 180 - ang) < TOL:
            return True
    return False


def describe(v):
    A = angles(v)
    return {"atom": atom(A), "angles": [round(a, 2) for a in A],
            "d": round(dist_from_equilateral(A), 4), "horizontal": has_horizontal_side(v)}


def area(v):
    return abs(sum(v[i][0] * v[(i + 1) % 3][1] - v[(i + 1) % 3][0] * v[i][1] for i in range(3))) / 2


def base_samples(n, seed=0):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        v = [[rng.random(), rng.random()] for _ in range(3)]
        if area(v) < MIN_AREA_FRAC:
            continue
        d = describe(v)
        out.append({"atom": d["atom"], "d": d["d"]})
    return out


def main():
    rows = list(csv.DictReader(open(CSV)))
    pilot = {r["participant_id"] for r in rows if r["received_at"] in PILOT_DATES}
    rows = [r for r in rows if r["shape"] == "triangle" and r["participant_id"] not in pilot]

    draw = collections.defaultdict(list)
    teach = collections.defaultdict(list)
    for r in rows:
        v = json.loads(r["vertices"])
        scale = 1.0 / float(r["canvas_size"])
        rec = {**describe(v), "vertices": [[round(x * scale, 4), round(y * scale, 4)] for x, y in v]}
        if r["block"] == "draw":
            draw[r["participant_id"]].append((int(r["trial_index"]), rec))
        else:
            teach[r["participant_id"]].append((int(r["position"]), rec))

    draw_out, teach_out = [], []
    for pid in sorted(draw):
        for rep, (_, rec) in enumerate(sorted(draw[pid], key=lambda t: t[0])):
            draw_out.append({"pid": pid, "rep": rep, **rec})       # rep 0 = first triangle drawn
        items = [rec for _, rec in sorted(teach[pid], key=lambda t: t[0])]
        teach_out.append({"pid": pid, "items": items})

    data = {"atoms": ATOMS, "hypotheses": HYPOTHESES, "tolerance_deg": TOL,
            "base": base_samples(N_BASE_SAMPLES), "draw": draw_out, "teach": teach_out}
    OUT.write_text(json.dumps(data))

    base_counts = collections.Counter(s["atom"] for s in data["base"])
    print(f"excluded pilot participants: {sorted(pilot)}")
    print(f"participants: {len(teach_out)}  draw triangles: {len(draw_out)}  teach sets: {len(teach_out)}")
    print("atom            base-rate  draw(1st)  draw(all)  teach")
    first = collections.Counter(d["atom"] for d in draw_out if d["rep"] == 0)
    alld = collections.Counter(d["atom"] for d in draw_out)
    tch = collections.Counter(it["atom"] for s in teach_out for it in s["items"])
    nf, na, nt = sum(first.values()), sum(alld.values()), sum(tch.values())
    for a in ATOMS:
        print(f"{a:17s}{base_counts[a] / N_BASE_SAMPLES:8.3f}{first[a] / nf:10.3f}{alld[a] / na:11.3f}{tch[a] / nt:8.3f}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
