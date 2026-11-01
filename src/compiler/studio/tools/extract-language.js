// Regenerates studio/LANGUAGE.md and studio/api.json from Brick Studio's prompt text (the `const DSL = \`...\`` block
// in studio/src/claude.js, the design-language reference the app sends to Claude).
//
//   node studio/tools/extract-language.js /path/to/ConstructAI/studio/src/claude.js
//
// LANGUAGE.md = a short header + the DSL text verbatim. api.json = every B.* function in it with its first signature,
// the section it is listed under and the rest of its line as a one-line summary.
"use strict";
const fs = require("node:fs");
const path = require("node:path");

const src = process.argv[2];
if (!src || !fs.existsSync(src)) { console.error("usage: node extract-language.js <studio/src/claude.js>"); process.exit(2); }
const text = fs.readFileSync(src, "utf8");
const start = text.indexOf("const DSL = `");
if (start < 0) { console.error("no `const DSL = \\`` in " + src); process.exit(1); }
const bodyStart = start + "const DSL = `".length, end = text.indexOf("\n`;", bodyStart);
// evaluate the template literal (it has escaped backticks and no ${} substitutions)
const raw = text.slice(bodyStart, end + 1);
if (raw.includes("${")) { console.error("DSL text has ${} substitutions; extract by hand"); process.exit(1); }
const DSL = Function("return `" + raw + "`;")().trim() + "\n";

const out = path.join(__dirname, "..");
const today = new Date().toISOString().slice(0, 10);
const header = `# Brick Studio design language (engine studio)

The reference for writing a studio program, copied verbatim from Brick Studio's prompt text (\`studio/src/claude.js\`,
\`const DSL\`) on ${today} by \`studio/tools/extract-language.js\`. Do not edit by hand: regenerate.
Machine-readable list of the \`B.*\` functions: \`api.json\` (same folder).

**Program file for the compiler** (\`src/compiler/studio/programs/<key>.js\`, or any file passed with \`--program\`):

\`\`\`js
module.exports = {
  key: 'my-building',            // the output folder name (with --program the file name is used)
  title: 'My Building',
  design(B, Math) {              // the body below is the design language
    B.title('My Building');
    B.base(32, 32, 'green');
    B.box(8, 8, 16, 16, 0, 12, 'tan');
    B.gable(8, 8, 16, 16, 12, 'darkred', { axis: 'x' });
  },
};
\`\`\`

\`compiler pipeline --engine studio --program my-building.js --run-id r1\` writes model.json, validation.json, the .ldr and
the parts list. Where the text below says "tools/test.js --lively", the compiler's equivalent is validation.json's
\`lively\` object (src/compiler/studio/lively.js, the same code).

---

`;
fs.writeFileSync(path.join(out, "LANGUAGE.md"), header + DSL);

// api.json: B.* functions with signatures
function sig(line, at) {          // balanced parens from the "(" at index at
  let depth = 0;
  for (let i = at; i < line.length; i++) {
    if (line[i] === "(") depth++;
    else if (line[i] === ")") { depth--; if (!depth) return { s: line.slice(at, i + 1), end: i + 1 }; }
  }
  return { s: line.slice(at) + " ...", end: line.length };
}
const fns = [], seen = new Set();
let section = "", prev = "";
const clean = t => t.replace(/^[\s:;,./]+/, "").replace(/^\(alias [^)]*\)\s*:?\s*/, "").replace(/[\s;,/]+$/, "").trim();
for (const line of DSL.split("\n")) {
  // a section title is an unindented, capitalised line after a blank line ("Volumes (filled with voxels ...)")
  if (prev.trim() === "" && /^[A-Z]/.test(line)) section = line.replace(/\s*[(.:].*$/, "").trim();
  prev = line;
  if (!line.startsWith("- ")) continue;
  const re = /B\.([A-Za-z]\w*)\(/g; let m; const found = [];
  while ((m = re.exec(line))) {
    const g = sig(line, m.index + m[0].length - 1);
    const pre = line.slice(Math.max(0, m.index - 20), m.index).match(/const (\w+) = $/);
    found.push({ name: m[1], signature: (pre ? `const ${pre[1]} = ` : "") + "B." + m[1] + g.s, start: pre ? m.index - pre[0].length : m.index, end: g.end });
    re.lastIndex = g.end;
  }
  if (!found.length) continue;
  const tail = clean(line.slice(found[found.length - 1].end));
  found.forEach((f, i) => {
    if (seen.has(f.name)) return;
    seen.add(f.name);
    let summary = clean(line.slice(f.end, i + 1 < found.length ? found[i + 1].start : line.length));
    if (!summary) summary = tail;
    fns.push({ name: "B." + f.name, signature: f.signature, section, summary: summary.length > 200 ? summary.slice(0, 197) + "..." : summary });
  });
}
fs.writeFileSync(path.join(out, "api.json"), JSON.stringify({ source: "studio/src/claude.js const DSL", extracted: today, count: fns.length, functions: fns }, null, 2) + "\n");
console.log(`wrote LANGUAGE.md (${DSL.length} chars) and api.json (${fns.length} B.* functions)`);
