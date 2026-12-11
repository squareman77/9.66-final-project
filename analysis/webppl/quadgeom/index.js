// Geometry and numerical integration for 4-sided shapes, used by quads.wppl.
// Plain JS because it loops over ~400k sampled shapes; the models themselves are in WebPPL.
//
// SHAPE SPACE (shapes up to size, position, rotation and mirror flip)
//   Scale and rotate the shape so its longest side runs from A = (0,0) to B = (1,0) and the
//   corners A, B, C, D go counterclockwise. The other two corners C and D (4 numbers) then
//   fix the shape. The base ("uniform") measure is uniform over (C, D) in the region R where
//   the quad is simple (not self-intersecting), counterclockwise, and AB is its longest side.
//   (A mirror image is another point of R with the same features, so every model treats a
//   shape and its mirror image the same.)
//   ROTATION is separate: uniform over [0, 180) under the base measure.
//
// INTEGRATION
//   Integrals over R use importance sampling: a mixture of a uniform box around R and
//   Gaussian bumps along the parallelogram / rectangle families (where the small concepts
//   and most of people's shapes are), weighted by base density / proposal density.
//
// FEATURES of a shape (same code for drawn shapes and sampled ones)
//   a     distance of the 4 angles from (90, 90, 90, 90), degrees
//   logr  |log(average of sides 1,3 / average of sides 2,4)|, its proportion (0 = "square-ish")
//   bits  which shape concepts it belongs to (SHAPE_CONCEPTS), tolerance TOL degrees for
//         angles and parallel sides, SIDE_TOL for equal side lengths
//   gaps  the rotations (deg, out of 180) between rotations that make some side horizontal;
//         used for the flat-side pull and for "upright"
//   o     how far its flattest side is from horizontal, as drawn

var TOL = Number(process.env.TOL || 5);  // degrees (set with the TOL environment variable)
var SIDE_TOL = 1.05;  // two sides are "equal" if the longer is within 5% of the shorter
var SHAPE_CONCEPTS = ['quadrilateral', 'convex', 'concave', 'trapezoid', 'parallelogram',
                      'rectangle', 'rhombus', 'square', 'kite'];
var C_IDX = {};
SHAPE_CONCEPTS.forEach(function (c, i) { C_IDX[c] = i; });

// ---------- geometry ----------
function cross(o, a, b) { return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); }
function segmentsCross(p, q, r, s) {
  return cross(p, q, r) * cross(p, q, s) < 0 && cross(r, s, p) * cross(r, s, q) < 0;
}
function signedArea(v) {
  var s = 0;
  for (var i = 0; i < v.length; i++) { var j = (i + 1) % v.length; s += v[i][0] * v[j][1] - v[j][0] * v[i][1]; }
  return s / 2;
}
function dist(p, q) { return Math.hypot(q[0] - p[0], q[1] - p[1]); }
function direction(p, q) {  // degrees in [0, 180)
  var d = Math.atan2(q[1] - p[1], q[0] - p[0]) * 180 / Math.PI;
  return ((d % 180) + 180) % 180;
}
function interiorAnglesCCW(v) {  // same as preprocess.py
  var out = [];
  for (var i = 0; i < 4; i++) {
    var a = v[(i + 3) % 4], b = v[i], c = v[(i + 1) % 4];
    var turn = Math.atan2(cross(a, b, c), (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]));
    out.push(180 - turn * 180 / Math.PI);
  }
  return out;
}
function devFromHorizontal(d) { var y = ((d % 180) + 180) % 180; return Math.min(y, 180 - y); }
function lineGap(d1, d2) { var x = Math.abs(d1 - d2) % 180; return Math.min(x, 180 - x); }
function eq(x, y) { return Math.max(x, y) <= SIDE_TOL * Math.min(x, y); }

// ---------- features ----------
function shapeBits(angles, sides, dirs) {
  var p1 = lineGap(dirs[0], dirs[2]) <= TOL, p2 = lineGap(dirs[1], dirs[3]) <= TOL;
  var convex = Math.max.apply(null, angles) < 180;
  var right = angles.every(function (x) { return Math.abs(x - 90) <= TOL; });
  var allEq = Math.max.apply(null, sides) <= SIDE_TOL * Math.min.apply(null, sides);
  var para = p1 && p2;
  var m = {
    quadrilateral: true, convex: convex, concave: !convex,
    trapezoid: p1 || p2, parallelogram: para,
    rectangle: para && right, rhombus: para && allEq, square: para && right && allEq,
    kite: (eq(sides[0], sides[1]) && eq(sides[2], sides[3])) || (eq(sides[1], sides[2]) && eq(sides[3], sides[0]))
  };
  var bits = 0;
  SHAPE_CONCEPTS.forEach(function (c, i) { if (m[c]) { bits |= (1 << i); } });
  return bits;
}
function rotationGaps(dirs) {
  // rotation phi makes side i horizontal when dirs[i] + phi = 0 (mod 180)
  var h = dirs.map(function (d) { return ((-d % 180) + 180) % 180; }).sort(function (x, y) { return x - y; });
  return h.map(function (x, i) { return i < 3 ? h[i + 1] - x : h[0] + 180 - x; });
}
function features(angles, sides, dirs) {
  var a = Math.sqrt(angles.reduce(function (s, x) { return s + (x - 90) * (x - 90); }, 0));
  var logr = Math.abs(Math.log((sides[0] + sides[2]) / (sides[1] + sides[3])));
  return {a: a, logr: logr, bits: shapeBits(angles, sides, dirs), gaps: rotationGaps(dirs),
          o: Math.min.apply(null, dirs.map(devFromHorizontal))};
}

// ---------- rotation: flat-side pull p(phi) ∝ exp(-beta * o(phi)), o = distance to nearest
// rotation that makes a side horizontal. Closed forms per gap g between such rotations. ----------
function gapMass(g, beta, upTo) {  // integral over one gap of exp(-beta * distance-to-gap-end), up to distance upTo
  var t = Math.min(upTo, g / 2);
  return beta === 0 ? 2 * t : 2 * (1 - Math.exp(-beta * t)) / beta;
}
// derivative of gapMass in beta
function gapMassD(g, beta, upTo) {
  var t = Math.min(upTo, g / 2);
  if (beta === 0) { return -t * t; }
  var e = Math.exp(-beta * t);
  return 2 * (beta * t * e - (1 - e)) / (beta * beta);
}
// sum over shapes of rotLogZ, and its derivative in beta; gapsList = one gap list per shape
function sumRotLogZ(gapsList, beta) {
  var s = 0, ds = 0;
  for (var i = 0; i < gapsList.length; i++) {
    var z = 0, dz = 0, g = gapsList[i];
    for (var j = 0; j < g.length; j++) { z += gapMass(g[j], beta, Infinity); dz += gapMassD(g[j], beta, Infinity); }
    s += Math.log(z / 180); ds += dz / z;
  }
  return {v: s, d: ds};
}
// sum of |x - l| over a list, and its derivative in l
function sumAbsDev(xs, l) {
  var s = 0, d = 0;
  for (var i = 0; i < xs.length; i++) { s += Math.abs(xs[i] - l); d += xs[i] > l ? -1 : (xs[i] < l ? 1 : 0); }
  return {v: s, d: d};
}
// ---------- base sample by importance sampling ----------
function mulberry32(seed) {
  return function () {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
function buildComponents() {
  var comps = [];
  // uniform box: C in [0,2]x[-1,1], D in [-1,1]x[-1,1] (contains R)
  comps.push({kind: 'box', w: 0.5});
  // Gaussian bumps along parallelograms C = B + h(cos t, sin t), D = A + h(cos t, sin t)
  var pg = [];
  for (var t = 3; t <= 177; t += 3) {
    for (var h = 0.08; h <= 1.0001; h += 0.04) {
      var ct = h * Math.cos(t * Math.PI / 180), st = h * Math.sin(t * Math.PI / 180);
      pg.push([1 + ct, st, ct, st]);
    }
  }
  comps.push({kind: 'gauss', w: 0.25, sigma: 0.025, centers: pg});
  // rectangles C = (1,h), D = (0,h): a narrow and a broad set of bumps
  var rf = [], rb = [];
  for (var h1 = 0.1; h1 <= 1.0001; h1 += 0.02) { rf.push([1, h1, 0, h1]); }
  for (var h2 = 0.1; h2 <= 1.0001; h2 += 0.05) { rb.push([1, h2, 0, h2]); }
  comps.push({kind: 'gauss', w: 0.125, sigma: 0.012, centers: rf});
  comps.push({kind: 'gauss', w: 0.125, sigma: 0.06, centers: rb});
  return comps;
}
function proposalDensity(x, comps) {
  var q = 0;
  comps.forEach(function (c) {
    if (c.kind === 'box') {
      if (x[0] >= 0 && x[0] <= 2 && x[1] >= -1 && x[1] <= 1 && x[2] >= -1 && x[2] <= 1 && x[3] >= -1 && x[3] <= 1) {
        q += c.w / 16;
      }
    } else {
      var s2 = 2 * c.sigma * c.sigma, norm = 1 / (Math.PI * s2 * Math.PI * s2), cut = 49 * s2 / 2, sum = 0;
      for (var i = 0; i < c.centers.length; i++) {
        var m = c.centers[i];
        var d0 = x[0] - m[0], d1 = x[1] - m[1], d2 = x[2] - m[2], d3 = x[3] - m[3];
        var r2 = d0 * d0 + d1 * d1 + d2 * d2 + d3 * d3;
        if (r2 < cut) { sum += Math.exp(-r2 / s2); }
      }
      q += c.w * norm * sum / c.centers.length;
    }
  });
  return q;
}
function drawProposal(rng, comps) {
  var u = rng(), acc = 0, c = comps[comps.length - 1];
  for (var i = 0; i < comps.length; i++) { acc += comps[i].w; if (u < acc) { c = comps[i]; break; } }
  if (c.kind === 'box') { return [2 * rng(), 2 * rng() - 1, 2 * rng() - 1, 2 * rng() - 1]; }
  var m = c.centers[Math.floor(rng() * c.centers.length)];
  return m.map(function (v) {
    var g = Math.sqrt(-2 * Math.log(1 - rng())) * Math.cos(2 * Math.PI * rng());
    return v + c.sigma * g;
  });
}
// the quad for a point of the shape space, or null if the point is outside R
function quadOf(x) {
  var v = [[0, 0], [1, 0], [x[0], x[1]], [x[2], x[3]]];
  if (segmentsCross(v[0], v[1], v[2], v[3]) || segmentsCross(v[1], v[2], v[3], v[0])) { return null; }
  if (signedArea(v) <= 0) { return null; }
  var L = [dist(v[0], v[1]), dist(v[1], v[2]), dist(v[2], v[3]), dist(v[3], v[0])];
  if (L[1] > 1 || L[2] > 1 || L[3] > 1) { return null; }
  var P = L[0] + L[1] + L[2] + L[3];
  return {angles: interiorAnglesCCW(v), sides: L.map(function (l) { return l / P; }),
          dirs: [0, 1, 2, 3].map(function (i) { return direction(v[i], v[(i + 1) % 4]); })};
}

var BASE = null;
function init(n, seed) {
  var rng = mulberry32(seed), comps = buildComponents();
  var a = [], logr = [], bits = [], gaps = [], w = [], nIn = 0, wsum = 0, w2sum = 0;
  for (var i = 0; i < n; i++) {
    var x = drawProposal(rng, comps), q = quadOf(x);
    if (q === null) { continue; }
    var f = features(q.angles, q.sides, q.dirs), wi = 1 / proposalDensity(x, comps);
    a.push(f.a); logr.push(f.logr); bits.push(f.bits); gaps.push(f.gaps); w.push(wi);
    nIn++; wsum += wi; w2sum += wi * wi;
  }
  BASE = {a: a, logr: logr, bits: bits, gaps: gaps, b: w.map(function (x) { return x / wsum; })};
  return {drawn: n, inside: nIn, volume: wsum / n, ess: wsum * wsum / w2sum};
}

// ---------- atoms: the student only sees which concepts a shape is in.
// atom key = shape-concept bits, plus "upright" for rectangles (the student also has the
// concepts "upright rectangle" and "upright square"). ----------
var RECT_BIT = 1 << C_IDX.rectangle;
function atomKey(bits, upright) { return bits * 2 + ((bits & RECT_BIT) && upright ? 1 : 0); }
function baseAtomKeys() {  // every atom with base mass, sorted
  var seen = {};
  BASE.bits.forEach(function (b) {
    seen[atomKey(b, false)] = true;
    if (b & RECT_BIT) { seen[atomKey(b, true)] = true; }
  });
  return Object.keys(seen).map(Number).sort(function (x, y) { return x - y; });
}

// habit = shape pull exp(-betaA * a - betaP * |logr - lstar|) x flat-side pull with betaO.
// Returns the log normalizer of the shape pull (relative to the base) and, for each atom
// key in `keys`, the log of the habit's probability of producing that atom, from one pass
// over the base sample; plus the exact derivatives of the log normalizer in (betaA, betaP,
// lstar), used for gradient ascent of the habit-only fit.
var tableCache = {}, tableCacheSize = 0;
function habitTables(betaA, betaP, lstar, betaO, keys) {
  var ck = [betaA, betaP, lstar, betaO].join(',');
  if (tableCache[ck]) { return tableCache[ck]; }
  if (tableCacheSize > 20000) { tableCache = {}; tableCacheSize = 0; }
  var idx = {};
  keys.forEach(function (k, i) { idx[k] = i; });
  var n = BASE.b.length, logw = new Float64Array(n), mx = -Infinity;
  for (var i = 0; i < n; i++) {
    logw[i] = Math.log(BASE.b[i]) - betaA * BASE.a[i] - betaP * Math.abs(BASE.logr[i] - lstar);
    if (logw[i] > mx) { mx = logw[i]; }
  }
  var K = keys.length, mass = new Float64Array(K), total = 0, dTot = [0, 0, 0];
  for (var j = 0; j < n; j++) {
    var wj = Math.exp(logw[j] - mx), bj = BASE.bits[j];
    var dev = BASE.logr[j] - lstar;
    var df = [-BASE.a[j], -Math.abs(dev), dev > 0 ? betaP : (dev < 0 ? -betaP : 0)];  // d f / d (betaA, betaP, lstar)
    total += wj;
    for (var c = 0; c < 3; c++) { dTot[c] += wj * df[c]; }
    if (bj & RECT_BIT) {
      // a rectangle is "upright" when its rotation puts a side within TOL of horizontal
      var g = BASE.gaps[j], z = 0, u = 0;
      for (var q = 0; q < g.length; q++) { z += gapMass(g[q], betaO, Infinity); u += gapMass(g[q], betaO, TOL); }
      var U = u / z;
      mass[idx[atomKey(bj, true)]] += wj * U; mass[idx[atomKey(bj, false)]] += wj * (1 - U);
    } else {
      mass[idx[atomKey(bj, false)]] += wj;
    }
  }
  var logQ = [];
  for (var k2 = 0; k2 < K; k2++) { logQ.push(Math.log(mass[k2] / total)); }
  var out = {logZ: mx + Math.log(total), dlogZ: dTot.map(function (x) { return x / total; }), logQ: logQ};
  tableCache[ck] = out; tableCacheSize++;
  return out;
}
function env(name, dflt) { return process.env[name] === undefined ? dflt : process.env[name]; }

module.exports = {
  env: env, sumRotLogZ: sumRotLogZ, sumAbsDev: sumAbsDev,
  TOL: TOL, SHAPE_CONCEPTS: SHAPE_CONCEPTS, features: features,
  init: init, atomKey: atomKey, baseAtomKeys: baseAtomKeys, habitTables: habitTables
};
