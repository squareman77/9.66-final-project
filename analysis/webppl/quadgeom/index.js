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
// log of (normalizer / 180): the rotation log-density relative to uniform is -beta*o - rotLogZ
function rotLogZ(gaps, beta) {
  var z = 0;
  for (var i = 0; i < gaps.length; i++) { z += gapMass(gaps[i], beta, Infinity); }
  return Math.log(z / 180);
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
// probability that the shape comes out "upright" (flattest side within TOL of horizontal)
function rotUpright(gaps, beta) {
  var z = 0, u = 0;
  for (var i = 0; i < gaps.length; i++) { z += gapMass(gaps[i], beta, Infinity); u += gapMass(gaps[i], beta, TOL); }
  return u / z;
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
// key in `keys`, the log of the habit's probability of producing that atom, together with
// their exact derivatives in the 4 habit knobs (betaA, betaP, lstar, betaO), from one pass
// over the base sample (used for gradient ascent).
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
  var K = keys.length, mass = new Float64Array(K), dMass = [], total = 0, dTot = [0, 0, 0];
  for (var k = 0; k < K; k++) { dMass.push([0, 0, 0, 0]); }
  for (var j = 0; j < n; j++) {
    var wj = Math.exp(logw[j] - mx), bj = BASE.bits[j];
    var dev = BASE.logr[j] - lstar;
    var df = [-BASE.a[j], -Math.abs(dev), dev > 0 ? betaP : (dev < 0 ? -betaP : 0)];  // d f / d (betaA, betaP, lstar)
    total += wj;
    for (var c = 0; c < 3; c++) { dTot[c] += wj * df[c]; }
    if (bj & RECT_BIT) {
      var g = BASE.gaps[j], z = 0, dz = 0, u = 0, du = 0;
      for (var q = 0; q < g.length; q++) {
        z += gapMass(g[q], betaO, Infinity); dz += gapMassD(g[q], betaO, Infinity);
        u += gapMass(g[q], betaO, TOL); du += gapMassD(g[q], betaO, TOL);
      }
      var U = u / z, dU = (du * z - u * dz) / (z * z);
      var iu = idx[atomKey(bj, true)], inu = idx[atomKey(bj, false)];
      mass[iu] += wj * U; mass[inu] += wj * (1 - U);
      for (var c2 = 0; c2 < 3; c2++) { dMass[iu][c2] += wj * df[c2] * U; dMass[inu][c2] += wj * df[c2] * (1 - U); }
      dMass[iu][3] += wj * dU; dMass[inu][3] -= wj * dU;
    } else {
      var ik = idx[atomKey(bj, false)];
      mass[ik] += wj;
      for (var c3 = 0; c3 < 3; c3++) { dMass[ik][c3] += wj * df[c3]; }
    }
  }
  var logQ = [], dlogQ = [];
  for (var k2 = 0; k2 < K; k2++) {
    logQ.push(Math.log(mass[k2] / total));
    dlogQ.push([0, 1, 2, 3].map(function (c4) {
      return mass[k2] > 0 ? dMass[k2][c4] / mass[k2] - (c4 < 3 ? dTot[c4] / total : 0) : 0;
    }));
  }
  var out = {logZ: mx + Math.log(total), dlogZ: dTot.map(function (x) { return x / total; }), logQ: logQ, dlogQ: dlogQ};
  tableCache[ck] = out; tableCacheSize++;
  return out;
}
// effective sample size behind each atom's habit probability (a check on the integration)
function atomESS(betaA, betaP, lstar, keys) {
  var idx = {};
  keys.forEach(function (k, i) { idx[k] = i; });
  var s = keys.map(function () { return 0; }), s2 = keys.map(function () { return 0; });
  for (var j = 0; j < BASE.b.length; j++) {
    var wj = BASE.b[j] * Math.exp(-betaA * BASE.a[j] - betaP * Math.abs(BASE.logr[j] - lstar));
    var i = idx[atomKey(BASE.bits[j], false)];
    s[i] += wj; s2[i] += wj * wj;
  }
  return s.map(function (x, i) { return s2[i] > 0 ? x * x / s2[i] : 0; });
}

// ---------- multisets of 4 atoms: fast sums used by the teacher models ----------
// The teacher's normalizer and the learner's posterior are sums over all multisets of 4
// atoms (thousands of them), so they are done here. The formulas are the ones written out
// in quads.wppl; quads.wppl checks the learner against a WebPPL Infer version.
var MS = null;
function setMultisets(list) {
  var M = list.length, atoms = new Int32Array(4 * M), logMult = new Float64Array(M);
  list.forEach(function (m, i) { for (var j = 0; j < 4; j++) { atoms[4 * i + j] = m.atoms[j]; } logMult[i] = m.logMult; });
  MS = {n: M, atoms: atoms, logMult: logMult};
  return M;
}
function lse(xs, n) {
  var m = -Infinity;
  for (var i = 0; i < n; i++) { if (xs[i] > m) { m = xs[i]; } }
  if (m === -Infinity) { return -Infinity; }
  var s = 0;
  for (var j = 0; j < n; j++) { s += Math.exp(xs[j] - m); }
  return m + Math.log(s);
}
// alpha * x with 0 * (-Infinity) = 0 (a set the learner rules out costs nothing when alpha = 0)
function aMul(alpha, x) { return alpha === 0 ? 0 : alpha * x; }
// learner with prior log-weights theta and per-example log-likelihoods atomLik[k][h]:
// for every multiset, log P(target | set) and the posterior over concepts
function student(atomLik, theta, tgt) {
  var M = MS.n, H = theta.length, lpt = new Float64Array(M), post = new Float64Array(M * H), ll = new Float64Array(H);
  for (var m = 0; m < M; m++) {
    for (var h = 0; h < H; h++) {
      ll[h] = theta[h] + atomLik[MS.atoms[4 * m]][h] + atomLik[MS.atoms[4 * m + 1]][h]
            + atomLik[MS.atoms[4 * m + 2]][h] + atomLik[MS.atoms[4 * m + 3]][h];
    }
    var z = lse(ll, H);
    lpt[m] = ll[tgt] - z;
    for (var h2 = 0; h2 < H; h2++) { post[m * H + h2] = Math.exp(ll[h2] - z); }
  }
  return {lpt: lpt, post: post, H: H};
}
function msLogHabit(logQ, m) {
  return MS.logMult[m] + logQ[MS.atoms[4 * m]] + logQ[MS.atoms[4 * m + 1]] + logQ[MS.atoms[4 * m + 2]] + logQ[MS.atoms[4 * m + 3]];
}
// log of the teacher's normalizer: sum over multisets of habit(m) * P_learner(target | m)^alpha
var zbuf = null;
function teachLogZ(logQ, st, alpha) {
  if (!zbuf || zbuf.length !== MS.n) { zbuf = new Float64Array(MS.n); }
  for (var m = 0; m < MS.n; m++) { zbuf[m] = msLogHabit(logQ, m) + aMul(alpha, st.lpt[m]); }
  return lse(zbuf, MS.n);
}
// alpha * sum over observed sets of log P_learner(target | set); counts[m] = sets with multiset m
function teachObs(counts, st, alpha) {
  var s = 0;
  for (var m = 0; m < MS.n; m++) { if (counts[m] > 0) { s += counts[m] * aMul(alpha, st.lpt[m]); } }
  return s;
}
// MIXTURE (each person a teacher with probability w, else habit only). Given the teacher's
// log normalizer lZ, the extra log-likelihood over the habit is, summed over observed sets,
//   sum_m counts[m] * log(w * P_learner(target | m)^alpha / Z + 1 - w)
function mixObs(counts, st, alpha, lZ, w) {
  var s = 0;
  for (var m = 0; m < MS.n; m++) {
    if (counts[m] > 0) { s += counts[m] * Math.log(w * Math.exp(aMul(alpha, st.lpt[m]) - lZ) + 1 - w); }
  }
  return s;
}
// derivative of the mixture term (mixObs) in each atom's log habit probability logQ_k:
//   -(sum over observed sets of their teacher responsibility) x E_teacher[count of atom k]
function mixGradLogQ(counts, logQ, st, alpha, w) {
  var lZ = teachLogZ(logQ, st, alpha), M = MS.n, neff = 0, E = new Float64Array(logQ.length);
  for (var m = 0; m < M; m++) {
    var r = Math.exp(aMul(alpha, st.lpt[m]) - lZ);
    if (counts[m] > 0) { var d = w * r + 1 - w; neff += d > 0 ? counts[m] * w * r / d : 0; }
    var tw = Math.exp(msLogHabit(logQ, m) + aMul(alpha, st.lpt[m]) - lZ);
    if (tw > 0) { for (var j = 0; j < 4; j++) { E[MS.atoms[4 * m + j]] += tw; } }
  }
  var G = [];
  for (var k = 0; k < logQ.length; k++) { G.push(-neff * E[k]); }
  return G;
}

// gradient (per set) of the mixture log-likelihood in alpha and theta. Each observed set
// counts toward the teacher with its responsibility w r / (w r + 1 - w), r = P^alpha / Z.
function mixGradient(counts, n, logQ, st, alpha, theta, tgt, priorSd, w) {
  var lZ = teachLogZ(logQ, st, alpha), H = st.H, M = MS.n, cr = new Float64Array(M), neff = 0;
  for (var m = 0; m < M; m++) {
    if (counts[m] > 0) {
      var r = Math.exp(aMul(alpha, st.lpt[m]) - lZ), d = w * r + 1 - w;
      cr[m] = d > 0 ? counts[m] * w * r / d / n : 0;
      neff += cr[m];
    }
  }
  var gA = 0, gT = new Float64Array(H);
  for (var m2 = 0; m2 < M; m2++) {
    var tw = Math.exp(msLogHabit(logQ, m2) + aMul(alpha, st.lpt[m2]) - lZ);
    // a multiset the strict learner rules out has lpt = -Infinity; cap it so that at alpha = 0
    // the gradient stays finite (strongly negative) instead of NaN
    var l = Math.max(st.lpt[m2], -700);
    if (cr[m2] > 0) { gA += cr[m2] * l; }
    if (tw > 0) { gA -= neff * tw * l; }
    for (var h = 0; h < H; h++) { gT[h] += -(cr[m2] - neff * tw) * st.post[m2 * H + h]; }
  }
  var gTheta = [];
  for (var h2 = 0; h2 < H; h2++) { gTheta.push(h2 === tgt ? 0 : alpha * gT[h2] - theta[h2] / (priorSd * priorSd * n)); }
  return {alpha: gA, theta: gTheta};
}

// gradient (per set) of the teacher+learner-prior log-likelihood in alpha and theta
function lpGradient(counts, n, logQ, st, alpha, theta, tgt, priorSd) {
  var lZ = teachLogZ(logQ, st, alpha), H = st.H, gA = 0, gT = new Float64Array(H);
  for (var m = 0; m < MS.n; m++) {
    var tw = Math.exp(msLogHabit(logQ, m) + aMul(alpha, st.lpt[m]) - lZ), c = counts[m] / n;
    if (c > 0) { gA += c * st.lpt[m]; }
    if (tw > 0) { gA -= tw * st.lpt[m]; }
    for (var h = 0; h < H; h++) {
      // d lpt_m / d theta_h = 1(h = target) - post_m[h]; theta_target is fixed
      gT[h] += -(c - tw) * st.post[m * H + h];
    }
  }
  var gTheta = [];
  for (var h2 = 0; h2 < H; h2++) {
    gTheta.push(h2 === tgt ? 0 : alpha * gT[h2] - theta[h2] / (priorSd * priorSd * n));
  }
  return {alpha: gA, theta: gTheta};
}

function env(name, dflt) { return process.env[name] === undefined ? dflt : process.env[name]; }

module.exports = {
  env: env, setMultisets: setMultisets, student: student, teachLogZ: teachLogZ, teachObs: teachObs,
  lpGradient: lpGradient, mixObs: mixObs, mixGradient: mixGradient, mixGradLogQ: mixGradLogQ,
  sumRotLogZ: sumRotLogZ, sumAbsDev: sumAbsDev,
  TOL: TOL, SIDE_TOL: SIDE_TOL, SHAPE_CONCEPTS: SHAPE_CONCEPTS,
  features: features, rotLogZ: rotLogZ, rotUpright: rotUpright,
  init: init, atomKey: atomKey, baseAtomKeys: baseAtomKeys,
  habitTables: habitTables, atomESS: atomESS
};
