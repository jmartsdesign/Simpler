// (1.88.228 / 1.79.4) Opening a project: the old scene leaves the view at once (16/12: «è molto fastidioso vedere la
// vecchia scena mentre si carica la nuova»). A scene in the view, then as the app sends them:
//   - EMPTY: «openStart»: no object of the old scene is left in the view, and the view is covered;
//   - READ:  «load» of the new scene: when it is read the cover goes and its objects are there;
//   - END:   «openStart» then «openEnd» with no reading on the way (the open failed before): the cover goes.
//   node tools/open_clear_view_check.js <web folder>   → OPENCLEARVIEW_OK / OPENCLEARVIEW_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9880 + Math.floor(Math.random() * 60);
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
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
    const state = () => pg.evaluate(() => { const D = window.__dbg, el = document.getElementById('opening');
      let meshes = 0; D.scene.traverse((o) => { if (o.isMesh && o.userData && o.userData.simpler_id) meshes++; });
      return { ids: D.byId.size, meshes, covered: !!el && getComputedStyle(el).display !== 'none' }; });
    const before = await state();
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'openStart' }));
    const opening = await state();
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'load', url: '/fixtures/wind_tree.glb' }));
    await pg.waitForFunction(() => window.__dbg.byId.size > 0, null, { timeout: 60000 });
    await pg.waitForTimeout(300);
    const read = await state();
    await pg.evaluate(() => { window.__dbg.onMessage({ type: 'openStart' }); window.__dbg.onMessage({ type: 'openEnd' }); });
    const ended = await state();
    console.log('before', JSON.stringify(before), 'openStart', JSON.stringify(opening), 'read', JSON.stringify(read), 'openEnd', JSON.stringify(ended));
    if (before.ids === 0) bad.push('the scene of the test was not read');
    if (opening.ids !== 0 || opening.meshes !== 0 || !opening.covered) bad.push('EMPTY: the old scene is still in the view (or the view is not covered) at openStart');
    if (read.ids === 0 || read.covered) bad.push('READ: the new scene read, the view still covered (or empty)');
    if (ended.covered) bad.push('END: openEnd without a reading leaves the view covered');
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'OPENCLEARVIEW_FAIL ' + bad.join('; ') : 'OPENCLEARVIEW_OK the old scene leaves the view at openStart, the cover goes when the new one is read');
  process.exit(bad.length ? 1 : 0);
});
