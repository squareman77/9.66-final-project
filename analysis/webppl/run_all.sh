#!/bin/bash
# Run every model fit: triangles, rectangles and quadrilaterals, each at 3 and 5 degree
# tolerance (6 runs, in parallel). Output goes to analysis/webppl/results/<shape>_tol<T>.txt.
#
# Needs Node.js and WebPPL:   npm install -g webppl
# Run from anywhere:          bash analysis/webppl/run_all.sh
# Each run takes from a few minutes to a couple of hours; check progress with
#   tail analysis/webppl/results/*.txt
cd "$(dirname "$0")"
mkdir -p results
for T in 3 5; do
  TOL=$T webppl triangles.wppl --require ./csvio --require ./trigeom 2>&1 | grep -v "cache(f\|size of the cache" \
    > results/triangles_tol$T.txt &
  for S in rectangles quadrilaterals; do
    TOL=$T SHAPE=$S webppl quads.wppl --require ./csvio --require ./quadgeom 2>&1 | grep -v "cache(f\|size of the cache" \
      > results/${S}_tol$T.txt &
  done
done
wait
echo "all runs finished; results in $(pwd)/results"
