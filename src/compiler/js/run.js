// Node entrypoint for the compiler container. Called by compiler/cli.py; not meant to be run by hand.
//
//   node run.js <compile|validate|export|pipeline> --buildings all|a,b --target N --version 0 --run-id ID --data-dir DIR
//   node run.js compile --program /data/programs/x.js ...
//   node run.js pipeline --engine studio --buildings memorial-hall ...   (engine 2: Brick Studio, see run_studio.js)
//   node run.js pipeline --spec-input /data/specs/esb.json ...           (BrickSpec v1 -> massing program, see spec.js)
//
// Files exchanged, under <data-dir>/outputs/<run-id>/<building>/:
//   compile  -> model.json              (bricks + positions, from massing.js generateBuilding)
//   validate -> validation.json         (score, collisions, floating, weak joints, errors; from core.js validateModel)
//   export   -> <building>.ldr, <building>-parts.csv, and ../metrics.csv for the run
//   pipeline -> all of the above
//
// core.js and massing.js are Gianfranco's compiler (Milestone 1 "model 0"). This file only moves files around.
// --engine studio hands the steps to run_studio.js (the Brick Studio engine); metrics.csv covers both engines.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const C = require("./core.js");
const M = require("./massing.js");

// The 12 buildings in the Milestone 1 benchmark (metrics.csv). "lowell" was added after the baseline.
const BASELINE = ["cctv", "citic", "willis", "esb", "burj", "petronas", "shanghai", "taipei", "washington", "giza", "arc", "patneff"];

function parseArgs(argv) {
  const a = { command: argv[0], buildings: null, program: null, specInput: null, target: 1500, version: "0", runId: "latest", dataDir: process.env.DATA_DIR || "./data", engine: "massing" };
  for (let i = 1; i < argv.length; i++) {
    const k = argv[i], v = argv[i + 1];
    if (k === "--buildings" || k === "--building") { a.buildings = v; i++; }
    else if (k === "--program") { a.program = v; i++; }
    else if (k === "--spec-input") { a.specInput = v; i++; }
    else if (k === "--target") { a.target = +v; i++; }
    else if (k === "--version") { a.version = String(v); i++; }
    else if (k === "--run-id") { a.runId = v; i++; }
    else if (k === "--data-dir") { a.dataDir = v; i++; }
    else if (k === "--engine") { a.engine = v; i++; }
    else fail(`unknown argument ${k}`, 2);
  }
  return a;
}

function fail(msg, code = 1) { console.error(`compiler: ${msg}`); process.exit(code); }

// A program file is a massing program the LLM (or a human) wrote, in the format of one BUILDINGS entry in
// massing.js. It exports either the entry itself or a function (api) => entry, where api is the massing module
// (so the file can use api.primitives.prism, frustum, union, ...). It is registered under its file name.
function loadProgram(file) {
  const abs = path.resolve(file);
  if (!fs.existsSync(abs)) fail(`program file not found: ${abs}`);
  let def = require(abs);
  if (typeof def === "function") def = def(M);
  if (!def || typeof def.build !== "function") fail(`program ${file} must export an object with build(), or a function returning one`);
  const key = path.basename(abs).replace(/\.[^.]+$/, "");
  M.BUILDINGS[key] = def;
  return key;
}

// A BrickSpec input file {name, city?, height_m, footprint_m, spec} (docs/milestone3/structured/SPEC.md) is
// expanded by spec.js into a massing program entry and registered under its file name (".spec.json" / ".json"
// stripped). Schema errors stop here with every problem listed, like a compile error. The expansion summary
// (site, tiers, warnings) is written next to the outputs as brickspec.json.
function loadSpecInput(a) {
  const S = require("./spec.js");
  const abs = path.resolve(a.specInput);
  if (!fs.existsSync(abs)) fail(`spec input not found: ${abs}`);
  let input;
  try { input = JSON.parse(fs.readFileSync(abs, "utf8")); } catch (e) { fail(`spec input ${abs} is not valid JSON: ${e.message}`); }
  const r = S.expand(input);
  if (r.errors.length) fail(`BrickSpec errors in ${path.basename(abs)}:\n  ${r.errors.join("\n  ")}`);
  const key = path.basename(abs).replace(/\.json$/i, "").replace(/\.spec$/i, "");
  M.BUILDINGS[key] = r.entry;
  for (const w of r.warnings) console.log(`  ${key}: warning: ${w}`);
  write(path.join(outDir(a, key), "brickspec.json"), JSON.stringify({ input: { name: input.name, city: input.city, height_m: input.height_m, footprint_m: input.footprint_m }, warnings: r.warnings, ...r.info }, null, 2));
  return key;
}

function resolveBuildings(a) {
  if (a.specInput) return [loadSpecInput(a)];
  if (a.program) return [loadProgram(a.program)];
  if (!a.buildings || a.buildings === "all") return BASELINE;
  const keys = a.buildings.split(",").map(s => s.trim()).filter(Boolean);
  const unknown = keys.filter(k => !M.BUILDINGS[k]);
  if (unknown.length) fail(`unknown building(s): ${unknown.join(", ")}. Known: ${Object.keys(M.BUILDINGS).join(", ")}`, 2);
  return keys;
}

const outDir = (a, b) => path.join(a.dataDir, "outputs", a.runId, b);
const readJson = (f, what) => { if (!fs.existsSync(f)) fail(`${what} not found: ${f}. Run \`compiler compile\` first.`); return JSON.parse(fs.readFileSync(f, "utf8")); };
function write(file, text) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); console.log(`wrote ${file}`); }

function compile(a, b) {
  const model = M.generateBuilding({ building: b, targetPieces: a.target, palette: "signature", version: a.version });
  write(path.join(outDir(a, b), "model.json"), JSON.stringify(model));
  console.log(`  ${b}: ${model.name}, scale ${model.options.scale}, ${model.bricks.length} pieces`);
}

function validate(a, b) {
  const model = readJson(path.join(outDir(a, b), "model.json"), "model.json");
  const v = C.validateModel(model);
  write(path.join(outDir(a, b), "validation.json"), JSON.stringify(v, null, 2));
  console.log(`  ${b}: score ${v.score}/100, ${v.valid ? "valid" : "INVALID: " + v.errors.join("; ")}`);
}

function exportModel(a, b) {
  const model = readJson(path.join(outDir(a, b), "model.json"), "model.json");
  write(path.join(outDir(a, b), `${b}.ldr`), C.toLDraw(model));
  write(path.join(outDir(a, b), `${b}-parts.csv`), C.toCSV(model));
}

// One row per building that has model.json + validation.json in this run. This is the benchmark table.
function metrics(a) {
  const root = path.join(a.dataDir, "outputs", a.runId);
  // `engine` is appended last (Milestone 3) so readers of the M1/M2 columns keep working
  const rows = ["building,name,scale,pieces,colours,dropped_cells,score,valid,collisions,floating,disconnected,weak,engine"];
  for (const b of fs.existsSync(root) ? fs.readdirSync(root).sort() : []) {
    const m = path.join(root, b, "model.json"), v = path.join(root, b, "validation.json");
    if (!fs.existsSync(m) || !fs.existsSync(v)) continue;
    const model = JSON.parse(fs.readFileSync(m, "utf8")), val = JSON.parse(fs.readFileSync(v, "utf8"));
    if (model.engine === "studio") { rows.push(require("./run_studio.js").metricsRow(b, model, val)); continue; }
    const colours = new Set(model.bricks.map(x => x.color)).size;
    rows.push([b, JSON.stringify(model.name), model.options.scale, model.bricks.length, colours, model.droppedCells ?? "",
      val.score, val.valid, val.collisions, val.floating, val.disconnected, val.weak, "massing"].join(","));
  }
  write(path.join(root, "metrics.csv"), rows.join("\n") + "\n");
}

const a = parseArgs(process.argv.slice(2));
const steps = { compile: [compile], validate: [validate], export: [exportModel], pipeline: [compile, validate, exportModel] };
if (!steps[a.command]) fail(`unknown command ${a.command}. Use compile | validate | export | pipeline`, 2);
if (a.engine === "studio") {
  const S = require("./run_studio.js");
  const buildings = S.resolve(a);
  console.log(`${a.command}: ${buildings.length} studio program(s), engine studio (target/version ignored), run ${a.runId}, data dir ${a.dataDir}`);
  const order = { compile: ["compile"], validate: ["validate"], export: ["export"], pipeline: ["compile", "validate", "export"] }[a.command];
  for (const name of order) for (const b of buildings) S.steps[name](a, b);
} else if (a.engine === "massing") {
  const buildings = resolveBuildings(a);
  console.log(`${a.command}: ${buildings.length} building(s), target ${a.target} pieces, version ${a.version}, run ${a.runId}, data dir ${a.dataDir}`);
  for (const step of steps[a.command]) for (const b of buildings) step(a, b);
} else fail(`unknown engine ${a.engine}. Use massing | studio`, 2);
if (a.command === "export" || a.command === "pipeline") metrics(a);
