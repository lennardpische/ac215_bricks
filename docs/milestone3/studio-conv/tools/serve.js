// Overlay server for the studio-conv review (after docs/milestone3/compare/tools/serve.js): serves studio/ read-only
// and injects every program in PROG (default: generated programs dir) as showcase models 'm3-<key>'.
//   STUDIO=/path/to/studio PROG=/path/to/programs PORT=8802 node serve.js
const http = require('http'), fs = require('fs'), path = require('path');
const ROOT = process.env.STUDIO || [path.resolve(__dirname, '../../../../../studio'), path.join(require('os').homedir(), 'Library/CloudStorage/OneDrive-Personal/Desktop/Harvard/ConstructAI/studio')].find(d => fs.existsSync(d));
const PROG = path.resolve(process.env.PROG || path.join(__dirname, 'programs'));
const TYPES = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.png': 'image/png', '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  if (u.startsWith('/m3prog/')) {
    const k = path.basename(u, '.js'), f = path.join(PROG, k + '.js');
    if (!fs.existsSync(f)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'content-type': 'text/javascript' });
    return res.end('(function(){var module={exports:{}};' + fs.readFileSync(f, 'utf8') + '\nvar p=module.exports;window.SHOWCASE.push(Object.assign({},p,{id:"m3-"+"' + k + '",v:1}));})();');
  }
  const f = path.join(ROOT, u === '/' ? 'index.html' : u);
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  let body = fs.readFileSync(f);
  if (u === '/') {
    // only the requested model's script (?only=key) keeps page load fast; else all
    const only = new URL(req.url, 'http://x').searchParams.get('only');
    const files = fs.readdirSync(PROG).filter(x => x.endsWith('.js') && (!only || x === only + '.js'));
    const tags = files.map(x => '<script src="/m3prog/' + x + '"></script>').join('');
    body = body.toString().replace('<script src="src/app.js"></script>', tags + '<script src="src/app.js"></script>');
  }
  res.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); res.end(body);
}).listen(+process.env.PORT || 8802, () => console.log('studio-conv overlay on ' + (+process.env.PORT || 8802) + ', programs from ' + PROG));
