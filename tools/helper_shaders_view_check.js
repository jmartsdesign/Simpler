// (1.88.182) No shader is made inside a frame for the lines and helpers of the view either: app.log of 13/12, «slow
// frame: 5104 ms, 3 new shaders … LineSegments in Group [LineBasicMaterial, fog]; Mesh in Group [MeshBasicMaterial,
// fog]» at the first turn with the gizmo (its white sector: an empty geometry until used, +hasPositionAttribute), and
// «slow frame: 1644 ms … +useFog … Line in Group» for new lines (they were «cheap»: made in the frame). Fixture:
// floor_cube.glb. EMPTY: every object of the view drawn with an empty geometry gets its points and is shown - no
// shader made in a frame. NEW: a line of a new kind (colours per point, fog) and a sprite added - none made in a frame,
// and they are drawn (their shader ready) within 2 s. LIGHTS: the count of lights with shadows in the log of a slow
// frame counts only those on (a light at 0 or hidden is not counted).
//   set WEB=<folder app\Simpler\web>   node tools\helper_shaders_view_check.js      → HELPERSHADERS_OK / HELPERSHADERS_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || process.argv[2] || '/tmp/lt/new'; const port = 9500 + Math.floor(Math.random() * 80);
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
    await pg.waitForTimeout(2500);
    // every frame of the view: the shaders made while it was drawn
    await pg.evaluate(() => { const D = window.__dbg, R = D.renderer, plain = R.render.bind(R);
      window.__inFrame = []; window.__frames = 0;
      R.render = (s, c) => { const n0 = R.info.programs.length; plain(s, c); window.__frames++;
        for (const p of R.info.programs.slice(n0)) window.__inFrame.push(String(p.name || '?') + ' ' + String(p.cacheKey).slice(0, 60)); }; });
    // EMPTY: the objects drawn with an empty geometry get their points and are shown
    const n = await pg.evaluate(() => { const D = window.__dbg, out = [];
      D.scene.traverse((o) => { if ((o.isMesh || o.isLine || o.isPoints) && o.geometry && !o.geometry.attributes.position && !o.userData.standIn) out.push(o); });
      for (const o of out) {
        o.geometry.setAttribute('position', new D.THREE.Float32BufferAttribute([0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 1, 1, 0, 1], 3));
        for (let x = o; x; x = x.parent) x.visible = true;
      }
      (D.invalidate || (() => D.orbit.dispatchEvent({ type: "change" })))(1500); return out.length; });
    await pg.waitForTimeout(1500);
    let st = await pg.evaluate(() => ({ made: window.__inFrame.splice(0), frames: window.__frames }));
    console.log(`HELPERSHADERS empty geometries shown: ${n}, shaders made in a frame: ${st.made.length}, frames ${st.frames}`);
    if (!n) bad.push('EMPTY: no object with an empty geometry in the view (the gizmo sector, the lines being drawn)');
    if (st.made.length) bad.push(`EMPTY: ${st.made.length} shaders made inside a frame (${st.made.slice(0, 3).join(' | ')})`);
    // NEW: a line of a new kind and a sprite
    await pg.evaluate(() => { const D = window.__dbg, T = D.THREE;
      const g = new T.BufferGeometry().setFromPoints([new T.Vector3(0, 0, 1), new T.Vector3(2, 0, 1), new T.Vector3(2, 2, 1)]);
      g.setAttribute('color', new T.Float32BufferAttribute([1, 0, 0, 0, 1, 0, 0, 0, 1], 3));
      const l = new T.Line(g, new T.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.5 }));
      const sp = new T.Sprite(new T.SpriteMaterial({ color: 0x33ff99, sizeAttenuation: false, depthTest: false }));
      window.__new = [l.material, sp.material];
      D.scene.add(l); D.scene.add(sp); (D.invalidate || (() => D.orbit.dispatchEvent({ type: "change" })))(2500); });
    await pg.waitForTimeout(2000);
    st = await pg.evaluate(() => { const R = window.__dbg.renderer;
      return { made: window.__inFrame.splice(0), drawn: window.__new.map((m) => !!R.properties.get(m).currentProgram) }; });
    console.log(`HELPERSHADERS new line and sprite: shaders made in a frame ${st.made.length}, drawn ${st.drawn}`);
    if (st.made.length) bad.push(`NEW: ${st.made.length} shaders made inside a frame (${st.made.slice(0, 3).join(' | ')})`);
    if (!st.drawn.every((x) => x)) bad.push(`NEW: the new line / sprite not drawn after 2 s (${st.drawn})`);
    // LIGHTS
    const lt = await pg.evaluate(() => { const D = window.__dbg;
      if (typeof D.shadowLightsOn !== 'function') return null;
      const all = D.lightList().filter((l) => l && l.castShadow);
      const n0 = D.shadowLightsOn();
      const L = all.find((l) => l.intensity > 0) || all[0];
      if (!L) return { none: true };
      const i = L.intensity; L.intensity = 0; const n1 = D.shadowLightsOn(); L.intensity = i;
      return { all: all.length, n0, n1, dark: all.filter((l) => !(l.intensity > 0)).length }; });
    console.log(`HELPERSHADERS lights with shadows: ${JSON.stringify(lt)}`);
    if (!lt) bad.push('LIGHTS: the view counts the lights that can cast a shadow, on or not');
    else if (!lt.none && (lt.n1 !== lt.n0 - 1 || lt.n0 > lt.all - lt.dark)) bad.push(`LIGHTS: a light turned to 0 still counted (${JSON.stringify(lt)})`);
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'HELPERSHADERS_FAIL: ' + bad.join('; ') : 'HELPERSHADERS_OK: lines, sprites and helpers get their shaders outside the frames, empty ones with their points too; only the lights on are counted');
  await b.close(); srv.close();
});
