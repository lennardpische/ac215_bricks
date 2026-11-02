// Engine 2 (`--engine studio`): the Brick Studio engine (studio/engine/, vendored) behind the same three steps and the
// same files as the massing engine. Called from run.js; not meant to be run by hand.
//
//   compile  -> model.json        Compiler.compile(design): design script -> voxels -> bricks -> validate + repair -> steps
//   validate -> validation.json   Compiler.validate re-run on model.json's parts, + lively metrics + score (studio/score.js)
//   export   -> <key>.ldr, <key>-parts.csv (Compiler.toLDraw, Compiler.toCSV)
//
// A studio program is a CommonJS module: module.exports = { key, title, design(B, Math) { ... } } (design may also be
// the body as a string). Known programs live in studio/programs/<key>.js. --target and --version are ignored: a studio
// design sets its own scale and base size.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const { Parts, Compiler } = require("../studio/engine/index.js");
const { lively } = require("../studio/lively.js");
const { score } = require("../studio/score.js");

const PROGRAMS = path.join(__dirname, "..", "studio", "programs");
const loaded = new Map();     // key -> program object

function fail(msg, code = 1) { console.error(`compiler: ${msg}`); process.exit(code); }

function known() { return fs.existsSync(PROGRAMS) ? fs.readdirSync(PROGRAMS).filter(f => f.endsWith(".js")).map(f => f.slice(0, -3)).sort() : []; }

function loadFile(abs, fallbackKey) {
  let def;
  try { def = require(abs); }
  catch (e) { fail(`studio program ${abs} failed to load: ${e.message.split("\n")[0]}`); }
  if (!def || (typeof def.design !== "function" && typeof def.design !== "string"))
    fail(`studio program ${abs} must export { key, title, design(B, Math) { ... } } (module.exports = ...)`);
  return Object.assign({}, def, { key: fallbackKey });
}

// --program FILE registers the file under its file name (like the massing engine); --buildings resolves keys in programs/
// (compile and pipeline) or in the run's output folders (validate and export, which only need model.json)
function resolve(a) {
  if (a.specInput) return [loadSpecInput(a)];
  if (a.program) {
    const abs = path.resolve(a.program);
    if (!fs.existsSync(abs)) fail(`program file not found: ${abs}`);
    const key = path.basename(abs).replace(/\.[^.]+$/, "");
    loaded.set(key, loadFile(abs, key));
    return [key];
  }
  const all = known();
  const keys = !a.buildings || a.buildings === "all" ? all : a.buildings.split(",").map(s => s.trim()).filter(Boolean);
  // validate and export read model.json, so a key compiled earlier from a --program file is fine there
  const unknown = a.command === "validate" || a.command === "export" ? [] : keys.filter(k => !all.includes(k));
  if (unknown.length) fail(`unknown studio program(s): ${unknown.join(", ")}. Known (src/compiler/studio/programs/): ${all.join(", ") || "none"}`, 2);
  return keys;
}

// --spec-input FILE: a BrickSpec input {name, height_m, footprint_m, spec} converted by spec_studio.js into a studio
// program (written next to the outputs as program.js, with the conversion summary in brickspec-studio.json)
function loadSpecInput(a) {
  const SS = require("./spec_studio.js");
  const abs = path.resolve(a.specInput);
  if (!fs.existsSync(abs)) fail(`spec input not found: ${abs}`);
  let input;
  try { input = JSON.parse(fs.readFileSync(abs, "utf8")); } catch (e) { fail(`spec input ${abs} is not valid JSON: ${e.message}`); }
  const key = path.basename(abs).replace(/\.json$/i, "").replace(/\.spec$/i, "");
  const r = SS.convert(input, { key });
  if (r.errors.length) fail(`BrickSpec errors in ${path.basename(abs)}:\n  ${r.errors.join("\n  ")}`);
  for (const w of r.warnings) console.log(`  ${key}: warning: ${w}`);
  write(path.join(outDir(a, key), "program.js"), r.source);
  const { brickspec, ...info } = r.info;
  write(path.join(outDir(a, key), "brickspec-studio.json"), JSON.stringify({ input: { name: input.name, city: input.city, height_m: input.height_m, footprint_m: input.footprint_m }, warnings: r.warnings, ...info, spec: brickspec.spec }, null, 2));
  loaded.set(key, Object.assign({}, r.program, { key }));
  return key;
}

function program(key) {
  if (!loaded.has(key)) loaded.set(key, loadFile(path.join(PROGRAMS, key + ".js"), key));
  return loaded.get(key);
}

const outDir = (a, b) => path.join(a.dataDir, "outputs", a.runId, b);
const readJson = (f, what) => { if (!fs.existsSync(f)) fail(`${what} not found: ${f}. Run \`compiler compile --engine studio\` first.`); return JSON.parse(fs.readFileSync(f, "utf8")); };
function write(file, text) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); console.log(`wrote ${file}`); }
const msgs = list => (list || []).map(e => (typeof e === "string" ? e : e.msg));

function compile(a, b) {
  const prog = program(b);
  let model;
  try { model = Compiler.compile(prog.design); }
  catch (e) {
    // A design that throws (syntax error, bad call, unknown part or colour) has no model. validation.json records the
    // error so a caller (the generator's fix loop, the API) can read it; the step exits non-zero.
    const msg = (e instanceof Compiler.DesignError ? "" : `${e.name}: `) + e.message;
    const dir = outDir(a, b);
    if (fs.existsSync(path.join(dir, "model.json"))) fs.rmSync(path.join(dir, "model.json"));
    write(path.join(dir, "validation.json"), JSON.stringify({ valid: false, score: 0, collisions: 0, floating: 0, disconnected: 0, weak: 0,
      errors: [`design error: ${msg}`], warnings: [], lively: null, pieces: 0, engine: "studio" }, null, 2));
    fail(`${b}: design error: ${msg}`);
  }
  model.engine = "studio";
  model.key = b;
  model.name = prog.title || model.title || b;
  write(path.join(outDir(a, b), "model.json"), JSON.stringify(model));
  const st = model.stats;
  console.log(`  ${b}: ${model.name}, ${st.studs} studs, ${st.pieces} pieces, ${st.steps} steps, ${st.errors.length} errors, ${st.warnings.length} warnings (${st.compileMs} ms)`);
}

// Counts in the massing engine's vocabulary. Studio's validator reports parts not connected to the baseplate through
// studs ("floating" there); here `disconnected` is that count and `floating` is the subset with no stud joint below
// at all (resting on nothing), which is what the massing engine calls floating.
function validate(a, b) {
  const model = readJson(path.join(outDir(a, b), "model.json"), "model.json");
  // Validate on the stud grid: compile's last pass (centerOnHubs) slides a part standing on a single-stud hub (a finial
  // on a 2x2 dome) half a stud for display and export, after connectivity was checked; validating the display positions
  // would report those parts as floating. So x, z go back to the grid cell centre (x0 + rw / 2), as compile had them.
  const parts = model.parts.map(p => (p.m ? p : Object.assign({}, p, { x: p.x0 + p.rw / 2, z: p.z0 + p.rd / 2 })));
  const val = Compiler.validate(parts, model.base);
  const unreached = new Set(val.floating);
  let floating = 0;
  for (const i of unreached) {
    const p = parts[i];
    if (p.m || p.y === 0) continue;
    const below = val.adj[i].some(j => parts[j].y < p.y);
    if (!below) floating++;
  }
  const collisions = val.errors.filter(e => e.kind === "collision").length;
  // compile-time warnings (dome overhang, base rounding, figures, trees in buildings) are only known at compile time
  const compileWarnings = (model.stats.warnings || []).filter(w => w.kind !== "weak");
  const compileErrors = (model.stats.errors || []).filter(e => e.kind !== "collision" && e.kind !== "floating");
  const errors = [...msgs(compileErrors), ...msgs(val.errors)];
  const warnings = [...msgs(val.warnings), ...msgs(compileWarnings)];
  const L = lively(model, Parts);
  const pieces = model.stats.pieces;
  const s = score({ pieces, collisions, disconnected: unreached.size, errors: errors.length, weak: val.weak.length, otherWarnings: compileWarnings.length, lively: L });
  const v = { valid: errors.length === 0, score: s.score, collisions, floating, disconnected: unreached.size, weak: val.weak.length,
    errors, warnings, lively: L, pieces, engine: "studio", score_breakdown: s.breakdown,
    stats: { steps: model.stats.steps, subBuilds: model.stats.subBuilds, colours: model.stats.colors, studs: model.stats.studs, size_cm: model.stats.size } };
  write(path.join(outDir(a, b), "validation.json"), JSON.stringify(v, null, 2));
  console.log(`  ${b}: score ${v.score}/100, ${pieces} pieces, ${v.valid ? "valid" : `INVALID (${errors.length} errors): ` + errors.slice(0, 3).join("; ") + (errors.length > 3 ? "; ..." : "")}`);
}

function exportModel(a, b) {
  const model = readJson(path.join(outDir(a, b), "model.json"), "model.json");
  write(path.join(outDir(a, b), `${b}.ldr`), Compiler.toLDraw(model));
  write(path.join(outDir(a, b), `${b}-parts.csv`), Compiler.toCSV(model));
}

// One metrics.csv row (same columns as the massing engine; scale and dropped_cells do not apply)
function metricsRow(b, model, val) {
  return [b, JSON.stringify(model.name || model.title), "", model.stats.pieces, model.stats.colors, "",
    val.score, val.valid, val.collisions, val.floating, val.disconnected, val.weak, "studio"].join(",");
}

module.exports = { resolve, steps: { compile, validate, export: exportModel }, metricsRow, known };
