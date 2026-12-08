// (1.88.14) «Ottimizza poligoni»: a model whose material is «blended» but whose picture is opaque everywhere is drawn
// solid in the window of the comparison, as in the real-time view - it looked half transparent there (a character's
// jacket), solid in the scene. Fixture: blended_opaque.glb (a sphere, alpha of an opaque picture plugged in).
//   set WEB=<folder app\Simpler\web>   node tools\compare_opaque_view_check.js      → COMPAREOPAQUE_OK / COMPAREOPAQUE_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || '/tmp/lt/new'; const port = 9400 + Math.floor(Math.random() * 80);
const fix = path.join(__dirname, 'fixtures');
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  const f = u.startsWith('/fixtures/') ? path.join(fix, u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 900, height: 600 } }); const bad = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  try {
    await pg.goto(`http://localhost:${port}/compare.html?test=1&before=/fixtures/blended_opaque.glb&after=/fixtures/blended_opaque.glb`);
    await pg.waitForFunction(() => window.__cmp && window.__cmp.sides.before.model && window.__cmp.sides.after.model, null, { timeout: 60000 });
    const st = await pg.evaluate(() => ['before', 'after'].map((k) => { let r = null;
      window.__cmp.sides[k].model.traverse((o) => { if (o.isMesh && !r) r = { transparent: o.material.transparent, depthWrite: o.material.depthWrite, double: o.material.side === 2, map: !!o.material.map }; }); return r; }));
    console.log('COMPAREOPAQUE materials', JSON.stringify(st));
    st.forEach((m, i) => {
      if (!m || !m.map) bad.push(`side ${i}: no textured material`);
      else if (m.transparent || !m.depthWrite) bad.push(`side ${i}: an opaque picture drawn as a see-through material`);
      else if (!m.double) bad.push(`side ${i}: one face only`);
    });
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'COMPAREOPAQUE_FAIL: ' + bad.join('; ') : 'COMPAREOPAQUE_OK an opaque picture is drawn solid in the comparison, both faces, as in the view');
  await b.close(); srv.close();
});
