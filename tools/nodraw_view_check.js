// (1.88.186) A new object with nothing to draw does not make the whole view be prepared again: after an EEVEE image
// «Calcola la luce» puts a light probe in the scene (kind «probe»), and the view asked for a new export of all of it -
// 966 MB, 47 s of «Preparing the 3D view» after every image (app.log 13/12 23:00-23:02: «viewer asked for a new
// preparation: new probe …»). PROBE: a new probe gets a node, no reload asked. NODRAW: a new object of a kind with a
// shape that the engine found nothing to draw in (noDraw) gets a node too. SHAPE: a new mesh the view has not is still
// asked for (needReload). Fixture: floor_cube.glb.
//   set WEB=<folder app\Simpler\web>   node tools\nodraw_view_check.js      → NODRAWVIEW_OK / NODRAWVIEW_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || process.argv[2] || '/tmp/lt/new'; const port = 9700 + Math.floor(Math.random() * 80);
const fix = path.join(__dirname, 'fixtures');
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  const f = u.startsWith('/fixtures/') ? path.join(fix, u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 900, height: 600 } }); const bad = [], logs = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message)); pg.on('console', (m) => logs.push(m.text()));
  const reloads = (from) => logs.slice(from).filter((l) => l.includes('"needReload"'));
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&glb=/fixtures/floor_cube.glb`); await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    await pg.waitForTimeout(500);
    const list = await pg.evaluate(() => [...window.__dbg.byId.keys()].map((id) => ({ id, parent: '', kind: 'mesh', isNew: false })));
    const send = (objs) => pg.evaluate((objs) => window.__dbg.onMessage({ type: 'structure', objects: objs, removed: [], closed: [] }), objs);
    let from = logs.length;
    await send([...list, { id: 'probe01', parent: '', kind: 'probe', isNew: true }]); await pg.waitForTimeout(200);
    let has = await pg.evaluate(() => window.__dbg.byId.has('probe01'));
    console.log(`NODRAWVIEW probe: node ${has}, reloads asked ${reloads(from).length}`);
    if (!has || reloads(from).length) bad.push(`PROBE: a new light probe ${has ? 'got a node but' : 'got no node and'} the view asked to be prepared again (${reloads(from).length})`);
    from = logs.length;
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'noDraw', ids: ['curve01'] }));
    await send([...list, { id: 'probe01', parent: '', kind: 'probe', isNew: false }, { id: 'curve01', parent: '', kind: 'curve', isNew: true }]); await pg.waitForTimeout(200);
    has = await pg.evaluate(() => window.__dbg.byId.has('curve01'));
    console.log(`NODRAWVIEW nothing to draw: node ${has}, reloads asked ${reloads(from).length}`);
    if (!has || reloads(from).length) bad.push(`NODRAW: an object the engine has nothing to draw in made the view ask to be prepared again (${reloads(from).length})`);
    from = logs.length;
    await send([...list, { id: 'probe01', parent: '', kind: 'probe', isNew: false }, { id: 'curve01', parent: '', kind: 'curve', isNew: false }, { id: 'mesh99', parent: '', kind: 'mesh', isNew: true }]); await pg.waitForTimeout(200);
    console.log(`NODRAWVIEW new mesh: reloads asked ${reloads(from).length}`);
    if (reloads(from).length !== 1) bad.push(`SHAPE: a new mesh the view has not is not asked for (${reloads(from).length} reloads)`);
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'NODRAWVIEW_FAIL: ' + bad.join('; ') : 'NODRAWVIEW_OK: light probes and what has nothing to draw get a node, no new preparation of the view; a new shape is still asked for');
  await b.close(); srv.close();
});
