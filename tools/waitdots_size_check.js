// (1.79.4, from DEV 1.80.83, viewer.js waitDotMatrix) The green cones of the pieces of a distribution whose model is still
// arriving: always the same size on the screen (4% of the height of the view), not 25 × 40 cm in the world - over pieces
// of 2 cm seen from close a cone filled the view. Checked at 8 cm, 50 cm, 3 m and 20 m from the camera.
//   node tools/waitdots_size_check.js <web folder>   → WAITDOTS_OK / WAITDOTS_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9860 + Math.floor(Math.random() * 80);
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u.startsWith('/api/')) { r.writeHead(404, { 'Access-Control-Allow-Origin': '*' }); r.end(); return; }
  const f = u.startsWith('/fixtures/') ? path.join(__dirname, 'fixtures', u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 640, height: 360 } }); const bad = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&alwaysDraw=1&glb=/fixtures/wind_tree.glb&engine=${encodeURIComponent(`http://localhost:${port}/api/`)}`);
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    const r = await pg.evaluate(() => {
      const D = window.__dbg, T = D.THREE;
      if (typeof D.waitDotMatrix !== 'function') return null;
      const out = [];
      for (const dist of [0.08, 0.5, 3, 20]) {
        D.camera.position.set(0, -dist, 0); D.camera.lookAt(0, 0, 0); D.camera.updateMatrixWorld(true);
        const m = D.waitDotMatrix(new T.Matrix4().makeTranslation(0, 0, 0));
        const s = new T.Vector3(); m.decompose(new T.Vector3(), new T.Quaternion(), s);
        const view = 2 * dist * Math.tan(T.MathUtils.degToRad(D.camera.fov) / 2);
        out.push({ dist, h: s.z / view });
      }
      return out;
    });
    console.log(JSON.stringify(r));
    if (!r) bad.push('no waitDotMatrix to check');
    else for (const x of r) if (Math.abs(x.h - 0.04) > 0.002) bad.push(`at ${x.dist} m the cone is ${(x.h * 100).toFixed(1)}% of the view (4% wanted)`);
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'WAITDOTS_FAIL ' + bad.join('; ') : 'WAITDOTS_OK the waiting cones are 4% of the view at any distance');
  process.exit(bad.length ? 1 : 0);
});
