#!/bin/bash
# SLURM job array: every model fit at 5 deg tolerance, split into short pieces.
#   triangles:                    2 blocks x 11 pieces                     =  22 tasks (0-21)
#   rectangles, quadrilaterals:   2 shapes x 2 blocks x 11 pieces x 4 teacher models = 176 (22-197)
#   (pieces: all = the fit on all data; 0-9 = cross-validation folds)
# Submit from the repo root:   sbatch analysis/webppl/slurm_job.sh
# Output: analysis/webppl/results/<shape>_tol5_<block>_<piece>[_<model>].txt; then
#   python3 analysis/webppl/combine.py      (builds the tables from the RESULT lines)
#SBATCH --job-name=shapes
#SBATCH --array=0-197
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --partition=mit_normal
#SBATCH --time=05:30:00
#SBATCH --output=analysis/webppl/results/slurm_%A_%a.log

source ~/.nvm/nvm.sh && nvm use 18 >/dev/null
export PATH=~/.npm-global/bin:$PATH
set -o pipefail   # so a WebPPL crash shows up as FAILED

PIECES=(all 0 1 2 3 4 5 6 7 8 9)
BLOCKS=(draw teach)
MODELS=(teacher teacherHabit mixTeacher mixTeacherHabit)
SHAPES=(rectangles quadrilaterals)
i=$SLURM_ARRAY_TASK_ID
export TOL=5

cd analysis/webppl
if [ $i -lt 22 ]; then
  export FOLD=${PIECES[$((i % 11))]} BLOCK=${BLOCKS[$((i / 11))]}
  webppl triangles.wppl --require ./csvio --require ./trigeom --require ./pedagogy --require ./shared 2>&1 \
    | grep -v "cache(f\|size of the cache" > results/triangles_tol5_${BLOCK}_${FOLD}.txt
else
  i=$((i - 22))
  export MODEL=${MODELS[$((i % 4))]}; i=$((i / 4))
  export FOLD=${PIECES[$((i % 11))]}; i=$((i / 11))
  export BLOCK=${BLOCKS[$((i % 2))]} SHAPE=${SHAPES[$((i / 2))]}
  webppl quads.wppl --require ./csvio --require ./quadgeom --require ./pedagogy --require ./shared 2>&1 \
    | grep -v "cache(f\|size of the cache" > results/${SHAPE}_tol5_${BLOCK}_${FOLD}_${MODEL}.txt
fi
