// usage: [STUDIO=/path/to/studio] node stats.js key...  -> JSON lines {key, pieces, colours, errors, floating, weak, ...}
global.window = global;
const S = process.env.STUDIO || require('path').resolve(__dirname, '../../../../../studio');
require(S + '/src/parts.js'); require(S + '/src/compile.js');
for (const k of process.argv.slice(2)) {
  const p = require(require('path').resolve(__dirname, '../../../../src/compiler/studio/programs', k + '.js'));
  const m = Compiler.compile(p.design), st = m.stats;
  const cols = new Set(m.parts.map(q => q.c));
  const weak = st.warnings.filter(w => /weak joints/.test(w.msg)).map(w => +w.msg.split(' ')[0])[0] || 0;
  const fl = st.errors.filter(e => e.kind === 'floating').reduce((a, e) => a + e.parts.length, 0);
  console.log(JSON.stringify({ key: k, title: p.title, pieces: st.pieces, colours: cols.size, errors: st.errors.length, floating: fl, weak, base: st.studs }));
}
