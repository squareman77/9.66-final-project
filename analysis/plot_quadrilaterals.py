"""
Plots of participants' quadrilaterals, Draw vs. Teach. Reads data/quadrilaterals.csv.

1. analysis/figures/quadrilaterals_perimeter.png
   Distribution of perimeters, in canvas side lengths (comparable across the
   480px Draw canvas and the 250px Teach canvases).

2. analysis/figures/quadrilaterals_area.png
   Distribution of areas, as a fraction of the canvas area. The hatched band
   marks what the experiment did not allow (area < 0.02 had to be redrawn).
   For the few self-intersecting shapes, area is the experiment's own formula
   (difference of the two lobes).

3. analysis/figures/quadrilaterals_directions.png
   Side directions, pooling all 4 sides of every quadrilateral: each side drawn as a line
   through the center of a circle (darker = more sides), plus a histogram
   (quadrilaterals_directions_hist.png).

4. analysis/figures/quadrilaterals_parallel_dots.png
   "Parallel sides" map, one dot per quadrilateral. A quadrilateral has two pairs
   of opposite sides (sides 1 & 3, sides 2 & 4). For each pair, the angle between
   the two sides' directions says how far they are from parallel (0 = parallel,
   90 = perpendicular). x = the more parallel pair, y = the less parallel pair, so
   every shape falls in the triangle x <= y. Its corners and sides are labeled,
   each with a small example shape.

5. analysis/figures/quadrilaterals_convexity.png
   Convex / concave / self-intersecting counts per block.

Run:  python3 analysis/plot_quadrilaterals.py
"""
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

from plot_common import (BLOCKS, COLORS, INK, MIN_AREA_FRAC, MUTED, REF, load,
                         plot_direction_hist, plot_direction_lines, plot_hist, save, style_axes)

TITLES = {"draw": "Draw  (“Please draw a quadrilateral”)",
          "teach": "Teach  (sets of 4 to teach “quadrilateral”)"}


def nonparallel(d1, d2):
    """Angle between two side directions (each in [0, 180)), in [0, 90]."""
    diff = abs(d1 - d2) % 180
    return min(diff, 180 - diff)


def parallel_point(q):
    a = nonparallel(q["dir_1"], q["dir_3"])
    b = nonparallel(q["dir_2"], q["dir_4"])
    return min(a, b), max(a, b)


# small example shapes for the corners and sides of the parallel map (vertex lists, any scale)
EXAMPLE_QUADS = {
    "parallelogram": [(0, 0), (2, 0), (2.8, 1.2), (0.8, 1.2)],
    "parallel + perpendicular": [(0, 0), (3, 0), (2, 1), (1, 1)],        # legs at 45 and 135 degrees
    "both perpendicular": [(0, 0), (2, 0), (1, 2), (1, 0.5)],            # opposite sides at 90 degrees
    "trapezoid": [(0, 0), (3, 0), (2.2, 1.2), (0.5, 1.2)],
    "equal": [(0, 0.9), (0.7, 0), (0, -0.5), (-0.7, 0)],                  # kite: both pairs equally off
    "top side": [(0, 0), (3, 0), (1.966, 1.034), (0.5, 0.5)],         # legs at 90 degrees, other pair 20
}
QUAD_GLYPH = 6.0  # size of an example shape, in plot units (degrees)


def draw_example(ax, name, center):
    pts = EXAMPLE_QUADS[name]
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    k = QUAD_GLYPH / max(max(xs) - min(xs), max(ys) - min(ys))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    ax.add_patch(Polygon([(center[0] + k * (x - cx), center[1] + k * (y - cy)) for x, y in pts], closed=True,
                         facecolor="none", edgecolor=INK, lw=0.9, zorder=5, clip_on=False))


def plot_parallel(data):
    """The parallel-sides map, one dot per quadrilateral."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 7.4))
    for ax, b in zip(axes, BLOCKS):
        pts = [parallel_point(q) for q in data[b]]
        ax.scatter([x for x, _ in pts], [y for _, y in pts], s=6, color=COLORS[b], alpha=0.35,
                   linewidths=0, zorder=2, clip_on=False)
        ax.add_patch(Polygon([(0, 0), (0, 90), (90, 90)], closed=True, fill=False, edgecolor=REF, lw=1, zorder=3))
        # corners, labeled
        for pt in [(0, 0), (0, 90), (90, 90)]:
            ax.plot(*pt, "o", ms=4, color=INK, zorder=4, clip_on=False)
        ax.text(12.5, 0.5, "parallelogram\n(both pairs parallel: 0°, 0°)", ha="left", va="bottom",
                color=INK, fontsize=9)
        ax.text(0.5, 91.5, "one pair parallel, other pair\nperpendicular (0°, 90°)", ha="left", va="bottom",
                color=INK, fontsize=9)
        ax.text(93, 91, "both pairs\nperpendicular\n(90°, 90°)", ha="left", va="bottom", color=INK, fontsize=9)
        # sides, labeled along each side
        ax.text(-6, 45, "trapezoid: one pair parallel (x = 0°)", rotation=90, ha="center", va="center",
                color=INK, fontsize=9)
        ax.text(50, 43, "both pairs equally far from parallel (x = y)", rotation=45, rotation_mode="anchor",
                ha="center", va="top", color=INK, fontsize=9)
        ax.text(52, 91.5, "less parallel pair\nperpendicular (y = 90°)", ha="left", va="bottom", color=INK, fontsize=9)
        # an example shape next to each corner and side label (all in empty parts of the plot)
        draw_example(ax, "parallelogram", (7, 1.2))
        draw_example(ax, "parallel + perpendicular", (-5.5, 95))
        draw_example(ax, "both perpendicular", (95.5, 85.5))
        draw_example(ax, "trapezoid", (-5.5, 79))
        draw_example(ax, "equal", (76, 65))
        draw_example(ax, "top side", (47.5, 95))
        ax.set_xlim(-12, 112); ax.set_ylim(-4, 104); ax.set_aspect("equal")
        ax.set_xticks(range(0, 91, 15)); ax.set_yticks(range(0, 91, 15))
        ax.set_xticklabels([f"{t}°" for t in range(0, 91, 15)])
        ax.set_yticklabels([f"{t}°" for t in range(0, 91, 15)])
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
        for sp in ["left", "bottom"]:
            ax.spines[sp].set_color(REF)
            ax.spines[sp].set_bounds(0, 90)
        ax.tick_params(colors=MUTED)
        ax.set_xlabel("x = more parallel pair: angle between its sides", color=INK)
        ax.set_ylabel("y = less parallel pair: angle between its sides", color=INK)
        ax.set_title(f"{TITLES[b]}\n{len(data[b])} quadrilaterals", fontsize=11, color=INK, loc="left")
    fig.suptitle("How parallel are the opposite sides?", fontsize=13, color=INK, x=0.02, y=0.98, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    save(fig, "quadrilaterals_parallel_dots.png")


def plot_convexity(data):
    kinds = ["convex", "concave", "self-intersecting"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    width = 0.38
    for k, b in enumerate(BLOCKS):
        n = len(data[b])
        counts = [sum(1 for q in data[b] if q["convexity"] == kind) for kind in kinds]
        xs = [i + (k - 0.5) * width for i in range(len(kinds))]
        bars = ax.bar(xs, counts, width=width * 0.94, color=COLORS[b], label=b.capitalize())
        for x, c in zip(xs, counts):
            ax.text(x, c, f"{c}\n({100 * c / n:.1f}%)", ha="center", va="bottom", color=INK, fontsize=8.5)
    ax.set_xticks(range(len(kinds)), kinds)
    ax.set_ylim(0, max(len(data[b]) for b in BLOCKS) * 1.12)
    style_axes(ax, "Quadrilateral convexity", "", "Quadrilaterals")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    save(fig, "quadrilaterals_convexity.png")


def main():
    data = load("quadrilateral")
    col = lambda key: {b: [q[key] for q in data[b]] for b in BLOCKS}
    plot_hist(col("perimeter"), 0.1, "Perimeter (canvas side lengths)", "quadrilaterals",
              "Quadrilateral perimeters", "quadrilaterals_perimeter.png")
    plot_hist(col("area"), 0.02, "Area (fraction of canvas area)", "quadrilaterals",
              "Quadrilateral areas", "quadrilaterals_area.png", cutoff=MIN_AREA_FRAC)
    sides = ["dir_1", "dir_2", "dir_3", "dir_4"]
    sides_dirs = {b: [q[k] for q in data[b] for k in sides] for b in BLOCKS}
    plot_direction_lines(sides_dirs, "sides", "Quadrilateral side directions (all 4 sides of every quadrilateral)", "quadrilaterals_directions.png")
    plot_direction_hist(sides_dirs, "sides", "Quadrilateral side directions (all 4 sides of every quadrilateral)", "quadrilaterals_directions_hist.png")
    plot_parallel(data)
    plot_convexity(data)


if __name__ == "__main__":
    main()
