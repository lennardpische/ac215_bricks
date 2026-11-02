// Convert every BrickSpec input in IN_DIR to a studio program in OUT_DIR (+ stats.jsonl), compiling each once more
// with the studio engine for the numbers.   node convert_all.js IN_DIR OUT_DIR [prefix]
const fs = require('fs'), path = require('path');
const SS = require('../../../../src/compiler/js/spec_studio.js');
const { Compiler } = require('../../../../src/compiler/studio/engine/index.js');
const [IN, OUT, prefix = ''] = process.argv.slice(2);
fs.mkdirSync(OUT, { recursive: true });
const stats = [];
for (const f of fs.readdirSync(IN).filter(x => x.endsWith('.json')).sort()) {
  const key = prefix + f.replace(/\.json$/, '').replace(/\.spec$/, '');
  const input = JSON.parse(fs.readFileSync(path.join(IN, f), 'utf8'));
  const t = Date.now();
  const r = SS.convert(input, { key });
  if (r.errors.length) { console.log(key, 'SPEC ERRORS', r.errors.slice(0, 2)); stats.push({ key, errors: r.errors }); continue; }
  fs.writeFileSync(path.join(OUT, key + '.js'), r.source);
  const m = Compiler.compile(r.program.design);
  const s = { key, name: input.name, pieces: m.stats.pieces, errors: m.stats.errors.map(e => e.msg).slice(0, 2), nerr: m.stats.errors.length,
    weak: (m.stats.warnings.find(w => w.kind === 'weak') || {}).msg || '', mps: r.info.mps, base: r.info.base, style: r.info.style, warnings: r.warnings, ms: Date.now() - t };
  stats.push(s);
  console.log(key.padEnd(22), String(s.pieces).padStart(5), 'pcs', s.nerr ? 'ERR ' + s.errors[0].slice(0, 90) : 'ok', '| mps', s.mps, 'base', s.base.join('x'), s.style.material, s.style.windows, s.style.setting, s.ms + 'ms');
}
fs.writeFileSync(path.join(OUT, 'stats.jsonl'), stats.map(s => JSON.stringify(s)).join('\n') + '\n');
