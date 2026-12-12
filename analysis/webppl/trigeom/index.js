// Numerical integration for triangles, used by triangles.wppl. Plain JS so that the
// habit's normalizer can be recomputed quickly for any (continuous) parameter value
// during gradient ascent; the models themselves are in triangles.wppl.
//
// SHAPE: sorted angles (small <= mid <= large) live in a sector of the angle simplex,
// parametrized by (small, large) with mid = 180 - small - large; its area is 2700 deg^2.
// Integrals = area x mean over a fine grid of cell centers (step 0.25 deg).
// ROTATION: the flat-side pull exp(-beta * o), o = distance (deg) from the current rotation
// to the nearest rotation that makes a side horizontal; integrals over rotation are exact
// sums over the gaps between those rotations (same formulas as quadgeom).

var GRID = null;  // {d: Float64Array, atom: Int32Array}

function distEq(s, m, l) { return Math.sqrt((s - 60) * (s - 60) + (m - 60) * (m - 60) + (l - 60) * (l - 60)); }
// atoms: 0 equilateral, 1 acute-isosceles, 2 acute-scalene, 3 right-isosceles, 4 right-scalene,
// 5 obtuse-isosceles, 6 obtuse-scalene
var TOL = null;  // degrees, set by init
function atomOf(s, m, l, tol) {
  if (s >= 60 - tol && l <= 60 + tol) { return 0; }
  var iso = (m - s <= tol) || (l - m <= tol);
  var kind = Math.abs(l - 90) <= tol ? 1 : (l > 90 + tol ? 2 : 0);
  return 1 + 2 * kind + (iso ? 0 : 1);
}
function init(tol) {
  TOL = tol;
  var H = 0.25, d = [], atom = [];
  for (var i = 0; i < 60 / H; i++) {
    var s = (i + 0.5) * H;
    for (var j = 0; j < 120 / H; j++) {
      var l = 60 + (j + 0.5) * H, m = 180 - s - l;
      if (m >= s && l >= m) { d.push(distEq(s, m, l)); atom.push(atomOf(s, m, l, tol)); }
    }
  }
  GRID = {d: Float64Array.from(d), atom: Int32Array.from(atom)};
  return GRID.d.length;
}
// shape pull exp(-beta * d): log normalizer (deg^2 units) and log probability of each atom
var cache = {};
function shapeTables(beta) {
  if (cache[beta]) { return cache[beta]; }
  var n = GRID.d.length, total = 0, per = [0, 0, 0, 0, 0, 0, 0];
  for (var i = 0; i < n; i++) { var w = Math.exp(-beta * GRID.d[i]); total += w; per[GRID.atom[i]] += w; }
  var out = {logZ: Math.log(2700 * total / n), logQ: per.map(function (x) { return Math.log(x / total); })};
  cache[beta] = out;
  return out;
}

function rotationGaps(dirs) {
  var h = dirs.map(function (d) { return ((-d % 180) + 180) % 180; }).sort(function (x, y) { return x - y; });
  return h.map(function (x, i) { return i < h.length - 1 ? h[i + 1] - x : h[0] + 180 - x; });
}
function gapMass(g, beta) { return beta === 0 ? g : 2 * (1 - Math.exp(-beta * g / 2)) / beta; }
// sum over shapes of log(integral over rotation of exp(-beta * o)); gapsList = one gap list per shape
function sumRotLogZ(gapsList, beta) {
  var s = 0;
  for (var i = 0; i < gapsList.length; i++) {
    var z = 0, g = gapsList[i];
    for (var j = 0; j < g.length; j++) { z += gapMass(g[j], beta); }
    s += Math.log(z);
  }
  return s;
}

function devFromHorizontal(d) { var y = ((d % 180) + 180) % 180; return Math.min(y, 180 - y); }
// features of a drawn triangle: sorted angles and the directions of the sides opposite them
function features(angles, dirs) {
  return {d: distEq(angles[0], angles[1], angles[2]), o: Math.min.apply(null, dirs.map(devFromHorizontal)),
          gaps: rotationGaps(dirs), atom: atomOf(angles[0], angles[1], angles[2], TOL)};
}

module.exports = {init: init, features: features, shapeTables: shapeTables, sumRotLogZ: sumRotLogZ};
