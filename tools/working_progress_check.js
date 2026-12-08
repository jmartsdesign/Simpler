// (1.85.5) The pill of the view while the app waits for the engine («working»): the step the engine is at and how
// far, when the app has it (a change of the Ambiente: the wind plant by plant, the ground...) - the bar filled to that
// part and the step in its words; without it, as before (the bar that runs, the seconds).
//   set WEB=<folder app\Simpler\web>   node tools\working_progress_check.js      → WORKPROG_OK / WORKPROG_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || '/tmp/lt/new'; const port = 9300 + Math.floor(Math.random() * 80);
const fix = path.join(__dirname, 'fixtures');
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  const f = u.startsWith('/fixtures/') ? path.join(fix, u.slice(10)) : path.join(root, u);
  fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); r.end(d); });
});
srv.listen(port, async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pg = await b.newPage({ viewport: { width: 800, height: 500 } }); const bad = [];
  pg.on('pageerror', (e) => bad.push('page error: ' + e.message));
  try {
    await pg.goto(`http://localhost:${port}/viewer.html?test=1&glb=/fixtures/wind_tree.glb`); await pg.waitForFunction(() => window.simplerLoaded, null, { timeout: 90000 });
    const read = () => pg.evaluate(() => ({ on: document.getElementById('task').classList.contains('on'),
      ind: document.getElementById('task').classList.contains('indeterminate'), fill: document.getElementById('taskFill').style.width,
      pct: document.getElementById('taskPct').textContent, detail: document.getElementById('taskDetail').textContent, text: document.getElementById('taskText').textContent }));
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'working', on: true, text: 'Updating the environment…', detail: '3 s' }));
    const a = await read();
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'working', on: true, text: 'Updating the environment…', detail: 'Wind on the plants · distributions · Scatter 2 (5/9) · 12 s', fraction: 0.4 }));
    const s = await read();
    await pg.evaluate(() => window.__dbg.onMessage({ type: 'working', on: false }));
    const off = await read();
    console.log('WORKPROG without a step', JSON.stringify(a), '| with a step', JSON.stringify(s), '| off', JSON.stringify(off));
    if (!a.on || !a.ind) bad.push('without a step: not the bar that runs, as before');
    if (!s.on || s.ind || s.fill !== '40%' || s.pct !== '40%') bad.push(`the bar does not show how far the engine is (${s.fill}, ${s.pct})`);
    if (!/distributions/.test(s.detail)) bad.push('the step is not said');
    if (off.on) bad.push('the pill stays after the end');
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'WORKPROG_FAIL: ' + bad.join('; ') : 'WORKPROG_OK: the pill of the view says the step of the engine and how far');
  await b.close(); srv.close();
});
