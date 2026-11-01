// Overlay server: serves studio/ read-only and injects src/compiler/studio/programs/*.js as showcase models 'm3-<key>'.
const http = require('http'), fs = require('fs'), path = require('path');
const ROOT = process.env.STUDIO || require('path').resolve(__dirname, '../../../../../studio'), PROG = require('path').resolve(__dirname, '../../../../src/compiler/studio/programs');
const TYPES = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.png': 'image/png', '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split('?')[0]);
  if (u.startsWith('/m3prog/')) {
    const k = path.basename(u, '.js'), src = fs.readFileSync(path.join(PROG, k + '.js'), 'utf8');
    res.writeHead(200, { 'content-type': 'text/javascript' });
    return res.end('(function(){var module={exports:{}};' + src + '\nvar p=module.exports;window.SHOWCASE.push(Object.assign({},p,{id:"m3-"+p.key,v:1}));})();');
  }
  let f = path.join(ROOT, u === '/' ? 'index.html' : u);
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  let body = fs.readFileSync(f);
  if (u === '/' ) {
    const tags = fs.readdirSync(PROG).filter(x => x.endsWith('.js')).map(x => '<script src="/m3prog/' + x + '"></script>').join('');
    body = body.toString().replace('<script src="src/app.js"></script>', tags + '<script src="src/app.js"></script>');
  }
  res.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); res.end(body);
}).listen(+process.env.PORT || 8801, () => console.log('overlay on 8801'));
