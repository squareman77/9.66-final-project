// Recursive pedagogical reasoning (Shafto, Goodman & Griffiths 2014, Eqs. 2-4, p. 61),
// computed over multisets of "atoms": the learner only sees which concepts each of the 4
// examples belongs to, so a set of 4 drawings is summarized by its multiset of atoms.
//
//   teacher:  P_T(m | c) ∝ Q(m) * P_L(c | m)^ALPHA         (Eq. 2, with base Q, see below)
//   learner:  P_L(c | m) ∝ P(c) * P_T(m | c)               (Eq. 3; P(c) uniform, so it cancels)
// iterated to a fixed point (Eq. 4), starting from strong sampling from the generative model
// (p. 61: "unbiased random sampling from the generative model ... strong sampling in cases
// where [negative evidence] is not [possible]").
//
// OUR ADDITION (not in the paper): the generative model can be the habit. Then Q(m) is the
// habit's probability of multiset m, the starting teacher draws each example from the habit
// restricted to the concept, and a concept's size is its habit probability. With the uniform
// model as Q this is the paper's model.

var ALPHA = 1;  // how strongly the teacher favors helpful sets; fixed at 1, as in the paper
var MAX_ROUNDS = 1000, TOL_ROUNDS = 1e-6;  // stop when no learner probability moves by more than 1e-6

var MS = null;  // {n, atoms: Int32Array(4n), logMult: Float64Array(n)}
var MEMBER = null;  // MEMBER[k][h] = 1 if atom k is in concept h
function setup(multisets, member) {
  var n = multisets.length, atoms = new Int32Array(4 * n), logMult = new Float64Array(n);
  multisets.forEach(function (m, i) { for (var j = 0; j < 4; j++) { atoms[4 * i + j] = m.atoms[j]; } logMult[i] = m.logMult; });
  MS = {n: n, atoms: atoms, logMult: logMult};
  MEMBER = member.map(function (row) { return row.map(function (b) { return b ? 1 : 0; }); });
  return n;
}
function lse(xs, n) {
  var m = -Infinity, i;
  for (i = 0; i < n; i++) { if (xs[i] > m) { m = xs[i]; } }
  if (m === -Infinity) { return -Infinity; }
  var s = 0;
  for (i = 0; i < n; i++) { s += Math.exp(xs[i] - m); }
  return m + Math.log(s);
}

// logQ[k]: log probability of atom k under the base; tgt: index of the concept being taught.
// Returns, at the fixed point, lpt[m] = log P_L(tgt | m) and lZ = log sum_m Q(m) P_L(tgt | m)^ALPHA
// (the target teacher's normalizer). maxRounds is optional (used by the check of this solver).
var STATS = {solves: 0, unconverged: 0, worst: 0};  // solves that hit the round limit
function solve(logQ, tgt, maxRounds) {
  var limit = maxRounds || MAX_ROUNDS;
  var M = MS.n, H = MEMBER[0].length, K = logQ.length, h, k, m, j;
  var q = logQ.map(Math.exp);
  // log Q(m): habit probability of each multiset
  var logQm = new Float64Array(M);
  for (m = 0; m < M; m++) {
    logQm[m] = MS.logMult[m] + logQ[MS.atoms[4 * m]] + logQ[MS.atoms[4 * m + 1]] + logQ[MS.atoms[4 * m + 2]] + logQ[MS.atoms[4 * m + 3]];
  }
  // starting teacher: strong sampling, P0(k | h) = q_k 1(k in h) / size_h,  size_h = sum_{k in h} q_k
  var logP0 = [];  // logP0[k][h]
  var size = [];
  for (h = 0; h < H; h++) { var s = 0; for (k = 0; k < K; k++) { if (MEMBER[k][h]) { s += q[k]; } } size.push(s); }
  for (k = 0; k < K; k++) {
    var row = [];
    for (h = 0; h < H; h++) {
      row.push(Math.log(MEMBER[k][h] && size[h] > 0 ? q[k] / size[h] : 0));
    }
    logP0.push(row);
  }
  // logT[m*H + h] = log P_T(m | h) (unnormalized is fine for the learner step)
  var logT = new Float64Array(M * H), logL = new Float64Array(M * H), prevL = new Float64Array(M * H), buf = new Float64Array(H);
  for (m = 0; m < M; m++) {
    for (h = 0; h < H; h++) {
      logT[m * H + h] = MS.logMult[m] + logP0[MS.atoms[4 * m]][h] + logP0[MS.atoms[4 * m + 1]][h]
                      + logP0[MS.atoms[4 * m + 2]][h] + logP0[MS.atoms[4 * m + 3]][h];
    }
  }
  var rounds = 0, change = Infinity, zbuf = new Float64Array(M), logZ = new Float64Array(H);
  var learnerStep = function () {  // P_L(h | m) ∝ P_T(m | h)
    for (var mm = 0; mm < M; mm++) {
      for (var hh = 0; hh < H; hh++) { buf[hh] = logT[mm * H + hh]; }
      var z = lse(buf, H);
      for (var h2 = 0; h2 < H; h2++) { logL[mm * H + h2] = buf[h2] - z; }
    }
  };
  learnerStep();
  while (rounds < limit) {
    // teacher step: P_T(m | h) = Q(m) P_L(h | m)^ALPHA / Z_h
    for (h = 0; h < H; h++) {
      for (m = 0; m < M; m++) { zbuf[m] = logQm[m] + ALPHA * logL[m * H + h]; }
      logZ[h] = lse(zbuf, M);
      for (m = 0; m < M; m++) { logT[m * H + h] = zbuf[m] - logZ[h]; }
    }
    prevL.set(logL);
    learnerStep();
    rounds++;
    change = 0;
    for (j = 0; j < M * H; j++) {  // largest change in a learner probability
      var d = Math.abs(Math.exp(logL[j]) - Math.exp(prevL[j]));
      if (d > change) { change = d; }
    }
    if (change < TOL_ROUNDS) { break; }
  }
  STATS.solves++;
  if (change >= TOL_ROUNDS) { STATS.unconverged++; if (change > STATS.worst) { STATS.worst = change; } }
  // the target teacher at the fixed point
  var lpt = new Float64Array(M);
  for (m = 0; m < M; m++) { lpt[m] = logL[m * H + tgt]; zbuf[m] = logQm[m] + ALPHA * lpt[m]; }
  return {lpt: lpt, lZ: lse(zbuf, M)};
}
// mixture log-likelihood over observed sets (counts[m] sets with multiset m), on top of
// the habit's own log-likelihood: sum_m counts[m] log(w P_L(tgt|m)^ALPHA / Z + 1 - w)
function mixLL(counts, res, w) {
  var s = 0;
  for (var m = 0; m < MS.n; m++) {
    if (counts[m] > 0) {
      var t = ALPHA * res.lpt[m] - res.lZ;  // log(P_teacher / P_habit); kept in logs so that
      s += counts[m] * (w === 1 ? t : Math.log(w * Math.exp(t) + (1 - w)));  // tiny values survive at w = 1
    }
  }
  return s;
}
// mixture log-likelihood when the teacher's base is NOT the habit (no-habit teacher models):
// teachers draw from the uniform-base teacher, everyone else from the habit, so per set
//   log(w * P_L(tgt|m)^ALPHA / Z + (1 - w) * habit(set))      (densities relative to the base)
// msList[i] = multiset of set i, hrel[i] = log habit density of set i relative to the base
function mixLLSets(msList, hrel, res, w) {
  var s = 0, lw = Math.log(w), l1w = Math.log(1 - w);
  for (var i = 0; i < msList.length; i++) {
    var a = lw + ALPHA * res.lpt[msList[i]] - res.lZ, b = l1w + hrel[i];
    var mx = a > b ? a : b;
    s += mx === -Infinity ? -Infinity : mx + Math.log(Math.exp(a - mx) + Math.exp(b - mx));
  }
  return s;
}
module.exports = {setup: setup, solve: solve, mixLL: mixLL, mixLLSets: mixLLSets,
                  stats: function () { return STATS; },
                  resetStats: function () { STATS = {solves: 0, unconverged: 0, worst: 0}; return 0; }};
