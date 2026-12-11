"""
Plots of participants' rectangles, Draw vs. Teach. Reads data/rectangles.csv.
Drawn rectangles are deliberately imperfect (4 free clicks), so every measure
below is computed from the general quadrilateral, with no cutoffs.

1. analysis/figures/rectangles_perimeter.png
   Distribution of perimeters, in canvas side lengths (comparable across the
   480px Draw canvas and the 250px Teach canvases).

2. analysis/figures/rectangles_area.png
   Distribution of areas, as a fraction of the canvas area. The hatched band
   marks what the experiment did not allow (area < 0.02 had to be redrawn).

3. analysis/figures/rectangles_directions.png
   Side directions, pooling all 4 sides of every rectangle: each side drawn as a line
   through the center of a circle (darker = more sides), plus a histogram
   (rectangles_directions_hist.png).

4. analysis/figures/rectangles_aspect.png
   Aspect ratio = (mean length of the longer pair of opposite sides) /
   (mean length of the shorter pair). 1 = square. Log x axis, because ratios
   are multiplicative (1->2 is the same step as 2->4); counts are linear.

5. analysis/figures/rectangles_angle_deviation.png
   How far from a true rectangle: the largest |angle - 90| over the 4 corners.
   0 = all four corners exactly 90. Values >= 30 share the last bin (these
   include the few concave shapes, whose largest angle is over 180).

6. analysis/figures/rectangles_tilt.png
   Tilt of the rectangle relative to the screen, 0-45 degrees: 0 = sides
   horizontal/vertical, 45 = a diamond. The rectangle's orientation is the
   average of its 4 side directions, each taken modulo 90 (sides of a rectangle
   are 90 apart), averaged as angles on a 90-degree circle. Tilts of +x and -x
   are folded together. The count axis is cut at 60 so the tilted tail is
   visible; the tall upright bars have their counts printed.

Run:  python3 analysis/plot_rectangles.py
"""
import math

from plot_common import BLOCKS, MIN_AREA_FRAC, load, plot_direction_hist, plot_direction_lines, plot_hist


def aspect_ratio(q):
    a = (q["side_1"] + q["side_3"]) / 2
    b = (q["side_2"] + q["side_4"]) / 2
    return max(a, b) / min(a, b)


def angle_deviation(q):
    return max(abs(q[f"angle_{i}"] - 90) for i in range(1, 5))


def tilt(q):
    # sides are 90 apart, so each direction mod 90 estimates the orientation;
    # average them as angles on a 90-degree circle (multiply by 4 -> full circle)
    x = sum(math.cos(math.radians(4 * q[f"dir_{i}"])) for i in range(1, 5))
    y = sum(math.sin(math.radians(4 * q[f"dir_{i}"])) for i in range(1, 5))
    theta = (math.degrees(math.atan2(y, x)) / 4) % 90
    return min(theta, 90 - theta)


def main():
    data = load("rectangle")
    col = lambda f: {b: [f(q) for q in data[b]] for b in BLOCKS}
    plot_hist(col(lambda q: q["perimeter"]), 0.1, "Perimeter (canvas side lengths)", "rectangles",
              "Rectangle perimeters", "rectangles_perimeter.png")
    plot_hist(col(lambda q: q["area"]), 0.02, "Area (fraction of canvas area)", "rectangles",
              "Rectangle areas", "rectangles_area.png", cutoff=MIN_AREA_FRAC)
    sides = ["dir_1", "dir_2", "dir_3", "dir_4"]
    sides_dirs = {b: [q[k] for q in data[b] for k in sides] for b in BLOCKS}
    plot_direction_lines(sides_dirs, "sides", "Rectangle side directions (all 4 sides of every rectangle)", "rectangles_directions.png")
    plot_direction_hist(sides_dirs, "sides", "Rectangle side directions (all 4 sides of every rectangle)", "rectangles_directions_hist.png",
                        y_max=300)
    plot_hist(col(aspect_ratio), 1.1, "Aspect ratio (long side / short side; 1 = square)", "rectangles",
              "Rectangle aspect ratios", "rectangles_aspect.png", lo=1.0, log_x=True)
    plot_hist(col(angle_deviation), 1, "Largest |corner angle − 90°|  (0 = perfect rectangle)", "rectangles",
              "How far rectangles are from having four right angles", "rectangles_angle_deviation.png",
              overflow_at=30, unit="°")
    plot_hist(col(tilt), 1, "Tilt relative to the screen  (0° = upright, 45° = diamond)", "rectangles",
              "Rectangle tilt", "rectangles_tilt.png", y_max=60, unit="°")


if __name__ == "__main__":
    main()
