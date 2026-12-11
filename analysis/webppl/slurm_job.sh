#!/bin/bash
# SLURM job array: every model fit, split into short pieces.
#   3 shapes x 2 tolerances (3, 5 deg) x 2 blocks (draw, teach) x 11 pieces
#   (piece 0 = the fit on all data, pieces 1-10 = cross-validation folds 0-9)  = 132 tasks
# Submit from the repo root:   sbatch analysis/webppl/slurm_job.sh
# Output: analysis/webppl/results/<shape>_tol<T>_<block>_<piece>.txt; then on any machine
#   python3 analysis/webppl/combine.py      (builds the tables from the RESULT lines)
#SBATCH --job-name=shapes
#SBATCH --array=0-131
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --partition=mit_normal
#SBATCH --time=05:00:00
#SBATCH --output=analysis/webppl/results/slurm_%A_%a.log

source ~/.nvm/nvm.sh && nvm use 18 >/dev/null
export PATH=~/.npm-global/bin:$PATH

SHAPES=(triangles rectangles quadrilaterals)
i=$SLURM_ARRAY_TASK_ID
P=$((i % 11)); i=$((i / 11))
B=$([ $((i % 2)) -eq 0 ] && echo draw || echo teach); i=$((i / 2))
T=$([ $((i % 2)) -eq 0 ] && echo 3 || echo 5); i=$((i / 2))
S=${SHAPES[$i]}
F=$([ $P -eq 0 ] && echo all || echo $((P - 1)))

cd analysis/webppl
OUT=results/${S}_tol${T}_${B}_${F}.txt
if [ "$S" = triangles ]; then
  FOLD=$F BLOCK=$B TOL=$T webppl triangles.wppl --require ./csvio --require ./trigeom --require ./pedagogy
else
  FOLD=$F BLOCK=$B TOL=$T SHAPE=$S webppl quads.wppl --require ./csvio --require ./quadgeom --require ./pedagogy
fi 2>&1 | grep -v "cache(f\|size of the cache" > $OUT
