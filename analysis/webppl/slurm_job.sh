#!/bin/bash
# SLURM job array: every model fit, 3 shapes x 3 and 5 degree tolerance (6 tasks).
# Submit from the repo root:   sbatch analysis/webppl/slurm_job.sh
# Output: analysis/webppl/results/<shape>_tol<T>.txt (each ends with "done").
#SBATCH --job-name=shapes
#SBATCH --array=0-5
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=24:00:00
#SBATCH --output=analysis/webppl/results/slurm_%A_%a.log

# Node + WebPPL: a cluster module if there is one, else nvm; WebPPL installed with
#   npm config set prefix ~/.npm-global && npm install -g webppl
module load nodejs 2>/dev/null || { source ~/.nvm/nvm.sh && nvm use 18; }
export PATH=~/.npm-global/bin:$PATH

SHAPES=(triangles triangles rectangles rectangles quadrilaterals quadrilaterals)
TOLS=(3 5 3 5 3 5)
S=${SHAPES[$SLURM_ARRAY_TASK_ID]}
T=${TOLS[$SLURM_ARRAY_TASK_ID]}

cd analysis/webppl
if [ "$S" = triangles ]; then
  TOL=$T webppl triangles.wppl --require ./csvio --require ./trigeom
else
  TOL=$T SHAPE=$S webppl quads.wppl --require ./csvio --require ./quadgeom
fi 2>&1 | grep -v "cache(f\|size of the cache" > results/${S}_tol$T.txt
