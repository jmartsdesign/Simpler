// (1.88.196) Preview of the depth of field in the real-time view («Anteprima sfocatura», Camera panel, off unless
// chosen): with the depth of field of the camera on, what is on the plane of focus stays sharp, what is far from it
// is blurred - more with a wider aperture; the helpers (the gizmo of the selection) stay sharp over a blurred object;
// with the preview off the view is as before (no blur). Fixture: floor_cube.glb (+ a near cube added here).
//   set WEB=<folder app\Simpler\web>   node tools\dof_preview_view_check.js      → DOFPREVIEW_OK / DOFPREVIEW_FAIL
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
  const pg = await b.newPage({ viewport: { width: 900, height: 600 } }); const bad = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&glb=/fixtures/floor_cube.glb`); await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    await pg.waitForTimeout(500);
    // the cube of the fixture far (12 sizes away), a white cube near (3 sizes), side by side on the screen
    const setup = await pg.evaluate(() => {
      const D = window.__dbg, T = D.THREE;
      let far = null, farId = null;
      for (const [id, o] of D.byId) { const bb = new T.Box3().setFromObject(o), sz = bb.getSize(new T.Vector3()); if (o.isMesh || o.children.length) if (sz.x > 0 && sz.x < 50 && Math.abs(sz.x - sz.z) < sz.x * 0.2) { far = bb; farId = id; break; } }
      if (!far) return null;
      const c = far.getCenter(new T.Vector3()), s = far.getSize(new T.Vector3()).x;
      const eye = c.clone().add(new T.Vector3(-0.35 * s, -12 * s, 0));
      const nearC = eye.clone().add(new T.Vector3(-0.55 * s, 3 * s, 0));
      const m = new T.Mesh(new T.BoxGeometry(0.5 * s, 0.5 * s, 0.5 * s), new T.MeshBasicMaterial({ color: 0xffffff }));
      m.position.copy(nearC); m.raycast = () => {}; D.scene.add(m);
      D.camera.position.copy(eye); D.orbit.target.copy(c.clone().add(new T.Vector3(-0.35 * s, 0, 0))); D.camera.up.set(0, 0, 1); D.orbit.update();
      window.__t = { farId, nearC: nearC.toArray(), farC: c.toArray(), s, dNear: nearC.distanceTo(eye) * 100, dFar: c.distanceTo(eye) * 100 };
      return window.__t;
    });
    if (!setup) throw new Error('no cube in the fixture');
    const opts = (o) => pg.evaluate((o) => window.__dbg.onMessage(Object.assign({ type: 'cameraOpts', shiftX: 0, shiftY: 0, aspect: 0 }, o)), o);
    // the sharpness of a part of the view: the sum of the squared steps of brightness between pixels (a blur spreads a step: the same sum of steps, a smaller sum of squares), around a point
    const sharp = () => pg.evaluate(async () => {
      await new Promise((r) => setTimeout(r, 400));
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      const D = window.__dbg, T = D.THREE, cv = D.renderer.domElement, W = cv.width, H = cv.height;
      const c2 = document.createElement('canvas'); c2.width = W; c2.height = H; const x2 = c2.getContext('2d'); x2.drawImage(cv, 0, 0);
      const px = x2.getImageData(0, 0, W, H).data;
      const at = (p, half) => {
        const v = new T.Vector3().fromArray(p).project(D.camera), cx = (v.x * 0.5 + 0.5) * W, cy = (0.5 - v.y * 0.5) * H;
        let e = 0;
        for (let y = Math.max(1, Math.round(cy - half)); y < Math.min(H - 1, cy + half); y++) for (let x = Math.max(1, Math.round(cx - half)); x < Math.min(W - 1, cx + half); x++) {
          const i = (y * W + x) * 4, l = px[i] + px[i + 1] + px[i + 2], lx = px[i + 4] + px[i + 5] + px[i + 6], ly = px[i + W * 4] + px[i + W * 4 + 1] + px[i + W * 4 + 2];
          e += (lx - l) * (lx - l) + (ly - l) * (ly - l);
        }
        return e;
      };
      // (the gizmo: the pixels of a strong red, green or blue)
      let giz = 0;
      for (let i = 0; i < px.length; i += 4) { const r = px[i], g = px[i + 1], bl = px[i + 2], mx = Math.max(r, g, bl), mn = Math.min(r, g, bl); if (mx > 150 && mn < 90 && mx - mn > 110) giz++; }
      const t = window.__t;
      const half = (p, w) => { const a = new T.Vector3().fromArray(p).project(D.camera), b2 = new T.Vector3().fromArray(p).add(new T.Vector3(w / 2, 0, 0)).project(D.camera); return Math.abs(b2.x - a.x) * 0.5 * W * 1.25; };
      const hN = half(t.nearC, 0.5 * t.s), hF = half(t.farC, t.s);
      let sum = 0; for (let i = 0; i < px.length; i += 97) sum = (sum * 31 + px[i]) >>> 0;
      return { near: at(t.nearC, hN), far: at(t.farC, hF), giz, sum };
    });
    await opts({ dof: true, fstop: 1.4, focus: setup.dNear, dofPreview: false });
    const off = await sharp(); if (process.env.SHOT) await pg.screenshot({ path: process.env.SHOT + '_off.png' });
    await opts({ dof: true, fstop: 1.4, focus: setup.dNear, dofPreview: true });
    const wide = await sharp(); if (process.env.SHOT) { await pg.screenshot({ path: process.env.SHOT + '_on.png' }); console.log(JSON.stringify(await pg.evaluate(() => { const u = window.__dbg.DOFP.quad.material.uniforms; return { k: u.k.value, F: u.focus.value, maxR: u.maxR.value, near: u.near.value, far: u.far.value, t: window.__t }; }))); }
    await opts({ dof: true, fstop: 8, focus: setup.dNear, dofPreview: true });
    const narrow = await sharp(); if (process.env.SHOT) await pg.screenshot({ path: process.env.SHOT + '_f8.png' });
    await opts({ dof: false, fstop: 1.4, focus: setup.dNear, dofPreview: true });
    const dofOff = await sharp();
    console.log(`DOFPREVIEW (picture with the preview off: ${off.sum}) sharpness near/far - preview off ${off.near}/${off.far}, f/1.4 ${wide.near}/${wide.far}, f/8 ${narrow.near}/${narrow.far}`);
    if (!(wide.near > 0.75 * off.near)) bad.push(`FOCUS: the cube on the plane of focus is blurred (${wide.near} of ${off.near})`);
    if (!(wide.far < 0.6 * off.far)) bad.push(`FAR: the cube far from the focus is not blurred (${wide.far} of ${off.far})`);
    if (!(narrow.far > wide.far * 1.1 && narrow.far < off.far)) bad.push(`APERTURE: f/8 does not blur less than f/1.4 (${narrow.far} vs ${wide.far}, sharp ${off.far})`);
    if (dofOff.sum !== off.sum) bad.push('DOF OFF: with the depth of field of the camera off the view is blurred anyway');
    // the gizmo of the selection over the far (blurred) cube stays sharp
    await pg.evaluate(() => { const id = window.__t.farId; window.__dbg.onMessage({ type: 'select', ids: [id], primary: id }); });
    await opts({ dof: true, fstop: 1.4, focus: setup.dNear, dofPreview: false });
    const gOff = await sharp();
    await opts({ dof: true, fstop: 1.4, focus: setup.dNear, dofPreview: true });
    const gOn = await sharp(); if (process.env.SHOT) await pg.screenshot({ path: process.env.SHOT + '_giz.png' });
    console.log(`DOFPREVIEW gizmo pixels: preview off ${gOff.giz}, on ${gOn.giz}`);
    if (gOff.giz < 50) bad.push(`GIZMO: no gizmo in the view to check (${gOff.giz})`);
    else if (Math.abs(gOn.giz - gOff.giz) > 0.15 * gOff.giz) bad.push(`GIZMO: the gizmo is blurred with the object (${gOn.giz} of ${gOff.giz} pixels)`);
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'DOFPREVIEW_FAIL: ' + bad.join('; ') : 'DOFPREVIEW_OK: on the plane of focus sharp, far from it blurred (more at f/1.4 than f/8), the gizmo sharp, off as before');
  await b.close(); srv.close();
});
