#!/usr/bin/env node
// render.mjs <lint|stills|render|serve> <project> [--out file] [--workers N] [--preview] [--png]
// Frame-exact: tiap frame = seek(frame/fps) lalu screenshot. Tidak ada real-time → tidak ada drift.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const HERE = path.dirname(fileURLToPath(import.meta.url));
const PLAYER = path.join(HERE, '..', 'player');

const [, , mode, projectArg, ...rest] = process.argv;
if (!mode || !projectArg) { console.error('usage: render.mjs <lint|stills|render|serve> <project> [opts]'); process.exit(2); }
const project = path.resolve(projectArg);
const opt = (k, d) => { const i = rest.indexOf(k); return i < 0 ? d : (rest[i + 1] && !rest[i + 1].startsWith('--') ? rest[i + 1] : true); };
const TL = JSON.parse(fs.readFileSync(path.join(project, 'build', 'timeline.json'), 'utf8'));
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf', '.m4a': 'audio/mp4', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.mp4': 'video/mp4' };

function serve(port = 0) {
  const srv = http.createServer((req, res) => {
    let u = decodeURIComponent(req.url.split('?')[0]);
    let file = u.startsWith('/project/') ? path.join(project, u.slice(9)) : path.join(PLAYER, u === '/' ? 'index.html' : u);
    file = path.normalize(file);
    const root = u.startsWith('/project/') ? project : PLAYER;
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end('not found'); }
    const size = fs.statSync(file).size, type = MIME[path.extname(file).toLowerCase()] || 'application/octet-stream';
    const m = /bytes=(\d*)-(\d*)/.exec(req.headers.range || '');
    if (m) {
      const s = m[1] ? +m[1] : 0, e = m[2] ? +m[2] : size - 1;
      res.writeHead(206, { 'Content-Type': type, 'Content-Range': `bytes ${s}-${e}/${size}`, 'Accept-Ranges': 'bytes', 'Content-Length': e - s + 1 });
      fs.createReadStream(file, { start: s, end: e }).pipe(res);
    } else {
      res.writeHead(200, { 'Content-Type': type, 'Content-Length': size, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store' });
      fs.createReadStream(file).pipe(res);
    }
  });
  return new Promise(r => srv.listen(port, '127.0.0.1', () => r({ srv, port: srv.address().port })));
}

async function openPage(browser, port, scale = 1) {
  const ctx = await browser.newContext({ viewport: { width: TL.width || 1920, height: TL.height || 1080 }, deviceScaleFactor: scale });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.error('pageerror:', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('console:', m.text()); });
  await page.goto(`http://127.0.0.1:${port}/index.html?render=1`);
  await page.waitForFunction('window.__READY__ || window.__ERROR__', null, { timeout: 60000 });
  const err = await page.evaluate('window.__ERROR__');
  if (err) { console.error('player error:', err); process.exit(1); }
  return page;
}

const launch = () => chromium.launch({ args: ['--font-render-hinting=none', '--disable-lcd-text', '--force-color-profile=srgb', '--hide-scrollbars'] });

if (mode === 'serve') {
  const { port } = await serve(8765);
  console.log(`Preview interaktif: http://localhost:${port}/index.html  (spasi = play/pause, geser untuk scrub)`);
  await new Promise(() => {});
}

const { srv, port } = await serve();
const browser = await launch();
try {
  if (mode === 'lint') {
    const page = await openPage(browser, port);
    const issues = await page.evaluate('window.lint()');
    const errs = issues.filter(i => i.level !== 'warn'), warns = issues.filter(i => i.level === 'warn');
    for (const i of warns) console.log(`  ⚠ [${i.scene}] ${i.kind}: ${i.msg}`);
    for (const i of errs) console.log(`  ✗ [${i.scene}] ${i.kind}: ${i.msg}`);
    if (!errs.length) console.log(`lint OK — ${TL.scenes.length} scene: tidak ada teks bertumpuk/terpotong, jarak & perataan konsisten, aman sepanjang animasi` + (warns.length ? ` (${warns.length} peringatan)` : ''));
    else { console.log(`lint: ${errs.length} masalah — perbaiki storyboard lalu ulangi.`); process.exitCode = 1; }
  } else if (mode === 'stills') {
    const dir = path.join(project, 'build', 'stills'); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
    const page = await openPage(browser, port, 0.5);
    let times = await page.evaluate('window.settleTimes()');
    if (opt('--at', false)) {  // detik (12.4,13) atau id scene (demo → 0,2 dtk pertama + 5 titik sepanjang scene)
      times = String(opt('--at')).split(',').flatMap(x => {
        if (/^[\d.]+$/.test(x)) return [{ id: `${(+x).toFixed(2)}s`, t: Math.min(+x, TL.total - 0.01) }];
        const s = TL.scenes.find(k => k.id === x); if (!s) { console.error(`scene '${x}' tidak ada`); process.exit(1); }
        return [0.2 / s.duration, 0.2, 0.4, 0.6, 0.8, 0.97].map(p => ({ id: `${x}_${(p * s.duration).toFixed(1)}s`, t: s.start + p * s.duration }));
      });
    }
    for (const [i, s] of times.entries()) {
      await page.evaluate(t => window.seek(t), s.t);
      await page.screenshot({ path: path.join(dir, `${String(i).padStart(3, '0')}_${s.id}.png`), animations: 'allow' });
    }
    console.log(`${times.length} still → ${dir}`);
  } else if (mode === 'render') {
    const preview = !!opt('--preview', false), png = !!opt('--png', false);
    const out = opt('--out', path.join(project, 'build', 'video.mp4'));
    const fps = TL.fps, N = TL.frames, scale = preview ? 0.5 : 1;
    const W = Math.max(1, Math.min(+opt('--workers', 3), Math.ceil(N / 90)));
    const per = Math.ceil(N / W);
    const tmp = path.join(project, 'build', 'seg'); fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp, { recursive: true });
    let done = 0, lastPct = -1; const t0 = Date.now();
    const job = async k => {
      const a = k * per, b = Math.min(N, a + per); if (a >= b) return null;
      const seg = path.join(tmp, `seg_${String(k).padStart(2, '0')}.mp4`);
      const page = await openPage(browser, port, scale);
      const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-vcodec', png ? 'png' : 'mjpeg', '-i', '-', '-an',
        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', preview ? 'veryfast' : 'medium', '-crf', preview ? '27' : '16',
        '-r', String(fps), '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', seg], { stdio: ['pipe', 'inherit', 'inherit'] });
      const closed = new Promise(r => ff.on('close', r));
      for (let f = a; f < b; f++) {
        await page.evaluate(t => window.seek(t), f / fps);
        const buf = await page.screenshot(png ? { type: 'png', animations: 'allow' } : { type: 'jpeg', quality: 95, animations: 'allow' });
        if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
        done++; const pct = Math.floor(done / N * 10) * 10;
        if (pct !== lastPct) { lastPct = pct; const el = (Date.now() - t0) / 1000; console.log(`render ${pct}%  (${done}/${N} frame, ${el.toFixed(0)}s, sisa ~${(el / done * (N - done)).toFixed(0)}s)`); }
      }
      ff.stdin.end(); const code = await closed; if (code) throw new Error('ffmpeg gagal untuk segmen ' + k);
      await page.context().close();
      return seg;
    };
    const segs = (await Promise.all(Array.from({ length: W }, (_, k) => job(k)))).filter(Boolean);
    const list = path.join(tmp, 'list.txt'); fs.writeFileSync(list, segs.map(s => `file '${s}'`).join('\n'));
    await new Promise((res, rej) => spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', out], { stdio: 'inherit' }).on('close', c => c ? rej(new Error('concat gagal')) : res()));
    fs.rmSync(tmp, { recursive: true, force: true });
    console.log(`video (tanpa audio) → ${out}  [${((Date.now() - t0) / 1000).toFixed(0)}s]`);
  } else { console.error('mode tidak dikenal'); process.exitCode = 2; }
} finally { await browser.close(); srv.close(); }
