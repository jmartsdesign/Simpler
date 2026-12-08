// (1.88.104, viewer.js aeMeasure) The real-time view corrects its own exposure: with the exposure of the engine one stop
// higher (AE.base +1) the view measures its frame and comes back to the exposure it had settled on (within half a
// stop), and then stays (no change under a quarter of a stop). It only darkens (AE.MAX 0).
//   node tools/realtime_autoexposure_check.js <web folder>   → RTAUTOEXP_OK / RTAUTOEXP_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9700 + Math.floor(Math.random() * 80);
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
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&ae=1&alwaysDraw=1&glb=/fixtures/wind_tree.glb&engine=${encodeURIComponent(`http://localhost:${port}/api/`)}`);
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    await pg.waitForTimeout(1500);
    const mean = () => pg.evaluate(() => {
      const c = document.querySelector('canvas'); const t = document.createElement('canvas'); t.width = 64; t.height = 36;
      const x = t.getContext('2d'); x.drawImage(c, 0, 0, 64, 36); const d = x.getImageData(0, 0, 64, 36).data;
      let s = 0, n = 0; for (let i = 0; i < d.length; i += 4) { if (d[i + 3] === 0) continue; s += (d[i] + d[i + 1] + d[i + 2]) / 765; n++; } return n ? s / n : 0;
    });
    const has = await pg.evaluate(() => !!window.__dbg.AE);
    if (!has) bad.push('the view has no automatic exposure (AE)');
    else {
      await pg.waitForTimeout(4000);                  // (settled on the fixture first)
      const before = await mean();
      const off0 = await pg.evaluate(() => window.__dbg.AE.off);
      const tot0 = await pg.evaluate(() => Math.log2(window.__dbg.renderer.toneMappingExposure));
      await pg.evaluate(() => { window.__dbg.AE.base += 1; window.__dbg.aeExposure(); });
      await pg.waitForTimeout(300);
      const white = await mean();
      await pg.waitForTimeout(5000);
      const after = await mean();
      const off = await pg.evaluate(() => window.__dbg.AE.off);
      const tot = await pg.evaluate(() => Math.log2(window.__dbg.renderer.toneMappingExposure));
      console.log(JSON.stringify(await pg.evaluate(() => ({ p: window.__dbg.AE.points, m: window.__dbg.AE.mean, n: window.__dbg.AE.n, exp: window.__dbg.renderer.toneMappingExposure }))));
      console.log(`mean before ${before.toFixed(3)} (off ${off0.toFixed(2)}), +1 EV ${white.toFixed(3)}, after ${after.toFixed(3)} (off ${off.toFixed(2)})`);
      if (!(white > before + 0.03)) bad.push(`+1 EV did not brighten the view (${before.toFixed(3)} -> ${white.toFixed(3)})`);
      if (!(off < off0 - 0.5)) bad.push(`the exposure was not corrected: off ${off0.toFixed(2)} -> ${off.toFixed(2)}`);
      if (!(Math.abs(tot - tot0) < 0.5)) bad.push(`not back to its exposure: ${tot0.toFixed(2)} -> ${tot.toFixed(2)} stops`);
      if (!(after < white - 0.02)) bad.push(`the view stayed bright: ${white.toFixed(3)} -> ${after.toFixed(3)}`);
      const n0 = await pg.evaluate(() => window.__dbg.AE.n);
      await pg.waitForTimeout(2000);
      const n1 = await pg.evaluate(() => window.__dbg.AE.n);
      if (n1 - n0 > 1) bad.push(`still changing when settled: ${n1 - n0} corrections in 2 s`);
    }
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'RTAUTOEXP_FAIL ' + bad.join('; ') : 'RTAUTOEXP_OK the real-time view brings a too bright exposure back towards middle grey and then stays');
  process.exit(bad.length ? 1 : 0);
});
