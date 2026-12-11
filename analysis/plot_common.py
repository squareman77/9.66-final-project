"""
Shared pieces for plot_triangles.py, plot_rectangles.py and plot_quadrilaterals.py:
style, data loading, and the Draw-vs-Teach plots used for every shape (histograms,
side-direction line plots and side-direction histograms).
"""
import csv, pathlib, statistics
import matplotlib
import matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
FIG_DIR = ROOT / "analysis" / "figures"

BLOCKS = ["draw", "teach"]
COLORS = {"draw": "#257de0", "teach": "#f47230"}
INK, MUTED, REF, GRID = "#191919", "#666666", "#8a8a8a", "#e6e6e6"

MIN_AREA_FRAC = 0.02  # index.html rejected shapes smaller than this (fraction of canvas area)


def load(shape):
    """Rows of data/<shape>s.csv grouped by block. Numbers become floats; blanks become None."""
    out = {b: [] for b in BLOCKS}
    for r in csv.DictReader(open(DATA_DIR / f"{shape}s.csv")):
        row = {}
        for k, v in r.items():
            if v == "":
                row[k] = None
            else:
                try:
                    row[k] = float(v)
                except ValueError:
                    row[k] = v
        out[r["block"]].append(row)
    return out


def style_axes(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", color=INK, fontsize=12)
    ax.set_xlabel(xlabel, color=INK)
    ax.set_ylabel(ylabel, color=INK)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(REF)
    ax.tick_params(colors=MUTED)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def save(fig, filename):
    FIG_DIR.mkdir(exist_ok=True)
    out = FIG_DIR / filename
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print(f"wrote {out}")


def plot_hist(values, bin_width, xlabel, noun, title, filename, cutoff=None,
              lo=0.0, overflow_at=None, log_x=False, y_max=None, unit=""):
    """Draw vs. Teach histograms of one measure, with dashed median lines.

    values:      {"draw": [...], "teach": [...]}
    cutoff:      shade [0, cutoff) as the region the experiment did not allow.
    lo:          left edge of the first bin.
    overflow_at: values >= this go into one last bin, labeled ">= overflow_at".
    log_x:       geometric bins; bin_width is then the ratio between bin edges.
    y_max:       cut the (linear) count axis at this height so a thin tail stays
                 visible next to a big spike; the counts of bars taller than
                 y_max are listed in a note under the legend.
    Medians are always computed from the raw values.
    """
    fig, ax = plt.subplots(figsize=(9, 4.5))
    top = overflow_at if overflow_at is not None else max(v for b in BLOCKS for v in values[b])
    bins = [lo]
    while bins[-1] <= top:
        bins.append(bins[-1] * bin_width if log_x else lo + len(bins) * bin_width)
    if overflow_at is not None:
        bins = [e for e in bins if e <= overflow_at]
        if bins[-1] < overflow_at:
            bins.append(overflow_at)
        bins.append(overflow_at * bin_width if log_x else overflow_at + bin_width)
        clip = lambda v: min(v, (bins[-2] + bins[-1]) / 2)
    else:
        clip = lambda v: v
    tall = []  # (bin center, count, block) for bars cut off by y_max
    for b in BLOCKS:
        med = statistics.median(values[b])
        counts, _, _ = ax.hist([clip(v) for v in values[b]], bins=bins, histtype="step", lw=1.6, color=COLORS[b],
                label=f"{b.capitalize()}  (median {med:.3g}{unit})")
        ax.axvline(med, color=COLORS[b], lw=1, ls=(0, (4, 3)))
        if y_max is not None:
            tall += [(i, int(c), b) for i, c in enumerate(counts) if c > y_max]
    if cutoff is not None:
        # shaded so the cutoff can't be mistaken for a median line
        ax.axvspan(0, cutoff, facecolor="#d9d9d9", edgecolor=REF, hatch="///", lw=0,
                   label=f"Not allowed: area < {cutoff:g} (experiment made people redraw)")
        ax.axvline(cutoff, color=INK, lw=2)
    if log_x:
        ax.set_xscale("log")
        ticks = [t for t in [1, 1.5, 2, 3, 4, 5, 7, 10, 15, 20, 30] if bins[0] <= t <= bins[-1]]
        ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
        ax.minorticks_off()
    if y_max is not None:
        ax.set_ylim(0, y_max)
        lines = [f"Bars cut off at {y_max:g}:"]
        for i in sorted({i for i, _, _ in tall}):
            per = ", ".join(f"{b.capitalize()} {c}" for j, c, b in tall if j == i)
            lines.append(f"  {bins[i]:g}–{bins[i + 1]:g}{unit}:  {per}")
        if tall:
            ax.text(0.985, 0.70, "\n".join(lines), transform=ax.transAxes, ha="right", va="top",
                    color=MUTED, fontsize=8.5, linespacing=1.4)
    ax.set_xlim(bins[0], bins[-1])
    if overflow_at is not None:
        ticks = [t for t in ax.get_xticks() if bins[0] <= t < overflow_at]
        ax.set_xticks(ticks + [(bins[-2] + bins[-1]) / 2],
                      [f"{t:g}{unit}" for t in ticks] + [f"≥{overflow_at:g}{unit}"])
    width = f"bins ×{bin_width:g}" if log_x else f"bin width {bin_width:g}{unit}"
    style_axes(ax, title, xlabel, f"{noun.capitalize()} per bin ({width})")
    ax.legend(frameon=False)
    fig.tight_layout()
    save(fig, filename)


def plot_direction_hist(dirs, noun, title, filename, bin_width=5, y_max=None):
    """Histogram of side directions (0-180 degrees, 0 = horizontal), Draw vs. Teach overlaid.

    A side's direction wraps around: 179 degrees is next to 0 (both nearly horizontal).
    Bins are centered on 0, 5, 10, ... and a direction within half a bin of 180 is
    counted in the 0 bin, so nearly horizontal sides are not split between the two ends.
    y_max cuts the count axis so the smaller bars stay readable; cut bars are listed.
    """
    half = bin_width / 2
    n_bins = int(180 / bin_width)
    centers = [i * bin_width for i in range(n_bins)]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    tall = []
    for b in BLOCKS:
        counts = [0] * n_bins
        for d in dirs[b]:
            counts[int(((d + half) % 180) // bin_width)] += 1
        edges = [c - half for c in centers] + [centers[-1] + half]
        ax.stairs(counts, edges, color=COLORS[b], lw=1.6, label=f"{b.capitalize()}  ({len(dirs[b])} {noun})")
        if y_max is not None:
            tall += [(c, n, b) for c, n in zip(centers, counts) if n > y_max]
    if y_max is not None:
        ax.set_ylim(0, y_max)
        if tall:
            lines = [f"Bars cut off at {y_max:g}:"]
            for c in sorted({c for c, _, _ in tall}):
                lines.append(f"  {c:g}°:  " + ", ".join(f"{b.capitalize()} {n}" for cc, n, b in tall if cc == c))
            ax.text(0.985, 0.70, "\n".join(lines), transform=ax.transAxes, ha="right", va="top",
                    color=MUTED, fontsize=8.5, linespacing=1.4)
    ax.set_xlim(-half, 180 - half)
    ax.set_xticks([0, 45, 90, 135], ["0° horizontal", "45°", "90° vertical", "135°"])
    style_axes(ax, title, "Side direction on screen (degrees; 180° is the same as 0°)",
               f"{noun.capitalize()} per {bin_width:g}° bin")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    save(fig, filename)


def plot_direction_lines(dirs, noun, title, filename, alpha=0.04):
    """Side directions drawn as lines: each side becomes one line through the center of a
    circle, at the side's direction on screen. Overlapping lines add up, so directions
    many sides share come out darker (if directions were uniform the disc would be evenly
    shaded, apart from the center where every line crosses). Draw and Teach side by side."""
    import math
    from matplotlib.collections import LineCollection
    fig, axes = plt.subplots(1, 2, figsize=(11, 6))
    for ax, b in zip(axes, BLOCKS):
        segs = []
        for d in dirs[b]:
            c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
            segs.append([(-c, -s), (c, s)])
        ax.add_collection(LineCollection(segs, colors=COLORS[b], alpha=alpha, linewidths=0.6))
        ax.add_patch(plt.Circle((0, 0), 1, fill=False, edgecolor=REF, lw=1))
        for ang, lab, ha, va in [(0, "0° horizontal", "left", "center"), (90, "90° vertical", "center", "bottom"),
                                 (45, "45°", "left", "bottom"), (135, "135°", "right", "bottom")]:
            x, y = 1.06 * math.cos(math.radians(ang)), 1.06 * math.sin(math.radians(ang))
            ax.text(x, y, lab, ha=ha, va=va, color=MUTED, fontsize=9)
        ax.set_title(f"{b.capitalize()}  ({len(dirs[b])} {noun})", loc="left", color=INK, fontsize=11)
        ax.set_aspect("equal"); ax.axis("off")
        ax.set_xlim(-1.35, 1.35); ax.set_ylim(-1.15, 1.2)
    fig.suptitle(title, x=0.02, ha="left", color=INK, fontsize=13)
    fig.text(0.5, 0.03, f"Each line is one side, drawn through the center at its direction on screen. "
             "Darker = more sides in that direction.", ha="center", color=MUTED, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    save(fig, filename)
