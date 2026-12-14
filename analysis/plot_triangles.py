"""
Plots of participants' triangles, Draw vs. Teach. Reads data/triangles.csv.

1. analysis/figures/triangles_simplex_dots.png
   Triangle shapes in the angle simplex, one dot per triangle. A triangle's angles
   sum to 180, so each triangle is a point in a 2-simplex. With angles sorted
   (largest >= middle >= smallest) every triangle falls in one sixth of it, so the
   plot zooms into that sector. Its corners and sides are labeled:
     - bottom corner                 equilateral (60, 60, 60)
     - left side                     isosceles, two smallest angles equal
     - lower-right side              isosceles, two largest angles equal
     - upper-right side              degenerate (smallest angle = 0)
     - dashed line                   right triangles (above: obtuse, below: acute)

2. analysis/figures/triangles_perimeter.png
   Distribution of perimeters, in canvas side lengths (comparable across the
   480px Draw canvas and the 250px Teach canvases).

3. analysis/figures/triangles_area.png
   Distribution of areas, as a fraction of the canvas area. The hatched band
   marks what the experiment did not allow (area < 0.02 had to be redrawn).

4. analysis/figures/triangles_directions.png
   Side directions (0-180 degrees, 0 = horizontal), pooling all 3 sides of every
   triangle: each side drawn as a line through the center of a circle (darker =
   more sides), plus a histogram (triangles_directions_hist.png).

5. analysis/figures/triangles_concepts.png
   Draw vs. Teach: each set of 4 counted once, under the most specific (smallest)
   concept that contains all 4 triangles. Concepts are the models' (5 degree tolerance).

Run:  python3 analysis/plot_triangles.py
"""
import math
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

from plot_common import BLOCKS, COLORS, INK, MIN_AREA_FRAC, MUTED, REF, load, plot_direction_hist, plot_direction_lines, plot_hist, save, style_axes

TITLES = {"draw": "Draw  (“Please draw a triangle”)", "teach": "Teach  (sets of 4 to teach “triangle”)"}

# Simplex corners: top <- largest angle, bottom-left <- smallest, bottom-right <- middle.
TOP, LEFT, RIGHT = (0.5, math.sqrt(3) / 2), (0.0, 0.0), (1.0, 0.0)


def to_xy(large, small, mid):
    return ((large * TOP[0] + small * LEFT[0] + mid * RIGHT[0]) / 180,
            (large * TOP[1] + small * LEFT[1] + mid * RIGHT[1]) / 180)



def plot_simplex(data):
    """Triangle shapes in the angle simplex, one dot per triangle."""
    EQ, DEG_TOP, DEG_RIGHT = to_xy(60, 60, 60), to_xy(180, 0, 0), to_xy(90, 0, 90)
    sector = [EQ, DEG_TOP, DEG_RIGHT]

    fig, axes = plt.subplots(1, 2, figsize=(10, 7.2))
    for ax, b in zip(axes, BLOCKS):
        xy = [to_xy(t["angle_large"], t["angle_small"], t["angle_mid"]) for t in data[b]]
        ax.scatter([p[0] for p in xy], [p[1] for p in xy], s=6, color=COLORS[b], alpha=0.35,
                   linewidths=0, zorder=2)
        ax.add_patch(Polygon(sector, closed=True, fill=False, edgecolor=REF, lw=1, zorder=3))
        # right triangles: largest = 90, from right-isosceles to the degenerate corner
        p, q = to_xy(90, 45, 45), to_xy(90, 0, 90)
        ax.plot([p[0], q[0]], [p[1], q[1]], color=INK, lw=1, ls=(0, (4, 3)), zorder=3)
        ax.text(q[0] + 0.016, q[1], "right", va="center", ha="left", color=INK, fontsize=9)
        ax.text(q[0] + 0.016, q[1] + 0.022, "obtuse ↑", va="center", ha="left", color=MUTED, fontsize=8.5)
        ax.text(q[0] + 0.016, q[1] - 0.022, "acute ↓", va="center", ha="left", color=MUTED, fontsize=8.5)
        # key points, labeled with their angles (largest, middle, smallest)
        for pt in (EQ, DEG_TOP, DEG_RIGHT, p):
            ax.plot(*pt, "o", ms=4, color=INK, zorder=4, clip_on=False)
        ax.text(EQ[0], EQ[1] - 0.015, "equilateral\n(60°, 60°, 60°)", ha="center", va="top", color=INK, fontsize=9)
        ax.text(DEG_TOP[0], DEG_TOP[1] + 0.012, "degenerate\n(180°, 0°, 0°)", ha="center", va="bottom",
                color=INK, fontsize=8.5)
        ax.text(p[0] - 0.012, p[1], "right isosceles\n(90°, 45°, 45°)", ha="right", va="center",
                color=INK, fontsize=9)
        ax.text(DEG_RIGHT[0] + 0.006, DEG_RIGHT[1] + 0.05, "degenerate\n(90°, 90°, 0°)", ha="left",
                va="bottom", color=INK, fontsize=8.5)
        # the three sides, labeled along each side (outside the sector)
        def side_label(a, b_, text, off):
            (x0, y0), (x1, y1) = a, b_
            ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
            if ang > 90 or ang < -90:
                ang += 180
            nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))  # "up" for the text
            ax.text((x0 + x1) / 2 + off * nx, (y0 + y1) / 2 + off * ny, text, rotation=ang,
                    rotation_mode="anchor", ha="center", va="bottom" if off > 0 else "top",
                    color=INK, fontsize=9)
        side_label(to_xy(95, 42.5, 42.5), DEG_TOP, "isosceles: two smallest equal", 0.012)
        side_label(DEG_TOP, DEG_RIGHT, "degenerate: smallest angle = 0°", 0.012)
        side_label(to_xy(68, 44, 68), to_xy(84, 12, 84), "isosceles: two largest equal", -0.016)
        ax.set_title(f"{TITLES[b]}\n{len(data[b])} triangles", fontsize=11, color=INK, loc="left")
        ax.set_aspect("equal"); ax.axis("off")
        ax.set_xlim(EQ[0] - 0.13, DEG_RIGHT[0] + 0.1); ax.set_ylim(EQ[1] - 0.06, DEG_TOP[1] + 0.06)
    fig.suptitle("Triangle shapes in the angle simplex (angles sorted)", fontsize=13, color=INK,
                 x=0.02, y=0.98, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save(fig, "triangles_simplex_dots.png")


TOL = 5  # degrees, same as the models (webppl/triangles.wppl)
CONCEPTS = {  # membership from sorted angles (small, mid, large), same rules as webppl/trigeom
    "triangle": lambda s, m, l: True,
    "acute": lambda s, m, l: l < 90 - TOL,
    "right": lambda s, m, l: abs(l - 90) <= TOL,
    "obtuse": lambda s, m, l: l > 90 + TOL,
    "isosceles": lambda s, m, l: m - s <= TOL or l - m <= TOL or CONCEPTS["equilateral"](s, m, l),
    "scalene": lambda s, m, l: not CONCEPTS["isosceles"](s, m, l),
    "equilateral": lambda s, m, l: s >= 60 - TOL and l <= 60 + TOL,
}


def concept_sizes(step=0.25):
    """Fraction of all triangle shapes (area of the angle simplex) inside each concept."""
    grid = []
    for i in range(int(60 / step)):
        for j in range(int(120 / step)):
            s, l = (i + 0.5) * step, 60 + (j + 0.5) * step
            m = 180 - s - l
            if s <= m <= l:
                grid.append((s, m, l))
    return {c: sum(f(*t) for t in grid) / len(grid) for c, f in CONCEPTS.items()}


def plot_concepts(data):
    """Draw and teach sets, counted by the smallest concept containing all 4 of their triangles."""
    size = concept_sizes()
    order = sorted(CONCEPTS, key=size.get, reverse=True)  # largest concept first
    fig, ax = plt.subplots(figsize=(9, 4.5))
    width = 0.38
    for b, shift in zip(BLOCKS, (-0.5, 0.5)):
        sets = {}
        for t in data[b]:
            sets.setdefault(t["participant_id"], []).append((t["angle_small"], t["angle_mid"], t["angle_large"]))
        assert all(len(ts) == 4 for ts in sets.values())
        counts = dict.fromkeys(order, 0)
        for ts in sets.values():
            containing = [c for c in order if all(CONCEPTS[c](*t) for t in ts)]
            counts[containing[-1]] += 1
        bars = ax.bar([i + shift * (width + 0.02) for i in range(len(order))], [counts[c] for c in order],
                      width=width, color=COLORS[b], label=f"{b.capitalize()}  ({len(sets)} sets)")
        ax.bar_label(bars, padding=3, color=INK)
    ax.set_xticks(range(len(order)), order)
    ax.margins(y=0.1)
    style_axes(ax, "Most specific concept containing all 4 triangles in a set",
               "Concept", "Sets")
    ax.legend(frameon=False)
    fig.tight_layout()
    save(fig, "triangles_concepts.png")


def main():
    data = load("triangle")
    plot_concepts(data)
    plot_simplex(data)
    col = lambda key: {b: [t[key] for t in data[b]] for b in BLOCKS}
    plot_hist(col("perimeter"), 0.1, "Perimeter (canvas side lengths)", "triangles",
              "Triangle perimeters", "triangles_perimeter.png")
    plot_hist(col("area"), 0.01, "Area (fraction of canvas area)", "triangles",
              "Triangle areas", "triangles_area.png", cutoff=MIN_AREA_FRAC)
    sides = ["dir_opp_small", "dir_opp_mid", "dir_opp_large"]
    sides_dirs = {b: [t[k] for t in data[b] for k in sides] for b in BLOCKS}
    plot_direction_lines(sides_dirs, "sides", "Triangle side directions (all 3 sides of every triangle)", "triangles_directions.png")
    plot_direction_hist(sides_dirs, "sides", "Triangle side directions (all 3 sides of every triangle)", "triangles_directions_hist.png")


if __name__ == "__main__":
    main()
