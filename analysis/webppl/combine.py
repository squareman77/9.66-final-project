"""Combine the RESULT lines written by slurm_job.sh into tables.

Run:  python3 analysis/webppl/combine.py
For each shape x block (5 deg tolerance): log-likelihood relative to the uniform model, on all
data and held out (summed over the 10 folds), plus the knobs fitted on all data. A model's
held-out score is shown only when all 10 folds are back; missing pieces are listed.
"""
import glob, json, math, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = {"uniform": None, "habit": "proto", "teacher, no habit": "tn", "habit + teacher": "th",
          "mix: teacher no habit": "mn", "mix: habit + teacher": "mh"}
FOLDS = [str(k) for k in range(10)]
scores, params = {}, {}
for path in sorted(glob.glob(os.path.join(HERE, "results", "*_tol5_*.txt"))):
    m = re.match(r"(\w+)_tol5_(draw|teach)_(all|\d)(?:_(tn|th|mn|mh))?\.txt$", os.path.basename(path))
    res = [l[7:] for l in open(path) if l.startswith("RESULT ")] if m else []
    if res:
        r = json.loads(res[-1])
        scores.setdefault(m.groups()[:3], {}).update(r["scores"])
        params.setdefault(m.groups()[:3], {}).update(r["params"])
for shape in ["triangles", "rectangles", "quadrilaterals"]:
    for block in ["draw", "teach"]:
        print(f"\n=== {shape}, {block}")
        print(f"  {'model':24}{'all data':>12}{'held-out':>12}")
        get = lambda f, mo: scores.get((shape, block, f), {}).get(mo)
        for mo, key in MODELS.items():
            has = lambda f: mo in scores.get((shape, block, f), {})
            # a score of null = -Infinity: some set is impossible under the model
            rel = {f: (-math.inf if get(f, mo) is None else get(f, mo) - get(f, "uniform")) for f in ["all"] + FOLDS if has(f)}
            missing = [f for f in ["all"] + FOLDS if f not in rel]
            full = f"{rel['all']:12.1f}" if "all" in rel else f"{'-':>12}"
            held = f"{sum(rel[f] for f in FOLDS):12.1f}" if all(f in rel for f in FOLDS) else f"{'-':>12}"
            k = params.get((shape, block, "all"), {}).get(key)
            knobs = ", ".join(f"{n}={k[n]:.3g}" for n in ["bs", "ba", "bp", "ls", "bo", "w", "gNorm"] if n in k) if k else ""
            print(f"  {mo:24}{full}{held}   {knobs}" + (f"   MISSING {missing}" if missing else ""))
