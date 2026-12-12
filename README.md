# Drawing vs. teaching shapes (9.66 final project)

Does being asked to *teach* a shape change the examples people draw? Each participant drew 4
triangles, 4 rectangles and 4 quadrilaterals (the **draw** block), then one set of 4 of each
shape to teach it (the **teach** block). 253 participants, after excluding 2 pilots.

## Layout
```
index.html, save_data.js      the experiment
data/drawings.csv             raw export, one row per drawing
data/{triangles,rectangles,quadrilaterals}.csv    geometry of each drawing (from preprocess.py)
analysis/preprocess.py        drawings.csv -> the three CSVs
analysis/plot_*.py            figures -> analysis/figures/
analysis/webppl/
  shared/shared.wppl          the six models, fitting and cross-validation
  triangles.wppl, quads.wppl  what is specific to triangles / to rectangles and quadrilaterals
  pedagogy/                   teacher-learner recursion (Shafto, Goodman & Griffiths 2014), in JS
  trigeom/, quadgeom/         features and normalizing constants of the habit, in JS
  csvio/                      reads CSVs and environment variables
  slurm_job.sh, combine.py    run everything on a SLURM cluster; build the results tables
  results/                    final results; results/old/ has superseded models
```

## Models
uniform, habit, teacher, teacher with habit, and two mixtures of a teacher with habit-only
drawers. They are defined at the top of `analysis/webppl/shared/shared.wppl`, including what
matches the paper and what we added.

## Running
Needs Python 3 with matplotlib, Node 18+, and WebPPL 0.9.15 (`npm install -g webppl`).
```bash
python3 analysis/preprocess.py
python3 analysis/plot_triangles.py          # also plot_rectangles.py, plot_quadrilaterals.py
python3 analysis/webppl/combine.py          # tables from the saved results

# quick test of one piece
cd analysis/webppl
MAX_ITER=3 BLOCK=teach FOLD=2 webppl triangles.wppl --require ./csvio --require ./trigeom --require ./pedagogy --require ./shared
MAX_ITER=3 BLOCK=teach FOLD=2 SHAPE=rectangles MODEL=mixTeacher webppl quads.wppl --require ./csvio --require ./quadgeom --require ./pedagogy --require ./shared

# everything (198 jobs), from the repo root on the cluster
sbatch analysis/webppl/slurm_job.sh
```
The saved results were made before the code was reorganized, so their files use older model
names (`tn`, `th`, `mn`, `mh`); `combine.py` reads both.
