// The page's logic: fill the building picker, call /api/generate, show the result. No framework, no build step.
import { createViewer } from "./viewer.js";

const $ = id => document.getElementById(id);
const viewer = createViewer($("viewer"));

async function api(path, options) {
  const r = await fetch(path, options);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) {
    const detail = body.detail ?? body;
    const err = new Error(typeof detail === "string" ? detail : detail.error ?? `HTTP ${r.status}`);
    err.log = detail.log;
    throw err;
  }
  return body;
}

// --- building picker -------------------------------------------------------------------------------------
async function loadBuildings() {
  const buildings = await api("/api/buildings");
  $("building").replaceChildren(...buildings.map(b => new Option(`${b.name} (${b.city})`, b.key)));
  $("building").value = buildings.some(b => b.key === "washington") ? "washington" : buildings[0]?.key;
}

document.querySelectorAll(".presets button").forEach(b =>
  b.addEventListener("click", () => { $("target").value = b.dataset.target; }));

// --- generate --------------------------------------------------------------------------------------------
$("generate-form").addEventListener("submit", async e => {
  e.preventDefault();
  const button = $("generate");
  button.disabled = true; button.textContent = "Compiling…";
  $("viewer-msg").hidden = false; $("viewer-msg").textContent = "Compiling…";
  $("log").textContent = `POST /api/generate ${$("building").value}, ${$("target").value} pieces`;
  try {
    const result = await api("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ building: $("building").value, target: +$("target").value, force: $("force").checked }),
    });
    $("log").textContent = (result.cached ? "(cached: same building and budget compiled before)\n" : "") + result.log;
    await show(result);
    loadGallery();
  } catch (err) {
    $("log").textContent = `Error: ${err.message}\n\n${err.log ?? ""}`;
    $("viewer-msg").textContent = "Compiling failed; see the log.";
  } finally {
    button.disabled = false; button.textContent = "Generate";
  }
});

// --- show one compiled building ----------------------------------------------------------------------------
async function show(summary) {
  const v = summary.validation;
  $("model-title").textContent = summary.name;
  $("model-sub").textContent = `run ${summary.run_id}`;
  $("score").textContent = v.score;
  $("valid").textContent = v.valid ? "Valid: buildable" : "Invalid";
  $("valid").className = `status ${v.valid ? "ok" : "bad"}`;
  const stats = { pieces: summary.pieces, scale: summary.scale, colours: summary.colours, dropped: summary.dropped_cells,
                  collisions: v.collisions, floating: v.floating, disconnected: v.disconnected, weak: v.weak };
  for (const [k, value] of Object.entries(stats)) $(`s-${k}`).textContent = value;
  $("s-dropped").classList.toggle("warn", summary.dropped_cells > 0);
  $("messages").replaceChildren(...[...v.errors.map(m => ["bad", m]), ...v.warnings.map(m => ["", m])]
    .map(([cls, m]) => Object.assign(document.createElement("li"), { className: cls, textContent: m })));
  for (const [id, kind] of [["dl-ldr", "ldr"], ["dl-parts", "parts"]]) {
    $(id).href = summary.files[kind]; $(id).classList.remove("disabled");
  }

  const [model, parts] = await Promise.all([
    fetch(summary.files.model).then(r => r.json()),
    fetch(summary.files.parts).then(r => r.text()),
  ]);
  viewer.show(model);
  $("viewer-msg").hidden = true;
  showParts(parts);
}

// --- tabs --------------------------------------------------------------------------------------------------
document.querySelectorAll("[role=tab]").forEach(tab => tab.addEventListener("click", () => {
  document.querySelectorAll("[role=tab]").forEach(t => t.setAttribute("aria-selected", t === tab));
  document.querySelectorAll(".tab").forEach(p => { p.hidden = p.id !== `tab-${tab.dataset.tab}`; });
}));

// Minimal CSV reader for the compiler's parts list: only the part name is quoted, and it holds no quotes.
function parseCSV(text) {
  return text.trim().split("\n").map(line => [...line.matchAll(/"([^"]*)"|([^,]+)/g)].map(m => m[1] ?? m[2]));
}

function table(header, rows) {
  const t = document.createElement("table");
  t.createTHead().insertRow().append(...header.map(h => Object.assign(document.createElement("th"), { textContent: h })));
  const body = t.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    for (const cell of row) tr.insertCell().append(cell);
  }
  return t;
}

function showParts(csv) {
  const [, ...rows] = parseCSV(csv);
  const total = rows.reduce((n, r) => n + +r[3], 0);
  const caption = Object.assign(document.createElement("p"), { className: "muted", textContent: `${rows.length} part/colour lines, ${total} pieces in all.` });
  $("tab-parts").replaceChildren(caption, table(["Part", "Name", "LDraw colour", "Quantity"], rows));
}

async function loadGallery() {
  const runs = await api("/api/runs");
  if (!runs.length) { $("tab-gallery").innerHTML = '<p class="muted">Nothing compiled yet.</p>'; return; }
  const rows = runs.map(r => {
    const open = Object.assign(document.createElement("button"), { textContent: "Open", className: "link" });
    open.addEventListener("click", async () => show(await api(`/api/outputs/${r.run_id}/${r.building}`)));
    return [r.name, r.run_id, r.pieces, r.score, r.dropped_cells, open];
  });
  const caption = Object.assign(document.createElement("p"), { className: "muted",
    textContent: "Every compiled building on disk, including runs from `make pipeline`." });
  $("tab-gallery").replaceChildren(caption, table(["Building", "Run", "Pieces", "Score", "Dropped cells", ""], rows));
}

// Deep link to a compiled model: /?run=app-lowell-t1500-v0&building=lowell[&tab=gallery]
async function openFromURL() {
  const params = new URLSearchParams(location.search);
  if (params.get("tab")) document.querySelector(`[role=tab][data-tab="${params.get("tab")}"]`)?.click();
  if (!params.get("run") || !params.get("building")) return;
  $("building").value = params.get("building");
  $("viewer-msg").textContent = "Loading…";
  await show(await api(`/api/outputs/${encodeURIComponent(params.get("run"))}/${encodeURIComponent(params.get("building"))}`));
}

loadBuildings()
  .then(openFromURL)
  .catch(err => { $("log").textContent = `Could not load: ${err.message}`; });
loadGallery().catch(() => {});
