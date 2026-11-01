// Prints the compiler's built-in massing programs (js/massing.js BUILDINGS) as program files, the format
// the generator's LLM writes (src/compiler/js/ENCODING.md "Program files"). Used as few-shot examples.
//   node massing_examples.js <path/to/massing.js> [key,key,...]
// Output: JSON [{key, name, city, site, source}] on stdout. Read-only; never writes files.
"use strict";
const M = require(process.argv[2]);
const want = process.argv[3] ? process.argv[3].split(",") : Object.keys(M.BUILDINGS);
const PRIMS = Object.keys(M.primitives).join(", ");

// Object literal source for a value: functions keep their own text (method shorthand stays shorthand).
function lit(v, indent) {
  const pad = " ".repeat(indent);
  if (typeof v === "function") return v.toString();
  if (Array.isArray(v) || v === null || typeof v !== "object") return JSON.stringify(v);
  const rows = Object.entries(v).map(([k, x]) => {
    if (typeof x === "function") {
      const src = x.toString();
      // `facade(b, ctx) {...}` is method shorthand; arrows and `function` need `key: `.
      const shorthand = src.startsWith(k + "(") || src.startsWith(k + " (");
      return pad + "  " + (shorthand ? src : `${k}: ${src}`);
    }
    return pad + "  " + `${k}: ${lit(x, indent + 2)}`;
  });
  return "{\n" + rows.join(",\n") + "\n" + pad + "}";
}

const out = [];
for (const key of want) {
  const b = M.BUILDINGS[key];
  if (!b) continue;
  const source = [
    `// ${b.name} (${b.city || ""}): built-in program from src/compiler/js/massing.js, as a program file.`,
    `module.exports = (api) => {`,
    `  const { ${PRIMS} } = api.primitives;`,
    `  const DEG = Math.PI / 180;`,
    `  return ${lit(b, 2)};`,
    `};`,
    ``
  ].join("\n");
  out.push({ key, name: b.name, city: b.city || "", site: b.site, source });
}
console.log(JSON.stringify(out));
