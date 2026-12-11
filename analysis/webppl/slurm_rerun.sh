#!/bin/bash
# Reruns the 10 pieces that timed out in slurm_job.sh (quadrilaterals, 5 deg, teach block;
# fold 4 finished), with one job per teacher model:  10 pieces x 4 models = 40 tasks.
# Submit from the repo root:   sbatch analysis/webppl/slurm_rerun.sh
# Output: results/quadrilaterals_tol5_teach_<piece>_<model>.txt, merged by combine.py.
#SBATCH --job-name=shapes-rerun
#SBATCH --array=0-39
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --partition=mit_normal
#SBATCH --time=05:30:00
#SBATCH --output=analysis/webppl/results/slurm_%A_%a.log

source ~/.nvm/nvm.sh && nvm use 18 >/dev/null
export PATH=~/.npm-global/bin:$PATH

PIECES=(all 0 1 2 3 5 6 7 8 9)
MODELS=(ap tp plp lp)
F=${PIECES[$((SLURM_ARRAY_TASK_ID / 4))]}
M=${MODELS[$((SLURM_ARRAY_TASK_ID % 4))]}

cd analysis/webppl
MODEL=$M FOLD=$F BLOCK=teach TOL=5 SHAPE=quadrilaterals \
  webppl quads.wppl --require ./csvio --require ./quadgeom --require ./pedagogy 2>&1 \
  | grep -v "cache(f\|size of the cache" > results/quadrilaterals_tol5_teach_${F}_${M}.txt
