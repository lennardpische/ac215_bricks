// Regenerates the Milestone 1 baseline (compiler "model 0") for all 12 buildings at a 1,500-piece budget.
// Usage (from the repo root):  node milestone1/baseline/reproduce-v0.js [targetPieces]
// Writes LDraw + parts CSV to milestone1/baseline/regenerated/ and prints the validator summary.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const C = require("./code/core.js");
const M = require("./code/massing.js");
const target = +process.argv[2] || 1500;
const out = path.join(__dirname, "regenerated");
fs.mkdirSync(out, { recursive: true });
for (const building of Object.keys(M.BUILDINGS)) {
  if (building === "lowell") continue; // added after the baseline
  const model = M.generateBuilding({ building, targetPieces: target, palette: "signature", version: "0" });
  const v = C.validateModel(model);
  fs.writeFileSync(path.join(out, `${building}.ldr`), C.toLDraw(model));
  fs.writeFileSync(path.join(out, `${building}-parts.csv`), C.toCSV(model));
  console.log(`${building}\t${model.name}\tscale ${model.options.scale}\t${model.bricks.length} pieces\t${new Set(model.bricks.map(b => b.color)).size} colours\tscore ${v.score}/100\t${v.valid ? "valid" : "INVALID: " + v.errors.join("; ")}`);
}
