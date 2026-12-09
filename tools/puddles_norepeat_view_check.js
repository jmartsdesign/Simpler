// (1.88.120, viewer.js WET_SURFACE, rain.py PUD_NS) The puddles of the real-time view no longer repeat every «Dimensione»
// metres, as in the path tracing: two layings of the map turned apart, their mean made even again. Checks, from
// straight above over a white plane 10 tiles wide (Dimensione 0 = 2.5 m), puddles 50 %, a puddle map made here (smooth,
// repeating, every value as common as any other - as the engine's):
//   - the shaders compile;
//   - the picture against itself moved by one tile: correlation under 0.5 (before: ~1);
//   - the share of the ground under water within 0.06 of the share the map gives (the amount asked).
//   node tools/puddles_norepeat_view_check.js <web folder>   → PUDVIEW_OK / PUDVIEW_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9800 + Math.floor(Math.random() * 60);
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u.startsWith('/api/')) { r.writeHead(404, { 'Access-Control-Allow-Origin': '*' }); r.end(); return; }
  const f = u.startsWith('/fixtures/') ? path.join(__dirname, 'fixtures', u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
const bad = [];
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const R = 300;
  const pg = await b.newPage({ viewport: { width: R, height: R } });
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  pg.on('console', (m) => { const t = m.text(); if (/Shader Error|ERROR: 0:/.test(t)) bad.push('shader: ' + t.slice(0, 300)); });
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&alwaysDraw=1&glb=/fixtures/wind_tree.glb`);
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    const info = await pg.evaluate(() => { const D = window.__dbg, T = D.THREE; if (D.root) D.root.visible = false;
      // the puddle map: smooth, repeating every 256 pixels (whole waves), made even (ranks)
      const N = 256, v = new Float32Array(N * N);
      let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
      const waves = []; for (let k = 0; k < 40; k++) { const fx = Math.floor(rnd() * 9) - 4, fy = Math.floor(rnd() * 9) - 4; if (fx || fy) waves.push([fx, fy, rnd() * 6.283, 1 / Math.hypot(fx, fy)]); }
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { let s = 0; for (const [fx, fy, ph, a] of waves) s += a * Math.cos(6.2832 * (fx * x + fy * y) / N + ph); v[y * N + x] = s; }
      const idx = Array.from(v.keys()).sort((i, j) => v[i] - v[j]);
      const data = new Uint8Array(N * N * 4); idx.forEach((i, r) => { const g = Math.round(255 * r / (N * N - 1)); data[i * 4] = data[i * 4 + 1] = data[i * 4 + 2] = g; data[i * 4 + 3] = 255; });
      let over = 0; for (let i = 0; i < N * N; i++) if (data[i * 4] / 255 > 1 - 0.55 * 0.5) over++;
      const tex = new T.DataTexture(data, N, N); tex.wrapS = tex.wrapT = T.RepeatWrapping; tex.magFilter = T.LinearFilter;
      tex.minFilter = T.LinearMipmapLinearFilter; tex.generateMipmaps = true; tex.needsUpdate = true;
      const tile = 2.5, K = 10;
      const pl = new T.Mesh(new T.PlaneGeometry(K * tile * 1.6, K * tile * 1.6), new T.MeshStandardMaterial({ color: 0xcccccc, roughness: 0.9 }));
      pl.material.name = 'Ground'; pl.position.set(0.37, 0.21, 0); D.scene.add(pl);
      D.onMessage({ type: 'rainPreview', mode: 'sky', rain: { wet: 0, puddles: 0.5, size: 0, look: 0, drop: false, outdoor: false }, snow: null });
      D.WET.u.wetMap.value = tex;
      const c = D.camera; c.up.set(0, 1, 0); c.position.set(0.37, 0.21, 40); c.lookAt(0.37, 0.21, 0);
      c.fov = 2 * Math.atan((K * tile / 2) / 40) * 180 / Math.PI; c.aspect = 1; c.near = 1; c.far = 200; c.updateProjectionMatrix();
      if (D.controls && D.controls.target) D.controls.target.set(0.37, 0.21, 0);
      return { share: over / (N * N), hasWet: !!D.WET.on };
    });
    await pg.waitForTimeout(5000);
    // only the picture: the bars and buttons over it hidden
    await pg.evaluate(() => { for (const el of document.querySelectorAll('body *')) if (el.tagName !== 'CANVAS' && !el.querySelector('canvas')) el.style.visibility = 'hidden'; });
    await pg.waitForTimeout(500);
    const buf = await pg.screenshot({ type: 'png' }); if (process.env.PUD_SHOT) fs.writeFileSync(process.env.PUD_SHOT, buf); const s = buf.toString('base64');
    const px = await pg.evaluate(async (s) => { const img = new Image(); img.src = 'data:image/png;base64,' + s; await img.decode();
      const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
      return Array.from(x.getImageData(0, 0, c.width, c.height).data); }, s);
    const W = R, a = new Float64Array(W * W);
    for (let i = 0; i < W * W; i++) a[i] = (px[i * 4] + px[i * 4 + 1] + px[i * 4 + 2]) / 3;
    const lag = W / 10;
    const corr = (dx, dy) => { const xs = [], ys = [];
      for (let y = 0; y < W - dy; y++) for (let x = 0; x < W - dx; x++) { xs.push(a[y * W + x]); ys.push(a[(y + dy) * W + x + dx]); }
      const m = (v) => v.reduce((p, q) => p + q, 0) / v.length, mx = m(xs), my = m(ys);
      let sxy = 0, sxx = 0, syy = 0; for (let i = 0; i < xs.length; i++) { const p = xs[i] - mx, q = ys[i] - my; sxy += p * q; sxx += p * p; syy += q * q; }
      return sxy / Math.sqrt(Math.max(1e-12, sxx * syy)); };
    const cx = corr(lag, 0), cy = corr(0, lag);
    const sorted = Array.from(a).sort((p, q) => p - q), thr = 0.5 * (sorted[Math.floor(0.05 * a.length)] + sorted[Math.floor(0.95 * a.length)]);
    const share = a.filter((v) => v < thr).length / a.length, spread = sorted[Math.floor(0.95 * a.length)] - sorted[Math.floor(0.05 * a.length)];
    console.log(`correlation one tile away: x ${cx.toFixed(3)} y ${cy.toFixed(3)}; under water ${share.toFixed(3)} (the map: ${info.share.toFixed(3)}), contrast ${spread.toFixed(1)}`);
    if (!info.hasWet) bad.push('the rain did not turn on in the view');
    if (!(spread > 20)) bad.push(`no puddles to see (contrast ${spread.toFixed(1)})`);
    if (Math.max(cx, cy) > 0.5) bad.push(`the puddles repeat every tile (correlation ${Math.max(cx, cy).toFixed(2)})`);
    if (Math.abs(share - info.share) > 0.06) bad.push(`the share under water changed: ${share.toFixed(3)} against ${info.share.toFixed(3)}`);
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'PUDVIEW_FAIL ' + bad.join('; ') : 'PUDVIEW_OK the puddles of the view do not repeat, as much ground under water');
  process.exit(bad.length ? 1 : 0);
});
