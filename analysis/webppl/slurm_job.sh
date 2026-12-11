#!/bin/bash
# SLURM job array: every model fit, 3 shapes x 3 and 5 degree tolerance x draw/teach
# block (12 tasks, each well under the 5-hour limit).
# Submit from the repo root:   sbatch analysis/webppl/slurm_job.sh
# Output: analysis/webppl/results/<shape>_tol<T>_<block>.txt (each ends with "done").
#SBATCH --job-name=shapes
#SBATCH --array=0-11
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=05:00:00
#SBATCH --output=analysis/webppl/results/slurm_%A_%a.log

# Node + WebPPL: installed with nvm, and  npm config set prefix ~/.npm-global && npm install -g webppl
source ~/.nvm/nvm.sh && nvm use 18 >/dev/null
export PATH=~/.npm-global/bin:$PATH

SHAPES=(triangles rectangles quadrilaterals)
i=$SLURM_ARRAY_TASK_ID
S=${SHAPES[$((i / 4))]}
T=$([ $(((i / 2) % 2)) -eq 0 ] && echo 3 || echo 5)
B=$([ $((i % 2)) -eq 0 ] && echo draw || echo teach)

cd analysis/webppl
if [ "$S" = triangles ]; then
  BLOCK=$B TOL=$T webppl triangles.wppl --require ./csvio --require ./trigeom
else
  BLOCK=$B TOL=$T SHAPE=$S webppl quads.wppl --require ./csvio --require ./quadgeom
fi 2>&1 | grep -v "cache(f\|size of the cache" > results/${S}_tol${T}_${B}.txt
