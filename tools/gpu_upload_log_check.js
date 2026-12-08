// (1.79.4, from DEV 1.80.53) For the reports of the users with the view «not responding» while a big project opens: what
// a frame sends to the graphics card is counted (texture uploads, buffers and their MB, mipmaps, shadow maps - time and
// number; the calls go through unchanged) and a «slow frame» line of app.log says it.
// Checks: a buffer and a texture sent to the card are counted with their size; the view draws as before; the line of the
// slow frame has «sent to the card» and «shadow maps».   node tools/gpu_upload_log_check.js <web folder> → GPUUPLOG_OK / _FAIL
const { chromium } = require('playwright'); const http = require('http'), fs = require('fs'), path = require('path');
const root = process.argv[2] || process.env.WEB || path.join(__dirname, '..', 'app', 'Simpler', 'web'); const port = 9940 + Math.floor(Math.random() * 50);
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
    await pg.waitForTimeout(1000);
    const r = await pg.evaluate(() => {
      const D = window.__dbg, U = D.gpuUp;
      if (!U) return null;
      const gl = D.renderer.getContext();
      const b0 = U.buf, mb0 = U.mb, t0 = U.tex;
      const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(1024 * 1024), gl.STATIC_DRAW);       // 4 MB
      const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 4, 4, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(64));
      const err = gl.getError();
      gl.deleteBuffer(buf); gl.deleteTexture(tex);
      return { buf: U.buf - b0, mb: U.mb - mb0, tex: U.tex - t0, err };
    });
    console.log(JSON.stringify(r));
    if (!r) bad.push('nothing counts what a frame sends to the card');
    else {
      if (r.buf < 1 || r.mb < 3.9) bad.push(`a 4 MB buffer counted as ${r.buf} buffers, ${r.mb.toFixed(2)} MB`);
      if (r.tex < 1) bad.push('a texture sent to the card not counted');
      if (r.err) bad.push(`the wrapped calls gave GL error ${r.err}`);
    }
    const src = fs.readFileSync(path.join(root, 'viewer.js'), 'utf8');
    if (!src.includes('sent to the card ${Math.round(_gpuUp.ms)} ms') || !src.includes('shadow maps ${Math.round(_gpuUp.shadowMs)} ms')) bad.push('the slow frame line does not say what was sent to the card');
  } catch (e) { bad.push(String(e)); }
  await b.close(); srv.close();
  console.log(bad.length ? 'GPUUPLOG_FAIL ' + bad.join('; ') : 'GPUUPLOG_OK what a frame sends to the card is counted and written for the slow frames');
  process.exit(bad.length ? 1 : 0);
});
