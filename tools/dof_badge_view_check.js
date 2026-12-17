// (1.88.194) The depth of field of the camera on is said in the view: «DOF · f/2.8 · 3.2 m» at the bottom (the
// real-time view does not blur - a render started with it forgotten came out all blurred); a click asks the app for
// the Camera panel; off, nothing. Fixture: floor_cube.glb.
//   set WEB=<folder app\Simpler\web>   node tools\dof_badge_view_check.js      → DOFBADGE_OK / DOFBADGE_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || process.argv[2] || '/tmp/lt/new'; const port = 9600 + Math.floor(Math.random() * 80);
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
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&glb=/fixtures/floor_cube.glb`); await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    const state = () => pg.evaluate(() => { const e = document.getElementById('dofOn'); return e ? { shown: getComputedStyle(e).display !== 'none', text: e.textContent } : null; });
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'cameraOpts', shiftX: 0, shiftY: 0, aspect: 0, dof: false, fstop: 2.8, focus: 320 }));
    let st = await state();
    if (!st) throw new Error('no reminder of the depth of field in the view');
    if (st.shown) bad.push('OFF: the reminder is shown with the depth of field off');
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'cameraOpts', shiftX: 0, shiftY: 0, aspect: 0, dof: true, fstop: 2.8, focus: 320 }));
    st = await state();
    console.log(`DOFBADGE on: ${JSON.stringify(st)}`);
    if (!st.shown || st.text !== 'DOF · f/2.8 · 3.2 m') bad.push(`ON: the reminder is not «DOF · f/2.8 · 3.2 m» (${JSON.stringify(st)})`);
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'cameraOpts', shiftX: 0, shiftY: 0, aspect: 0, dof: true, fstop: 11, focus: 45 }));
    st = await state();
    if (st.text !== 'DOF · f/11 · 45 cm') bad.push(`CHANGE: the reminder does not follow the camera (${st.text})`);
    const from = logs.length;
    await pg.click('#dofOn');
    await pg.waitForTimeout(100);
    if (!logs.slice(from).some((l) => l.includes('"type":"openCamera"'))) bad.push('CLICK: a click does not ask for the Camera panel');
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'cameraOpts', shiftX: 0, shiftY: 0, aspect: 0, dof: false, fstop: 11, focus: 45 }));
    st = await state();
    if (st.shown) bad.push('OFF AGAIN: the reminder stays after the depth of field is turned off');
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'DOFBADGE_FAIL: ' + bad.join('; ') : 'DOFBADGE_OK: the depth of field on is said at the bottom of the view, with its f-stop and focus; a click opens the Camera panel');
  await b.close(); srv.close();
});
