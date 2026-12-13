// (1.79.4) The file of the real-time view not read the first time («Failed to fetch»: a scene of 703 MB) is
// read again by itself. Before, the view stayed empty (with a big scene the old one was already freed) until
// «Redraw». Here the file of the view fails twice (503), then arrives. Checks:
//   - LOADED: the scene is in the view after the retries (its meshes), no error shown;
//   - LOGGED: every failed read is written in the log;
//   - GIVES UP: a file that never arrives ends with the error, as before (no endless retry).
//   node tools/view_load_retry_view_check.js <web folder>   → LOADRETRY_OK / LOADRETRY_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9760 + Math.floor(Math.random() * 60);
let fails = 0;
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/scene_flaky.glb') { if (fails < 2) { fails++; r.writeHead(503); r.end(); return; } }
  if (u === '/scene_never.glb') { r.writeHead(503); r.end(); return; }
  if (u.startsWith('/api/')) { r.writeHead(404, { 'Access-Control-Allow-Origin': '*' }); r.end(); return; }
  const f = u.startsWith('/scene_') ? path.join(__dirname, 'fixtures', 'wind_tree.glb')
    : u.startsWith('/fixtures/') ? path.join(__dirname, 'fixtures', u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
const bad = [];
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 320, height: 240 } });
  const posts = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  pg.on('console', (m) => { const t = m.text(); if (t.startsWith('[to host]')) posts.push(t); });
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&alwaysDraw=1&engine=` + encodeURIComponent(`http://localhost:${port}/api/`) + '&glb=/fixtures/wind_tree.glb');
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    const meshes = () => pg.evaluate(() => { let n = 0; window.__dbg.scene.traverse((o) => { if (o.isMesh && o.geometry && o.geometry.attributes.position && o.geometry.attributes.position.count > 100) n++; }); return n; });
    const before = await meshes();
    // a big scene (the old one freed first), its file failing twice
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'load', url: '/scene_flaky.glb', big: true }));
    await pg.waitForTimeout(9000);
    const after = await meshes();
    const errs = posts.filter((t) => t.includes('"type":"error"'));
    const logs = posts.filter((t) => t.includes('scene not read'));
    console.log(`meshes at first ${before}, after the retries ${after}; failed reads in the log ${logs.length}; errors shown ${errs.length}`);
    if (after < before) bad.push(`LOADED: the view lost the scene after the file failed twice (${after} of ${before} meshes)`);
    if (errs.length) bad.push('LOADED: an error was shown although the file arrived');
    if (logs.length < 2) bad.push(`LOGGED: ${logs.length} failed reads in the log (2 expected)`);
    posts.length = 0;
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'load', url: '/scene_never.glb', big: true }));
    await pg.waitForTimeout(9000);
    const errs2 = posts.filter((t) => t.includes('"type":"error"'));
    console.log(`a file that never arrives: errors shown ${errs2.length}, failed reads in the log ${posts.filter((t) => t.includes('scene not read')).length}`);
    if (errs2.length !== 1) bad.push(`GIVES UP: a file that never arrives gave ${errs2.length} errors (1 expected)`);
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'LOADRETRY_FAIL ' + bad.join('; ') : 'LOADRETRY_OK the file of the view is read again when it fails');
  process.exit(bad.length ? 1 : 0);
});
