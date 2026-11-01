// 0-100 score for a Brick Studio model (engine studio). The massing engine's score (js/core.js validateModel) is
// about structure only; a studio model is also judged on how lively it is, because that is what the studio engine
// adds. Formula (also in src/compiler/README.md, "Engine 2: Brick Studio"):
//
//   score = 100 - P_fatal - P_weak - P_warn - P_lively, clamped to 0..100 and rounded
//
//   P_fatal  = 0 when there are no errors, else min(60, 40 + 5 * collisions + 2 * disconnected)
//              (any error makes the model invalid and caps the score at 60)
//   P_weak   = min(15, 1.5 * weak joints per 1,000 pieces)              (10 weak joints in 1,000 pieces = -15)
//   P_warn   = min(5, other warnings)                                   (base rounding, dome overhang, figures...)
//   P_lively = 25 * (1 - mean credit over the six targets in lively.js TARGETS)
//              credit for a "min" target   = min(1, value / min)
//              credit for a "min..max" band = 1 inside; value / min below; max(0, 1 - (value - max) / max) above
//              (no penalty when lively is null, i.e. an imported piece list)
//
// So a clean model that meets every liveliness target scores 100; a clean but bare model (no props, plants or facade
// rhythm) lands around 75-85; anything with a floating or colliding part scores 60 or less.
"use strict";
const { TARGETS } = require("./lively.js");

function credit(v, t) {
  if (!Number.isFinite(v)) return 0;
  if (t.max === undefined) return Math.max(0, Math.min(1, v / t.min));
  if (v < t.min) return Math.max(0, v / t.min);
  if (v > t.max) return Math.max(0, 1 - (v - t.max) / t.max);
  return 1;
}

function score({ pieces, collisions, disconnected, errors, weak, otherWarnings, lively }) {
  const pFatal = errors > 0 ? Math.min(60, 40 + 5 * collisions + 2 * disconnected) : 0;
  const pWeak = Math.min(15, 1.5 * (weak * 1000 / Math.max(1, pieces)));
  const pWarn = Math.min(5, otherWarnings);
  let pLively = 0;
  const credits = {};
  if (lively) {
    const keys = Object.keys(TARGETS);
    for (const k of keys) credits[k] = +credit(lively[k], TARGETS[k]).toFixed(3);
    pLively = 25 * (1 - keys.reduce((a, k) => a + credits[k], 0) / keys.length);
  }
  const total = Math.max(0, Math.min(100, Math.round(100 - pFatal - pWeak - pWarn - pLively)));
  return { score: total, breakdown: { fatal: +pFatal.toFixed(2), weak: +pWeak.toFixed(2), warnings: pWarn, lively: +pLively.toFixed(2), credits } };
}

module.exports = { score, credit };
