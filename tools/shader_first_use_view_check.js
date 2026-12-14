// (1.88.197) Two waits of the page for the card, found in app.log of 14/12 («page blocked 9630 ms · not in a frame of
// the view» while 7 shaders were made; «slow frame: 3803 ms, 0 new shaders, 900 draws» right after):
// GUARD - the check of the data per point (attribGuard, every 1.5 s) never asks whether a program still being made is
//   linked (that question waits for it): here every program is said «not complete yet», no LINK_STATUS is asked and
//   the programs are looked at again once complete;
// READ - after the preparation of the shaders every program made is already read (messages, uniforms, attributes):
//   the first frame that draws them reads none. Here: the programs are made new (a light added: other shaders), the
//   preparation runs, then a frame - 0 programs read inside it.
// Fixture: floor_cube.glb.
//   set WEB=<folder app\Simpler\web>   node tools\shader_first_use_view_check.js   → FIRSTUSE_OK / FIRSTUSE_FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.env.WEB || process.argv[2] || '/tmp/lt/new'; const port = 9940 + Math.floor(Math.random() * 50);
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
    // GUARD
    const g = await pg.evaluate(() => {
      if (!window.__dbg.attribGuard) return null;            // (a view without that check: nothing to wait for)
      const D = window.__dbg, gl = D.renderer.getContext(), real = gl.getProgramParameter.bind(gl), LINK = gl.LINK_STATUS, DONE = 0x91B1;
      const keep = D.ATTR.par;
      let asked = 0, done = false;
      gl.getProgramParameter = (p, what) => { if (what === DONE) return done; if (what === LINK) asked++; return real(p, what); };
      try {
        D.ATTR.par = { COMPLETION_STATUS_KHR: DONE };
        D.ATTR.seen = new (D.ATTR.seen.constructor)();
        D.attribGuard();
        const waiting = asked;
        done = true;
        D.attribGuard();
        return { waiting, after: asked, programs: D.renderer.info.programs.length };
      } finally { gl.getProgramParameter = real; D.ATTR.par = keep; }
    });
    if (g) {
      console.log(`FIRSTUSE guard: ${g.programs} programs; asked whether linked ${g.waiting} times while they were being made, ${g.after} once made`);
      if (g.waiting) bad.push(`GUARD: the check of the data per point waits for ${g.waiting} programs still being made`);
      if (!g.after) bad.push('GUARD: the programs are not looked at once they are made');
    }
    // READ: new shaders for everything (one more light), prepared, then a frame
    const r = await pg.evaluate(async () => {
      const D = window.__dbg, T = D.THREE;
      if (!D.FIRSTUSE || !D.prepareShaders) return null;
      const n0 = D.renderer.info.programs.length;
      const L = new T.PointLight(0xffffff, 5); L.position.set(1, 1, 3); D.scene.add(L);
      D.prepareShaders('test');
      for (let i = 0; i < 600 && D.shaderPrep.busy; i++) await new Promise((res) => setTimeout(res, 50));
      const list = D.renderer.info.programs, made = list.length - n0;
      const unread = list.filter((p) => p.isReady() && !p._read).length;
      D.invalidate(200);
      await new Promise((res) => setTimeout(res, 800));
      return { made, unread, inFrame: D.FIRSTUSE.n, busy: D.shaderPrep.busy };
    });
    if (!r) throw new Error('the view does not read the programs after preparing them (FIRSTUSE)');
    console.log(`FIRSTUSE read: ${r.made} new shaders prepared, ${r.unread} not read after the preparation, ${r.inFrame} read inside the last frame`);
    if (r.busy) bad.push('READ: the preparation does not end');
    if (r.made < 1) bad.push('READ: nothing new was prepared (the check proves nothing)');
    if (r.unread) bad.push(`READ: ${r.unread} programs made are not read after the preparation`);
    if (r.inFrame) bad.push(`READ: ${r.inFrame} programs are read inside a frame after the preparation`);
  } catch (e) { bad.push('error ' + e.message); }
  console.log(bad.length ? 'FIRSTUSE_FAIL: ' + bad.join('; ') : 'FIRSTUSE_OK: no wait for programs being made, and the programs prepared are read before the first frame that draws them');
  await b.close(); srv.close();
});
