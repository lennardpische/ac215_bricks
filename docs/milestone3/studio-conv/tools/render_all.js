// Render programs one at a time through the real Brick Studio viewer (studio/tools/shot.js, RENDER_SLOTS=1).
//   STUDIO_URL=http://localhost:8802/ node render_all.js PROG_DIR SHOTS_DIR [key,key,...]
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const STUDIO = process.env.STUDIO || [path.resolve(__dirname, '../../../../../studio'), path.join(require('os').homedir(), 'Library/CloudStorage/OneDrive-Personal/Desktop/Harvard/ConstructAI/studio')].find(d => fs.existsSync(d));
const [PROG, SHOTS, only] = process.argv.slice(2);
fs.mkdirSync(SHOTS, { recursive: true });
const EVAL = fs.readFileSync(path.resolve(__dirname, '../../compare/tools/viewport-eval.js'), 'utf8');
const keys = only ? only.split(',') : fs.readdirSync(PROG).filter(x => x.endsWith('.js')).map(x => x.slice(0, -3));
for (const k of keys) {
  const out = path.resolve(SHOTS, k + '.png');
  try {
    const o = execFileSync('node', ['tools/shot.js', `only=${k}&model=show:m3-${k}`, out, '1000', '1000', '2500'],
      { cwd: STUDIO, env: Object.assign({}, process.env, { RENDER_SLOTS: '1', EVAL, STUDIO_URL: process.env.STUDIO_URL || 'http://localhost:8802/' }), encoding: 'utf8', timeout: 240000 });
    console.log(k, 'ok', o.split('\n').filter(l => /error/i.test(l)).slice(0, 2).join(' | '));
  } catch (e) { console.log(k, 'FAILED', e.message.slice(0, 300), (e.stdout || '') + (e.stderr || '').slice(0, 300)); }
}
