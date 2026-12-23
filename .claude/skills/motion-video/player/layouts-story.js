/* Layout bercerita: statement, bignum, chart, pictogram, flow, evidence, demo, reveal, swap, search, hub.
   Aturan sama dengan pustaka inti: posisi dari grid, flat, waktu dari cue, dan diperiksa lint. */
'use strict';
const easeIO = p => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
const lerp = (a, b, p) => a + (b - a) * p;
const loadImg = (src, cls) => { const im = h('img', cls); im.src = asset(src); return im; };

/* ---------- statement: tipografi bertahap, satu baris per frasa yang diucapkan ---------- */
L.statement = (S, d, root) => {
  const w = h('div', 'l-statement');
  if (d.icon) { const b = h('div', 'sico', icon(d.icon)); w.appendChild(b); drawIcon(S, b, 0.1, 0.9); }
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); w.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const box = h('div', 'lines'), ls = d.lines || [], ats = ls.map((l, i) => A(l.at, 0.3 + i * 1.2));
  ls.forEach((l, i) => {
    const e = h('div', 'sl t blk'); words(S, e, l.text, ats[i], 0.06); box.appendChild(e);
    if (typeof l.strikeAt === 'number') strike(S, e, l.strikeAt);
    // baris yang sudah lewat meredup, mata pindah ke baris yang sedang diucapkan
    if (i < ls.length - 1) S.ticks.push(t => e.style.setProperty('--past', clamp((t - ats[i + 1]) / 0.35).toFixed(3)));
  });
  w.appendChild(box); root.appendChild(w);
};

/* coret kalimat lama tepat saat dibantah ("bukan X, tapi Y"); satu garis per baris teks */
function strike(S, el, at) {
  const bars = [0, 1, 2].map(() => el.appendChild(h('i', 'stk'))), D = 0.45; S.lastEnd = Math.max(S.lastEnd, at + D);
  S.ticks.push(t => {
    const rows = []; for (const w of el.querySelectorAll('.w')) { const r = rows.find(x => Math.abs(x.y - w.offsetTop) < 8), a = w.offsetLeft, b = a + w.offsetWidth; r ? (r.b = b) : rows.push({ y: w.offsetTop, h: w.offsetHeight, a, b }); }
    const p = clamp((t - at) / D) * rows.length;
    bars.forEach((b, i) => { const r = rows[i]; b.style.display = r ? 'block' : 'none'; if (r) Object.assign(b.style, { left: r.a - 8 + 'px', top: r.y + r.h * 0.47 + 'px', width: (r.b - r.a + 16) * easeOut(clamp(p - i)) + 'px' }); });
    el.style.setProperty('--struck', clamp((t - at) / D).toFixed(3));
  });
}

/* ---------- bignum: satu angka raksasa + pembanding proporsional ---------- */
L.bignum = (S, d, root) => {
  const w = h('div', 'l-bignum' + (d.compare ? ' has-ratio' : '')), dec = d.decimals || 0, grp = d.group !== false, pre = d.prefix || '', suf = d.suffix || '';
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); w.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const full = pre + fmtNum(d.value, dec, grp) + suf, at = A(d.valueAt, 0.4);
  const v = h('div', 'bv t blk hl ' + (full.length <= (PORTRAIT ? 5 : 7) ? 'big' : 'mid'), esc(full));
  const early = d.from != null && at > 1;                        // `from`: angka awal tampil dulu, berhitung saat diucapkan → layar tidak kosong
  w.appendChild(v); R(S, v, 'rise', early ? 0.3 : at, 0.6);
  if (early) S.ticks.push(t => v.classList.toggle('wait', t < at));
  tick(S, at, 1.4, p => { v.textContent = pre + fmtNum((d.from || 0) + (d.value - (d.from || 0)) * p, dec, grp) + suf; });
  const lb = h('div', 'bl t blk', rich(d.label)); w.appendChild(lb); R(S, lb, 'rise', A(d.labelAt, at + 0.5), 0.6);
  if (d.compare) {
    const c = d.compare, max = Math.max(d.value, c.value), g = h('div', 'ratio'), ca = A(c.at, at + 1.6);
    [[d.value, d.short || '', 'me'], [c.value, c.label, 'other']].forEach(([val, name, cls], i) => {
      const r = h('div', 'rr blk ' + cls, `<div class="rt"><div class="rf"></div></div><div class="rn t">${esc(name)} · ${esc((c.prefix ?? pre) + fmtNum(val, dec, grp) + (c.suffix ?? suf))}</div>`);
      r.querySelector('.rt').style.width = (100 * val / max) + '%';
      g.appendChild(r); R(S, r.querySelector('.rn'), 'fade', ca + i * 0.35, 0.5); R(S, r.querySelector('.rf'), 'growx', ca + i * 0.35, 0.9);
    });
    w.appendChild(g);
  }
  sourceNote(S, d, w); root.appendChild(w);
};

/* ---------- chart: garis tren yang menggambar dirinya sesuai ucapan ---------- */
L.chart = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'), box = h('div', 'chart blk'), pts = d.points || [], n = pts.length;
  const W = PORTRAIT ? 936 : 1680, H = d.source ? (PORTRAIT ? 700 : 520) : (PORTRAIT ? 780 : 580);
  const padX = PORTRAIT ? 80 : 110, top = 96, bot = H - 72;
  box.style.width = W + 'px'; box.style.height = H + 'px';
  const vals = pts.map(p => p.value), mx = Math.max(...vals), mn = Math.min(...vals);
  const zero = mn >= 0 && mn <= mx * 0.6;                       // sumbu dari nol bila wajar; area hanya diarsir bila dari nol
  const lo = zero ? 0 : mn - (mx - mn || 1) * 0.25, hi = mx === lo ? lo + 1 : mx;
  const X = i => padX + (W - 2 * padX) * i / Math.max(1, n - 1), Y = v => bot - (bot - top) * (v - lo) / (hi - lo);
  // waktu tiap titik: dari cue; titik tanpa cue diinterpolasi di antara cue terdekat
  const t0 = A(d.drawAt, 0.9), ats = pts.map(p => A(p.at, null));
  if (ats[0] == null) ats[0] = t0;
  if (ats[n - 1] == null) ats[n - 1] = Math.max(...ats.filter(x => x != null)) + Math.max(1.2, 0.35 * n);
  for (let i = 1; i < n; i++) if (ats[i] == null) { let j = i; while (ats[j] == null) j++; ats[i] = ats[i - 1] + (ats[j] - ats[i - 1]) / (j - i + 1); }
  let g = ''; for (let k = 0; k <= 3; k++) { const y = bot - (bot - top) * k / 3; g += `<line x1="0" x2="${W}" y1="${y}" y2="${y}" stroke="var(--line)" stroke-width="${k ? 2 : 4}"/>`; }
  box.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}<path class="ar" fill="var(--tint)"/><path class="ln" fill="none" stroke="var(--accent)" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
  const ln = box.querySelector('.ln'), ar = box.querySelector('.ar'), focus = d.focus != null ? d.focus - 1 : n - 1;
  const dec = d.decimals || 0, fm = v => (d.prefix || '') + fmtNum(v, dec) + (d.suffix || '');
  const every = n > (PORTRAIT ? 5 : 8);                          // banyak titik: hanya awal, fokus, akhir yang diberi angka
  pts.forEach((p, i) => {
    const a = ats[i], dot = h('div', 'cd' + (i === focus ? ' on' : '')); dot.style.left = X(i) + 'px'; dot.style.top = Y(p.value) + 'px';
    box.appendChild(dot); R(S, dot, 'pop', a, 0.4);
    const xl = h('div', 'cx1 t', esc(p.label)); xl.style.left = X(i) + 'px'; xl.style.top = (bot + 20) + 'px'; box.appendChild(xl); R(S, xl, 'fade', 0.4, 0.5);
    if (!every || i === 0 || i === focus || i === n - 1) {
      const vl = h('div', 'cv t' + (i === focus ? ' hl' : ''), esc(fm(p.value))); vl.style.left = X(i) + 'px'; vl.style.top = (Y(p.value) - 24) + 'px';
      if (i === 0 || i === n - 1) { vl.style.translate = '0 -100%'; vl.style.left = i ? 'auto' : X(0) - padX * 0.9 + 'px'; if (i) vl.style.right = W - X(i) - padX * 0.9 + 'px'; } // tepi: rata ke dalam, tidak keluar layar
      box.appendChild(vl); R(S, vl, 'fade', a + 0.1, 0.4);
    }
  });
  tick(S, ats[0], Math.max(0.1, ats[n - 1] - ats[0]), () => {});
  S.ticks.push(t => {
    let k = 0; while (k < n - 1 && t >= ats[k + 1]) k++;
    let pd = `M${X(0)} ${Y(vals[0])}`; for (let i = 1; i <= k; i++) pd += `L${X(i)} ${Y(vals[i])}`;
    let ex = X(k); if (k < n - 1) {                              // segmen berikutnya digambar tepat menjelang kata berikutnya
      const seg = Math.min(0.9, ats[k + 1] - ats[k]), p = easeIO(clamp((t - (ats[k + 1] - seg)) / seg));
      ex = lerp(X(k), X(k + 1), p); pd += `L${ex} ${lerp(Y(vals[k]), Y(vals[k + 1]), p)}`;
    }
    const on = t >= ats[0]; ln.style.opacity = on ? 1 : 0; ln.setAttribute('d', pd);
    ar.style.opacity = on && zero ? 1 : 0; ar.setAttribute('d', `${pd}L${ex} ${bot}L${X(0)} ${bot}Z`);
  });
  body.appendChild(box); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
};

/* ---------- pictogram: "7 dari 10 orang" ---------- */
L.pictogram = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'), w = h('div', 'picto'), tot = d.total, at = A(d.valueAt, 1);
  const tx = h('div', 'ptx blk'), v = h('div', 'pv t'), of = d.of || (/^en/i.test(M.lang || '') ? 'of' : 'dari');
  v.innerHTML = `<span class="hl pn">${d.value}</span> <span class="po">${esc(of)} ${tot}</span>`;
  const pn = v.querySelector('.pn'), step = Math.min(0.16, 1.8 / Math.max(1, d.value));
  tx.append(v, h('div', 'pl t', esc(d.label))); R(S, tx, 'rise', at - 0.1, 0.6);
  const g = h('div', 'pg blk'); const cols = PORTRAIT ? 5 : tot <= 5 ? tot : tot <= 10 ? 5 : tot <= 12 ? 6 : tot <= 21 ? 7 : 8; g.style.gridTemplateColumns = `repeat(${cols},1fr)`; g.style.setProperty('--ps', (PORTRAIT ? 104 : tot <= 10 ? 136 : tot <= 21 ? 100 : 84) + 'px');
  for (let i = 0; i < tot; i++) {
    const c = h('div', 'pi', icon(d.icon || 'user') + (i < d.value ? `<div class="pf">${icon(d.icon || 'user')}</div>` : '')); g.appendChild(c); R(S, c, 'fade', 0.4 + i * 0.02, 0.4);
    if (i < d.value) R(S, c.querySelector('.pf'), 'pop', at + i * step, 0.35);
  }
  S.ticks.push(t => { pn.textContent = Math.round(clamp((t - at) / (step * d.value)) * d.value); });
  w.append(tx, g); body.appendChild(w); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
};

/* ---------- flow: simpul ikon tersambung, titik terus mengalir di garis ---------- */
L.flow = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'), g = h('div', PORTRAIT ? 'fl flv' : 'fl'), items = d.items || [];
  cols(g, items.length);
  const nodes = [], ats = items.map((it, i) => A(it.at, 1 + i));
  items.forEach((it, i) => {
    const c = h('div', 'fi blk'), nd = h('div', 'fn surface', icon(it.icon || 'check')); nodes.push(nd);
    const tx = h('div', 'ft', `<div class="ct t">${esc(it.title)}</div>${it.text ? `<div class="cx t">${esc(it.text)}</div>` : ''}`);
    if (i > 0) {
      const ln = h('div', 'fc', '<b></b><i></i>'); c.appendChild(ln); const dot = ln.querySelector('i');
      R(S, ln.querySelector('b'), PORTRAIT ? 'growy' : 'growx', ats[i] - 0.45, 0.5);
      S.ticks.push(t => { const u = t - ats[i] - 0.1, p = (u % 1.8) / 1.8; dot.style.opacity = u > 0 ? Math.min(1, 6 * p, 6 * (1 - p)) : 0; dot.style[PORTRAIT ? 'top' : 'left'] = (p * 100) + '%'; });
    }
    c.append(nd, tx); g.appendChild(c); R(S, nd, 'pop', ats[i], 0.55); R(S, tx, 'rise', ats[i] + 0.1, 0.6); drawIcon(S, nd, ats[i] + 0.1, 0.6);
  });
  focusOn(S, nodes, ats);
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
};

/* ---------- evidence: kartu dokumen/berita, kalimat kunci distabilo saat diucapkan ---------- */
L.evidence = (S, d, root) => {
  const w = h('div', 'l-evidence'), left = h('div', 'blk'), o = d.doc || {};
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); left.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const t = h('h1', 'hd t', marked(d, d.headline)); left.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7); drawMarks(S, d, t);
  if (d.lede) { const l = h('p', 'lede t', rich(d.lede)); left.appendChild(l); R(S, l, 'rise', A(d.ledeAt, 0.5), 0.7); }
  const c = h('div', 'doc surface blk'), at = A(o.at, 0.6), ma = A(o.markAt, at + 1.2);
  c.appendChild(h('div', 'dh', `<span class="t">${esc(o.publisher)}</span>${o.date ? `<span class="t dd">${esc(o.date)}</span>` : ''}`));
  if (o.title) c.appendChild(h('div', 'dt t', esc(o.title)));
  const q = h('div', 'dx t'); let k = 0;
  for (const m of String(o.excerpt || '').matchAll(/\*([^*]+)\*|([^*]+)/g)) {
    if (m[2]) { q.appendChild(document.createTextNode(m[2])); continue; }
    m[1].split(/\s+/).forEach((x, i, a) => {
      const s = h('span', i === a.length - 1 ? 'mw end' : 'mw', '<i></i>' + `<span>${esc(x)}</span>`); q.appendChild(s); if (i < a.length - 1) q.appendChild(document.createTextNode(' '));
      R(S, s.querySelector('i'), 'growx', ma + k++ * 0.09, 0.22);
    });
  }
  c.appendChild(q); w.append(left, c); root.appendChild(w); R(S, c, 'rise', at, 0.7);
};

/* ---------- demo: screenshot produk; kamera mendekat ke area yang sedang diucapkan ---------- */
L.demo = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const phone = d.frame === 'phone', steps = d.steps || [];
  if (phone && steps.length) page.classList.add('php'); // landscape: HP memakai tinggi layar penuh di sisi kanan, bukan sisa ruang di bawah judul
  const body = h('div', 'body'), g = h('div', 'demo ' + (phone ? 'dphone' : 'dwide'));
  const list = h('div', 'dl'), ats = steps.map((s, i) => A(s.at, 1 + i * 2)), rows = [];
  steps.forEach((s, i) => { const r = h('div', 'ds surface blk', `<div class="dn t">${i + 1}</div><div class="dtx t">${esc(s.label)}</div>`); list.appendChild(r); rows.push(r); R(S, r, 'left', ats[i], 0.55); });
  const fr = h('div', 'dframe blk ' + (d.frame || 'browser'));
  if ((d.frame || 'browser') === 'browser') fr.appendChild(h('div', 'dbar', `<i></i><i></i><i></i>${d.url ? `<span class="t">${esc(d.url)}</span>` : ''}`));
  const vw = h('div', 'vw'), cam = h('div', 'cam'); vw.appendChild(cam); fr.appendChild(vw);
  const shots = [{ im: loadImg(d.src), at: -9 }]; cam.appendChild(shots[0].im);
  steps.forEach((s, i) => { if (s.src) { const im = loadImg(s.src); cam.appendChild(im); shots.push({ im, at: ats[i] }); } });
  const mark = h('div', 'dmark'), cur = h('div', 'dcur', phone ? '<b class="tap"></b>' : '<b class="ring"></b><svg viewBox="0 0 24 24" width="52" height="52"><path d="M5 2.5v17l4.6-4.3 2.9 6.4 3-1.4-2.9-6.2h6.3z" fill="var(--text)" stroke="var(--bg)" stroke-width="1.6" stroke-linejoin="round"/></svg>');
  vw.append(mark, cur);
  if (steps.length) g.append(list, fr); else g.append(fr), g.classList.add('solo');
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
  R(S, fr, 'rise', A(d.frameAt, 0.35), 0.7); focusOn(S, rows, ats);
  if (steps.length) S.lastEnd = Math.max(S.lastEnd, ats[ats.length - 1] + 1.1);
  const MOVE = 0.9, showCur = d.cursor !== false;
  S.ticks.push(t => {
    const w = vw.clientWidth, H = vw.clientHeight; if (!w) return;
    let act = 0; shots.forEach((s, i) => { if (t >= s.at) act = i; });
    shots.forEach((s, i) => { s.im.style.opacity = i === 0 ? 1 : clamp((t - s.at) / 0.3); });
    const im = shots[act].im, ih = im.naturalWidth ? w * im.naturalHeight / im.naturalWidth : H;
    const wide = { s: 1, x: w / 2, y: Math.min(ih, H) / 2 };
    const shot = s => { if (!s || s.w == null) return wide; const rw = s.w * w, rh = (s.h || 0.1) * ih;
      return { s: s.zoom === false ? 1 : clamp(Math.min(w * 0.6 / rw, H * 0.6 / rh), 1, d.maxZoom || 2.2), x: (s.x + s.w / 2) * w, y: (s.y + (s.h || 0.1) / 2) * ih }; };
    const keys = steps.map((s, i) => ({ at: ats[i] - 0.15, c: shot(s) })); if (typeof d.wideAt === 'number') keys.push({ at: d.wideAt - 0.15, c: wide });
    const fix = c => ({ s: c.s, tx: clamp(w / 2 - c.x * c.s, w - w * c.s, 0), ty: clamp(H / 2 - c.y * c.s, Math.min(0, H - ih * c.s), 0) });
    let a = fix(wide); for (const k of keys) { const p = easeIO(clamp((t - k.at) / MOVE)); if (p <= 0) break; const b = fix(k.c); a = { s: lerp(a.s, b.s, p), tx: lerp(a.tx, b.tx, p), ty: lerp(a.ty, b.ty, p) }; }
    cam.style.transform = `translate(${a.tx}px,${a.ty}px) scale(${a.s})`;
    let i = -1; ats.forEach((x, k) => { if (t >= x) i = k; });
    const gone = typeof d.wideAt === 'number' && t >= d.wideAt, s = steps[i];
    const box = q => ({ l: a.tx + q.x * w * a.s, t: a.ty + q.y * ih * a.s, w: q.w * w * a.s, h: (q.h || 0.1) * ih * a.s });
    const vis = s && s.w != null && !gone ? clamp((t - ats[i] - 0.5) / 0.25) : 0; mark.style.opacity = vis;
    if (vis) { const b = box(s), m = 8; Object.assign(mark.style, { left: b.l - m + 'px', top: b.t - m + 'px', width: b.w + 2 * m + 'px', height: b.h + 2 * m + 'px' }); }
    // kursor meluncur dari target sebelumnya; "klik" tepat setelah kamera tiba
    if (!showCur || !s || s.w == null || s.click === false) { cur.style.opacity = 0; return; }
    const b = box(s), to = { x: b.l + b.w * 0.88, y: b.t + b.h * 0.78 }, pv = steps[i - 1], pb = pv && pv.w != null ? box(pv) : null;
    const fr0 = pb ? { x: pb.l + pb.w * 0.88, y: pb.t + pb.h * 0.78 } : { x: w * 0.92, y: H * 0.94 }, p = easeIO(clamp((t - ats[i]) / 0.8));
    cur.style.opacity = gone ? 0 : clamp((t - ats[0]) / 0.25);
    cur.style.transform = `translate(${lerp(fr0.x, to.x, p)}px,${lerp(fr0.y, to.y, p)}px)`;
    const r = clamp((t - ats[i] - 0.85) / 0.45), rb = cur.querySelector('b'); rb.style.opacity = phone ? (0.9 - 0.35 * Math.sin(Math.PI * r)) : (r > 0 && r < 1 ? 1 - r : 0); rb.style.transform = phone ? `scale(${1 - 0.25 * Math.sin(Math.PI * r)})` : `scale(${0.3 + r})`;
  });
};

/* ---------- reveal: sebelum/sesudah, garis pembelah bergeser saat diucapkan ---------- */
L.reveal = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'), g = h('div', 'rev blk'), b = d.before || {}, a = d.after || {}, at = A(a.at, 2.5), stop = d.split != null ? d.split : 0.5;
  const fr = h('div', 'rfm'), i1 = loadImg(b.src), i2 = loadImg(a.src, 'af'), bar = h('div', 'rb', `<b>${icon('arrow')}</b>`);
  fr.append(i1, i2, bar);
  const cap = h('div', 'rcap', `<div class="rc t">${esc(b.label)}</div><div class="rc r t hl">${esc(a.label)}</div>`);
  // bingkai mengikuti rasio gambar → tidak ada isi yang terpotong (dibatasi tinggi yang tersedia)
  S.ticks.push(() => {
    if (!i1.naturalWidth) return; const r = clamp(i1.naturalWidth / i1.naturalHeight, 0.6, 2.8), aw = body.clientWidth; if (!aw) return;
    if (PORTRAIT) { const mh = S.el.classList.contains('fit1') ? 600 : 760, wd = Math.min(aw, mh * r); g.style.width = wd + 'px'; fr.style.height = wd / r + 'px'; }
    else g.style.width = Math.min(aw, fr.clientHeight * r) + 'px';
  });
  g.append(fr, cap); body.appendChild(g); page.appendChild(body); root.appendChild(page);
  R(S, g, 'rise', 0.35, 0.7); R(S, cap.children[1], 'fade', at + 0.2, 0.5); S.lastEnd = Math.max(S.lastEnd, at + 2);
  S.ticks.push(t => { // sapu hampir penuh dulu (hasil terlihat utuh), lalu berhenti di tengah untuk dibandingkan
    const u = t - at, x = 1 - lerp(0, 0.96, easeIO(clamp(u / 1))) + lerp(0, stop - 0.04, easeIO(clamp((u - 1.3) / 0.7)));
    i2.style.clipPath = `inset(0 0 0 ${x * 100}%)`; bar.style.left = x * 100 + '%'; bar.style.opacity = u > 0 ? 1 : 0;
  });
};

/* ---------- swap: satu kalimat, satu kata yang berganti tepat saat diucapkan ---------- */
L.swap = (S, d, root) => {
  const w = h('div', 'l-swap'), items = d.items || [], ats = items.map((it, i) => (i ? A(it.at, 0.6 + i * 1.2) : Math.min(A(it.at, 0.6), 0.9))), D = 0.34; // kata pertama hadir sejak awal → kalimat tidak pernah bolong
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); w.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const a = h('div', 'swl t blk', rich(d.before)); w.appendChild(a); R(S, a, 'rise', 0.2, 0.6);
  const slot = h('div', 'swp blk'), ws = items.map(it => slot.appendChild(h('div', 'sww', (it.icon ? icon(it.icon) : '') + `<span class="t">${esc(it.text)}</span>`)));
  w.appendChild(slot); R(S, slot, 'rise', ats[0] - 0.1, 0.55);
  if (d.after) { const b = h('div', 'swl t blk', rich(d.after)); w.appendChild(b); R(S, b, 'rise', A(d.afterAt, 0.45), 0.6); }
  root.appendChild(w); S.lastEnd = Math.max(S.lastEnd, ats[ats.length - 1] + D);
  S.ticks.push(t => {
    let i = 0; ats.forEach((x, k) => { if (t >= x) i = k; });
    const p = i ? easeIO(clamp((t - ats[i]) / D)) : 1, wd = ws.map(e => e.offsetWidth);
    // kata lama naik dan kata baru menyusul dengan kemajuan yang SAMA → tidak pernah bersentuhan
    ws.forEach((e, k) => { const on = k === i || (k === i - 1 && p < 1); e.style.opacity = on ? 1 : 0; e.style.transform = `translateY(${k === i ? 100 * (1 - p) : k === i - 1 ? -100 * p : 0}%)`; });
    slot.style.width = lerp(i ? wd[i - 1] : wd[0], wd[i], p) + 'px';
  });
};

/* ---------- search: mengetik kata kunci, daftar menyaring dirinya ---------- */
L.search = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'), g = h('div', 'srch'), items = d.items || [], hit = new Set([].concat(d.match || 1).map(x => x - 1));
  const q = [...String(d.query || '')], t0 = A(d.typeAt, 1.2), td = A(d.typeDur, q.length * 0.1), fa = A(d.filterAt, t0 + td + 0.37);
  const box = h('div', 'sbox surface blk', `${icon('search')}<div class="sq"><span class="sqt t"></span><i class="caret"></i><span class="sqp t">${esc(d.placeholder || (/^en/i.test(M.lang || '') ? 'Search' : 'Cari'))}</span></div>`);
  const tx = box.querySelector('.sqt'), car = box.querySelector('.caret'), ph = box.querySelector('.sqp');
  g.appendChild(box); R(S, box, 'rise', 0.4, 0.6);
  const list = h('div', 'srs'), rows = items.map((it, i) => {
    const o = h('div', 'srw blk'), r = h('div', 'srr surface', `<div class="badge">${icon(it.icon || 'file')}</div><div class="tx"><div class="ct t">${esc(it.title)}</div>${it.text ? `<div class="cx t">${esc(it.text)}</div>` : ''}</div>`);
    o.appendChild(r); list.appendChild(o); R(S, r, 'rise', 0.55 + i * 0.08, 0.5); return { o, r };
  });
  g.appendChild(list); body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
  S.lastEnd = Math.max(S.lastEnd, fa + 1); S.checks = [Math.min(t0, fa) - 0.05];   // sebelum disaring = saat paling penuh → ikut diperiksa auto-fit & lint
  const miss = rows.filter((_, i) => !hit.has(i));
  S.ticks.push(t => {
    const n = Math.floor(clamp((t - t0) / td) * q.length + 1e-6), typing = t >= t0 && t < t0 + td;
    const s = q.slice(0, n).join(''); if (tx.textContent !== s) tx.textContent = s;
    ph.style.display = n ? 'none' : ''; car.style.opacity = t < t0 - 0.4 || t > fa + 0.6 ? 0 : typing || Math.floor(t / 0.5) % 2 === 0 ? 1 : 0;
    miss.forEach(({ o, r }, i) => {                              // pudar dulu, baru menutup: sisa daftar naik ke tempat aslinya
      const a = fa + i * 0.05; o.style.opacity = 1 - clamp((t - a) / 0.22); const p = easeIO(clamp((t - a - 0.18) / 0.45));
      o.style.height = p > 0 ? r.offsetHeight * (1 - p) + 'px' : ''; o.style.marginTop = p > 0 && o !== list.firstChild ? `calc(var(--g)*${(1 - p).toFixed(4)})` : ''; o.style.visibility = p >= 1 ? 'hidden' : '';
    });
    const first = rows.find((_, i) => hit.has(i)); if (first && first.o !== list.firstChild) { let p = 1; for (const m of miss) { if (m.o.compareDocumentPosition(first.o) & 4) p = Math.min(p, easeIO(clamp((t - fa - miss.indexOf(m) * 0.05 - 0.18) / 0.45))); } first.o.style.marginTop = `calc(var(--g)*${(1 - p).toFixed(4)})`; }
    rows.forEach(({ r }, i) => { if (hit.has(i)) r.style.setProperty('--on', clamp((t - fa - 0.5) / 0.3).toFixed(3)); });
  });
};

/* ---------- hub: banyak sumber → satu pusat (dir "in"), atau satu pusat → banyak tujuan ("out") ---------- */
L.hub = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'), g = h('div', 'hub' + (d.dir === 'out' ? ' out' : '')), items = d.items || [], ats = items.map((it, i) => A(it.at, 1 + i)), c = d.hub || {};
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'), list = h('div', 'hbl'); svg.setAttribute('class', 'hbs');
  const cards = items.map((it, i) => { const e = h('div', 'hbi surface blk', `<div class="badge">${icon(it.icon || 'check')}</div><div class="ct t">${esc(it.title)}</div>`); list.appendChild(e); R(S, e, d.dir === 'out' ? 'right' : 'left', ats[i], 0.55); return e; });
  const core = h('div', 'hbc blk', `<div class="hbn">${c.logo ? '' : icon(c.icon || 'layers')}</div><div class="hbt t">${esc(c.label || '')}</div>`), node = core.querySelector('.hbn');
  if (c.logo) { node.classList.add('lg'); node.appendChild(loadImg(M.logo)); }
  g.append(svg, list, core); body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
  R(S, node, 'pop', 0.4, 0.6); R(S, core.querySelector('.hbt'), 'fade', 0.6, 0.5); if (!c.logo) drawIcon(S, node, 0.6, 0.8); focusOn(S, cards, ats);
  const LN = items.map(() => { const p = document.createElementNS(NS, 'path'), o = document.createElementNS(NS, 'circle'); p.setAttribute('pathLength', '1'); o.setAttribute('r', '11'); svg.append(p, o); return { p, o }; });
  const last = A(c.at, Math.max(...ats) + 0.7); S.lastEnd = Math.max(S.lastEnd, last + 0.3);
  S.ticks.push(t => {
    const out = d.dir === 'out', hx = core.offsetLeft + node.offsetLeft + (out ? node.offsetWidth : 0), hy = core.offsetTop + node.offsetTop + node.offsetHeight / 2;
    cards.forEach((e, i) => {
      const ix = list.offsetLeft + e.offsetLeft + (out ? 0 : e.offsetWidth), iy = list.offsetTop + e.offsetTop + e.offsetHeight / 2, m = (ix + hx) / 2;
      const { p, o } = LN[i], a = out ? [hx, hy, ix, iy] : [ix, iy, hx, hy]; p.setAttribute('d', `M${a[0]} ${a[1]}C${m} ${a[1]} ${m} ${a[3]} ${a[2]} ${a[3]}`);
      const k = easeIO(clamp((t - ats[i] - (out ? -0.25 : 0.25)) / 0.5)); p.style.strokeDasharray = '1.02 1.02'; p.style.strokeDashoffset = 1.02 * (1 - k); p.style.opacity = k > 0 ? 1 : 0;
      const u = t - ats[i] - 0.8, v = (u % 1.8) / 1.8, q = u > 0 ? p.getPointAtLength(p.getTotalLength() * v) : null; o.style.opacity = q ? Math.min(1, 6 * v, 6 * (1 - v)) : 0; if (q) { o.setAttribute('cx', q.x); o.setAttribute('cy', q.y); }
    });
    const z = clamp((t - last) / 0.5); node.style.scale = 1 + 0.07 * Math.sin(Math.PI * z);   // pusat berdenyut sekali: saat namanya diucapkan (hub.cue), atau setelah semua tersambung
  });
};
