// (1.88.127) The pictures of a material of Simpler reach the real-time view a moment after the material (loadImage: the
// engine sends the file): a copy of the material made meanwhile must get them too. Before, the copy kept no picture
// and the object was drawn white for good - the people of a path in the rain (Luca's storefront, 10/12: the copies of
// wetMovers and of the dry places of the rain are made at once, the pictures came 0.3 s later). The same for any copy
// (clone) of such a material.
// Here: a plane with a red picture, moving in the animation, in the rain; its material of Simpler arrives, a new bake
// right after (as the engine sends it), the picture is served 1.5 s late. Checks:
//   - the material drawn on the plane has the picture, and the plane is red in the view;
//   - a copy of the material made before the picture arrived gets it too.
//   node tools/async_maps_clone_view_check.js <web folder>   → ASYNCMAPS_OK / ASYNCMAPS_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9700 + Math.floor(Math.random() * 60);
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (u === '/api/texture') {        // the engine: the picture, late
    setTimeout(() => { r.writeHead(200, { 'Content-Type': 'image/svg+xml', 'Access-Control-Allow-Origin': '*' });
      r.end('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" fill="rgb(200,20,20)"/></svg>'); }, 1500);
    return;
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
  pg.on('console', (m) => { const t = m.text(); if (/Shader Error|ERROR: 0:/.test(t)) bad.push('shader: ' + t.slice(0, 300)); });
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&alwaysDraw=1&engine=` + encodeURIComponent(`http://localhost:${port}/api/`) + '&glb=/fixtures/wind_tree.glb');
    await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    await pg.evaluate(() => { const D = window.__dbg, T = D.THREE; if (D.root) D.root.visible = false;
      const mat = new T.MeshStandardMaterial({ color: 0xffffff, roughness: 0.6 }); mat.name = 'Paint';
      const w = new T.Mesh(new T.PlaneGeometry(2, 2), mat); w.position.set(0, 0, 1); w.rotation.x = Math.PI / 2; w.updateMatrixWorld(true);
      D.scene.add(w); D.byId.set('mv1', w);
      D.camera.position.set(0, -2.2, 1); D.orbit.target.set(0, 0, 1); D.orbit.update();
      D.onMessage({ type: 'rainPreview', mode: 'sky', rain: { wet: 0.9, puddles: 0, drop: false, beads: false, beadAmount: 0, beadSize: 1, beadBig: 0.5, beadRivul: 0, beadFilm: 0.5, outdoor: true }, snow: null }); });
    await pg.waitForTimeout(3000);
    const n = 10, f = [];
    for (let k = 0; k < n; k++) f.push(0.02 * k, 0, 1, Math.sin(Math.PI / 4), 0, 0, Math.cos(Math.PI / 4));
    const hasAnim = await pg.evaluate(() => typeof window.__dbg.wetMovers === 'function');   // (the official version: no animation)
    const bake = () => hasAnim && pg.evaluate((f) => window.__dbg.onMessage({ type: 'anim', on: true, fps: 25, frames: 10, frame: 0, tracks: {}, camera: [],
      bake: { tracks: { mv1: { f, s: [1, 1, 1] } } } }), f);
    await bake();
    await pg.waitForTimeout(1500);
    const p = { name: 'Paint', color: [0.8, 0.8, 0.8], metallic: 0, roughness: 0.6, transmission: 0, ior: 1.5, alpha: 1, emission: [0, 0, 0], emissionStrength: 0, coat: 0,
      textured: false, maps: { color: { image: 'red.png', channel: '', invert: false, strength: 1, color: true, scale: 1, rev: 'a1' } },
      uv: { mode: 'uv', scale: 1, stretch: [1, 1], rotation: 0, offset: [0, 0] }, simpler: true, rev: 'r1' };
    // the material of Simpler, a new bake at once (its copies made before the picture), and a copy taken by hand
    const early = await pg.evaluate((p) => { const D = window.__dbg; D.onMessage({ type: 'materials', items: [{ id: 'mv1', slots: [Object.assign({ old: 'Paint' }, p)] }] });
      const m = D.byId.get('mv1').material; window.__early = m.clone();
      if (D.wetMovers) D.wetMovers();     // (the moving objects get their copies now, as at a new bake)
      return [m.type, !!m.map]; }, p);
    await pg.waitForTimeout(6000);
    const st = await pg.evaluate(() => { const D = window.__dbg, w = D.byId.get('mv1'); return { drawn: w.material.type, map: !!w.material.map, copyMap: !!window.__early.map, wetCopy: !!(w.material.userData && w.material.userData.wetMovU) }; });
    if (process.env.SHOT) await pg.screenshot({ path: process.env.SHOT });
    const px = await (async () => { const s = (await pg.screenshot({ type: 'png' })).toString('base64');
      return pg.evaluate(async (s) => { const img = new Image(); img.src = 'data:image/png;base64,' + s; await img.decode();
        const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const x = c.getContext('2d'); x.drawImage(img, 0, 0);
        const d = x.getImageData(30, 110, 40, 30).data; let r = 0, g = 0, bl = 0; for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; bl += d[i + 2]; }
        const k = d.length / 4; return [r / k, g / k, bl / k].map((v) => Math.round(v)); }, s); })();
    console.log('before the picture:', JSON.stringify(early), '- after:', JSON.stringify(st), '- colour of the plane', JSON.stringify(px));
    if (!st.map) bad.push(`the plane is drawn without its picture (${st.drawn}${st.wetCopy ? ', the copy of the moving objects' : ''})`);
    if (!st.copyMap) bad.push('a copy of the material made before its picture arrived never got it');
    if (!(px[0] > px[1] + 40 && px[0] > px[2] + 40)) bad.push(`the plane is not red in the view: ${JSON.stringify(px)}`);
    // SmartView on: a new material of Simpler is drawn with its plain stand-in until SmartView goes off - the stand-in
    // made before the picture arrived gets it too
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'smartView', on: true }));
    await pg.waitForTimeout(1500);
    await pg.evaluate((p) => window.__dbg.onMessage({ type: 'materials', items: [{ id: 'mv1', slots: [Object.assign({ old: 'Paint' }, p, { roughness: 0.55, rev: 'r2', maps: { color: Object.assign({}, p.maps.color, { image: 'red2.png', rev: 'a2' }) } })] }] }), p);
    await pg.waitForTimeout(6000);
    const sm = await pg.evaluate(() => { const w = window.__dbg.byId.get('mv1'); return { type: w.material.type, map: !!w.material.map, standIn: !!w.material.userData.smartCheap }; });
    console.log('SmartView:', JSON.stringify(sm));
    if (sm.standIn && !sm.map) bad.push('SmartView: the stand-in of the material is drawn without its picture');
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'ASYNCMAPS_FAIL ' + bad.join('; ') : 'ASYNCMAPS_OK the pictures that arrive late reach the copies of the material too');
  process.exit(bad.length ? 1 : 0);
});
