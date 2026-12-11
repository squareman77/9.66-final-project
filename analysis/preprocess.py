"""
Turn data/drawings.csv (exported from the Google Sheet) into one CSV per shape:
data/triangles.csv, data/rectangles.csv, data/quadrilaterals.csv.
No cutoffs or categories are applied here; that is left to the models.

Common columns:
  participant_id
  block       "draw" (just draw one) or "teach" (a set of 4 to teach the shape)
  index       draw: 0-3, the order this participant drew this shape in (0 = first)
              teach: 0-3, the canvas position within the set
  perimeter   in canvas side lengths (draw canvas = 480px, teach canvas = 250px,
              so drawings on the two canvases are on the same scale)
  area        as a fraction of the canvas area. Computed with the same formula
              the experiment used to reject shapes with area < 0.02 (the
              shoelace formula; for a self-intersecting quadrilateral this is
              the difference of its two lobes, not their sum).

Directions ("dir_*") are the direction of a side as seen on screen, in degrees
in [0, 180): 0 = horizontal, 90 = vertical, increasing counterclockwise.

triangles.csv
  angle_small, angle_mid, angle_large   interior angles, sorted (sum to 180)
  dir_opp_small, dir_opp_mid, dir_opp_large
                                        direction of the side opposite each angle

rectangles.csv, quadrilaterals.csv (same columns)
  convexity   convex | concave | self-intersecting
  angle_1..4  interior angles in order around the shape (sum to 360; a concave
              shape has one angle > 180). Blank if self-intersecting.
  side_1..4   side lengths as a fraction of the perimeter; side i joins corner i
              to corner i+1 (side_4 joins corner 4 to corner 1)
  dir_1..4    direction of side i
  Corners are listed counterclockwise (as seen on screen), starting at the
  largest angle. Self-intersecting shapes have no defined angles or
  orientation, so they keep the order the participant clicked in.

Run:  python3 analysis/preprocess.py
"""
import csv, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
IN = ROOT / "data" / "drawings.csv"
OUT = {s: ROOT / "data" / f"{s}s.csv" for s in ["triangle", "rectangle", "quadrilateral"]}

PILOT_DATES = {"11/21/2026"}  # saved before the 11/25 wording changes


# ---------- geometry (vertices in screen pixels, y pointing down) ----------
def to_math(v):
    """Flip y so that counterclockwise / directions match what is seen on screen."""
    return [(x, -y) for x, y in v]


def side_length(p, q):
    return math.hypot(q[0] - p[0], q[1] - p[1])


def direction(p, q):
    """Direction of the line through p and q, degrees in [0, 180)."""
    return math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 180


def perimeter(v):
    return sum(side_length(v[i], v[(i + 1) % len(v)]) for i in range(len(v)))


def signed_area(v):
    return sum(v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1]
               for i in range(len(v))) / 2


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segments_cross(p, q, r, s):
    return cross(p, q, r) * cross(p, q, s) < 0 and cross(r, s, p) * cross(r, s, q) < 0


def interior_angles_ccw(v):
    """Interior angles of a simple polygon whose vertices are in counterclockwise order."""
    n = len(v)
    out = []
    for i in range(n):
        a, b, c = v[i - 1], v[i], v[(i + 1) % n]
        turn = math.atan2(cross(a, b, c), (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]))
        out.append(180 - math.degrees(turn))  # left turn -> < 180, right turn (reflex) -> > 180
    return out


# ---------- per-shape rows ----------
def triangle_row(v_screen, canvas):
    v = to_math(v_screen)
    if signed_area(v) < 0:
        v = v[::-1]
    angles = interior_angles_ccw(v)
    # side opposite corner i joins corners i+1 and i+2
    opp_dir = [direction(v[(i + 1) % 3], v[(i + 2) % 3]) for i in range(3)]
    order = sorted(range(3), key=lambda i: angles[i])
    return ([round(perimeter(v) / canvas, 4), round(abs(signed_area(v)) / canvas ** 2, 5)]
            + [round(angles[i], 2) for i in order]
            + [round(opp_dir[i], 2) for i in order])


def quad_row(v_screen, canvas):
    v = to_math(v_screen)
    if segments_cross(v[0], v[1], v[2], v[3]) or segments_cross(v[1], v[2], v[3], v[0]):
        convexity, angles = "self-intersecting", None
    else:
        if signed_area(v) < 0:
            v = v[::-1]
        angles = interior_angles_ccw(v)
        convexity = "convex" if max(angles) < 180 else "concave"
        start = max(range(4), key=lambda i: angles[i])
        v, angles = v[start:] + v[:start], angles[start:] + angles[:start]
    P = perimeter(v)
    sides = [side_length(v[i], v[(i + 1) % 4]) / P for i in range(4)]
    dirs = [direction(v[i], v[(i + 1) % 4]) for i in range(4)]
    return ([convexity, round(P / canvas, 4), round(abs(signed_area(v)) / canvas ** 2, 5)]
            + ([round(a, 2) for a in angles] if angles else [""] * 4)
            + [round(s, 4) for s in sides] + [round(d, 2) for d in dirs])


HEADERS = {
    "triangle": ["perimeter", "area", "angle_small", "angle_mid", "angle_large",
                 "dir_opp_small", "dir_opp_mid", "dir_opp_large"],
    "quad": ["convexity", "perimeter", "area"] + [f"angle_{i}" for i in range(1, 5)]
            + [f"side_{i}" for i in range(1, 5)] + [f"dir_{i}" for i in range(1, 5)],
}


def main():
    rows = list(csv.DictReader(open(IN)))
    pilot = {r["participant_id"] for r in rows if r["received_at"] in PILOT_DATES}
    rows = [r for r in rows if r["participant_id"] not in pilot]
    rows.sort(key=lambda r: (r["participant_id"], r["block"], int(r["trial_index"]), r["position"] or ""))
    print(f"excluded pilot participants: {sorted(pilot)}")

    for shape, path in OUT.items():
        draw_count = {}
        out = []
        for r in (r for r in rows if r["shape"] == shape):
            pid = r["participant_id"]
            if r["block"] == "draw":  # trial_index counts all shapes; renumber within this shape
                idx = draw_count.get(pid, 0)
                draw_count[pid] = idx + 1
            else:
                idx = int(r["position"])
            v, canvas = json.loads(r["vertices"]), float(r["canvas_size"])
            geom = triangle_row(v, canvas) if shape == "triangle" else quad_row(v, canvas)
            out.append([pid, r["block"], idx] + geom)
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["participant_id", "block", "index"]
                       + HEADERS["triangle" if shape == "triangle" else "quad"])
            w.writerows(out)
        n_draw = sum(1 for o in out if o[1] == "draw")
        print(f"{shape:14s} participants: {len(draw_count)}  draw: {n_draw}  teach: {len(out) - n_draw}  -> {path}")


if __name__ == "__main__":
    main()
