// (1.79.4) A library model closed again (its parts back into the model, drawn from its prototype) stays
// drawn while its prototype is prepared. Before, its pieces left the view at once and the model was gone until the
// prototype arrived - 34-40 s for a model of 37 M triangles changed in the scene. Here: a model of 3 pieces in the
// view; closed, its prototype takes the engine 4 s and then fails. Checks:
//   - KEPT: while the prototype is prepared the pieces are still drawn (in the scene), not pickable (not in the
//     list of objects of the view);
//   - GONE: once the prototype is over (here: failed) they leave the view.
//   node tools/closed_model_view_check.js <web folder>   → CLOSEDMODEL_OK / CLOSEDMODEL_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9820 + Math.floor(Math.random() * 60);
let t0 = 0;
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/api/paint/proto') {          // the engine prepares the prototype: 4 s, then it fails
    if (!t0) t0 = Date.now();
    r.writeHead(200, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
    r.end(JSON.stringify(Date.now() - t0 < 4000 ? { state: 'running' } : { state: 'error', error: 'test' })); return;
  }
  if (u.startsWith('/api/')) { r.writeHead(404, { 'Access-Control-Allow-Origin': '*' }); r.end(); return; }
  const f = u.startsWith('/fixtures/') ? path.join(__dirname, 'fixtures', u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
const bad = [];
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 320, height: 240 } });
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&alwaysDraw=1&engine=` + encodeURIComponent(`http://localhost:${port}/api/`) + '&glb=/fixtures/wind_tree.glb');
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    // the model open: a group with three pieces, each a node of the view
    await pg.evaluate(() => { const D = window.__dbg, T = D.THREE; const g = new T.Group(); g.name = 'M'; g.userData.simpler_id = 'M';
      for (let k = 0; k < 3; k++) { const m = new T.Mesh(new T.BoxGeometry(0.3, 0.3, 0.3), new T.MeshStandardMaterial()); m.position.x = k; m.userData.simpler_id = 'p' + k; g.add(m); D.byId.set('p' + k, m); }
      D.scene.add(g); D.byId.set('M', g); window.__model = g; });
    const state = () => pg.evaluate(() => { const g = window.__model, D = window.__dbg; let inScene = false; for (let p = g; p; p = p.parent) if (p === D.scene) inScene = true;
      return { inScene, pickable: ['p0', 'p1', 'p2'].filter((i) => D.byId.has(i)).length }; });
    // closed: the model is a library piece again (its placeholder, drawn from the prototype)
    // (as the app sends it: the structure, then the sync that puts the placeholder back)
    await pg.evaluate(() => { const D = window.__dbg;
      D.onMessage({ type: 'structure', objects: [{ id: 'M', parent: '', kind: 'group', isNew: false, pm: 'm_test', pr: true, pk: 'k_test' }], removed: [], closed: ['M'] });
      D.onMessage({ type: 'sync', objects: [{ id: 'M', kind: 'group', visible: true, matrix: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], pm: 'm_test', pr: true, parent: '', pg: false, pk: 'k_test' }] }); });
    await pg.waitForTimeout(1500);
    const during = await state();
    await pg.waitForTimeout(6000);
    const after = await state();
    console.log('while the prototype is prepared:', JSON.stringify(during), '- after:', JSON.stringify(after));
    if (!during.inScene) bad.push('KEPT: the model left the view while its prototype was prepared');
    if (during.pickable) bad.push(`KEPT: ${during.pickable} of its old pieces can still be picked`);
    if (after.inScene) bad.push('GONE: the old pieces stayed in the view after the prototype was over');
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'CLOSEDMODEL_FAIL ' + bad.join('; ') : 'CLOSEDMODEL_OK a closed model stays drawn until its prototype is ready');
  process.exit(bad.length ? 1 : 0);
});
