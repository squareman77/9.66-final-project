"""Combine the per-piece RESULT lines written by slurm_job.sh into tables.

Run:  python3 analysis/webppl/combine.py
For each shape x tolerance x block: the held-out log-likelihood of every model (sum over the
10 folds; quads relative to the uniform model, triangles absolute and relative), the fit on
all data, and the knobs fitted on all data. Lists any missing pieces.
"""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = ["uniform", "teacher, no prototype", "teacher+prior, no proto", "prototype", "teacher", "teacher+learner prior"]
pieces = {}
for path in glob.glob(os.path.join(HERE, "results", "*_tol*_*_*.txt")):
    m = re.match(r"(\w+)_tol(\d)_(draw|teach)_(all|\d)\.txt$", os.path.basename(path))
    if not m:
        continue
    res = [l[7:] for l in open(path) if l.startswith("RESULT ")]
    pieces[m.groups()] = json.loads(res[-1]) if res else None
# pieces split by teacher model (slurm_rerun.sh): <shape>_tol<T>_<block>_<piece>_<model>.txt.
# A piece counts only when all four models are back; whole pieces take precedence.
split = {}
for path in glob.glob(os.path.join(HERE, "results", "*_tol*_*_*_*.txt")):
    m = re.match(r"(\w+)_tol(\d)_(draw|teach)_(all|\d)_(ap|tp|plp|lp)\.txt$", os.path.basename(path))
    res = [l[7:] for l in open(path) if l.startswith("RESULT ")] if m else []
    if res:
        split.setdefault(m.groups()[:4], {})[m.group(5)] = json.loads(res[-1])
for key, parts in split.items():
    if pieces.get(key) is None and len(parts) == 4:
        merged = {"scores": {}, "params": {}}
        for r in parts.values():
            merged["scores"].update(r["scores"])
            merged["params"].update(r["params"])
        pieces[key] = merged
for shape in ["triangles", "rectangles", "quadrilaterals"]:
    for tol in ["3", "5"]:
        for block in ["draw", "teach"]:
            got = {f: pieces.get((shape, tol, block, f)) for f in ["all"] + [str(k) for k in range(10)]}
            missing = [f for f, r in got.items() if r is None]
            print(f"\n=== {shape}, {tol} deg, {block}" + (f"   MISSING/UNFINISHED: {missing}" if missing else ""))
            folds = [got[str(k)] for k in range(10) if got[str(k)]]
            held = {mo: sum(r["scores"][mo] for r in folds) for mo in MODELS} if folds else None
            full = got["all"]["scores"] if got["all"] else None
            print(f"  {'model':26}{'fit to all data':>16}{'held-out (' + str(len(folds)) + ' folds)':>22}{'held-out vs uniform':>22}")
            for mo in MODELS:
                f = f"{full[mo] - (0 if full is None else 0):16.1f}" if full else f"{'-':>16}"
                h = f"{held[mo]:22.1f}{held[mo] - held['uniform']:22.1f}" if held else f"{'-':>22}{'-':>22}"
                print(f"  {mo:26}{f}{h}")
            if got["all"]:
                for key in ["proto", "ap", "tp", "plp", "lp"]:
                    k = got["all"]["params"][key]
                    knobs = ", ".join(f"{n}={k[n]:.3g}" for n in ["bs", "bo", "ba", "bp", "ls", "alpha", "eps", "w"] if n in k)
                    print(f"    {key:5} {knobs}")
