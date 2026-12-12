"""Combine the RESULT lines written by slurm_job.sh into tables.

Run:  python3 analysis/webppl/combine.py
For each task x block (5 deg tolerance): log-likelihood relative to the uniform model, on all
data and held out (summed over the 10 folds), plus the parameters fitted on all data. A model's
held-out score is shown only when all 10 folds are back; missing pieces are listed.
The pure teacher models' true score is -infinity for every task (see shared/shared.wppl).
"""
import glob, json, math, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = {"uniform": "Uniform", "habit": "Habit", "teacher": "Teacher", "teacherHabit": "Teacher with habit",
          "mixTeacher": "Mix: teacher, habit", "mixTeacherHabit": "Mix: teacher with habit, habit"}
PARAMS = ["betaShape", "betaAngle", "betaProp", "logRStar", "betaOrient", "w", "gNorm"]
# The final runs (Dec 2026) were made before the code was renamed; read their names too.
OLD_NAMES = {"teacher, no habit": "teacher", "habit + teacher": "teacherHabit", "mix: teacher no habit": "mixTeacher",
             "mix: habit + teacher": "mixTeacherHabit", "proto": "habit", "tn": "teacher", "th": "teacherHabit",
             "mn": "mixTeacher", "mh": "mixTeacherHabit", "bs": "betaShape", "ba": "betaAngle", "bp": "betaProp",
             "ls": "logRStar", "bo": "betaOrient"}
FOLDS = [str(k) for k in range(10)]


def renamed(d):
    return {OLD_NAMES.get(k, k): v for k, v in d.items()}


scores, params = {}, {}
for path in sorted(glob.glob(os.path.join(HERE, "results", "*_tol5_*.txt"))):
    m = re.match(r"(\w+)_tol5_(draw|teach)_(all|\d)(?:_\w+)?\.txt$", os.path.basename(path))
    res = [l[7:] for l in open(path) if l.startswith("RESULT ")] if m else []
    if res:
        r = json.loads(res[-1])
        scores.setdefault(m.groups(), {}).update(renamed(r["scores"]))
        params.setdefault(m.groups(), {}).update({k: renamed(v) for k, v in renamed(r["params"]).items()})

for shape in ["triangles", "rectangles", "quadrilaterals"]:
    for block in ["draw", "teach"]:
        print(f"\n=== {shape}, {block}")
        print(f"  {'model':32}{'all data':>12}{'held-out':>12}")
        for model, label in MODELS.items():
            rel = {}  # score relative to uniform, per piece; null = -infinity (an impossible set)
            for f in ["all"] + FOLDS:
                s = scores.get((shape, block, f), {})
                if model in s:
                    rel[f] = -math.inf if s[model] is None else s[model] - s["uniform"]
            missing = [f for f in ["all"] + FOLDS if f not in rel]
            full = f"{rel['all']:12.1f}" if "all" in rel else f"{'-':>12}"
            held = f"{sum(rel[f] for f in FOLDS):12.1f}" if all(f in rel for f in FOLDS) else f"{'-':>12}"
            k = params.get((shape, block, "all"), {}).get(model, {})
            fitted = ", ".join(f"{n}={k[n]:.3g}" for n in PARAMS if n in k)
            print(f"  {label:32}{full}{held}   {fitted}" + (f"   MISSING {missing}" if missing else ""))
