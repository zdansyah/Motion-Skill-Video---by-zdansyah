'use strict';
/* ==========================================================================
   Motion runtime — SEMUA animasi ditentukan oleh satu fungsi: seek(t).
   Tidak ada requestAnimationFrame/setTimeout yang menentukan tampilan,
   jadi frame ke-N selalu identik dan tidak mungkin "lari" dari audio.
   Waktu cue (`at`) sudah dihitung dari timing kata TTS oleh build.py.
   ========================================================================== */
const Q = new URLSearchParams(location.search);
const RENDER = Q.has('render');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const easeOut = p => 1 - Math.pow(1 - p, 3);

let TL, ICONS, M, stage, scenes = [], chromeEls = {}, capChunks = [], capEl, PORTRAIT = false, fx = {};
const cols = (g, n) => { if (!PORTRAIT) g.style.gridTemplateColumns = `repeat(${n},1fr)`; };

const esc = s => String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
const rich = s => esc(s).replace(/\*([^*]+)\*/g, '<span class="hl">$1</span>');
const h = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
const icon = (name, cls = '') =>
  `<svg class="ico ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ICONS.sparkles}</svg>`;
const asset = p => '/project/' + String(p).replace(/^\/+/, '');

/* ---------- animation vocabulary (hanya ini yang dipakai: konsisten) ---------- */
const KF = {
  growy: [{ transform: 'scaleY(0)' }, { transform: 'scaleY(1)' }],
  rise:  [{ opacity: 0, transform: 'translateY(40px)' }, { opacity: 1, transform: 'translateY(0)' }],
  fade:  [{ opacity: 0 }, { opacity: 1 }],
  pop:   [{ opacity: 0, transform: 'scale(.72)' }, { opacity: 1, transform: 'scale(1)' }],
  left:  [{ opacity: 0, transform: 'translateX(-64px)' }, { opacity: 1, transform: 'translateX(0)' }],
  right: [{ opacity: 0, transform: 'translateX(64px)' }, { opacity: 1, transform: 'translateX(0)' }],
  growx: [{ transform: 'scaleX(0)' }, { transform: 'scaleX(1)' }],
  word:  [{ transform: 'translateY(115%)' }, { transform: 'translateY(0)' }],
  settle: [{ transform: 'scale(1.05)' }, { transform: 'scale(1)' }],
};
const EASE = {
  growy: 'cubic-bezier(.3,.7,.2,1)',
  rise: 'cubic-bezier(.2,.8,.2,1)', fade: 'ease-out', pop: 'cubic-bezier(.34,1.45,.64,1)',
  left: 'cubic-bezier(.2,.8,.2,1)', right: 'cubic-bezier(.2,.8,.2,1)',
  growx: 'cubic-bezier(.3,.7,.2,1)', word: 'cubic-bezier(.2,.9,.2,1)', settle: 'cubic-bezier(.16,1,.3,1)',
};

function R(S, el, kind, at, dur = 0.6) {
  const a = el.animate(KF[kind], { duration: dur * 1000, delay: at * 1000, fill: 'both', easing: EASE[kind] });
  a.pause();
  S.anims.push(a); busy(S, at, dur);
  if (kind !== 'settle' && kind !== 'growx' && kind !== 'growy') el._at = at;   // saat elemen mulai terlihat → dipakai lint waktu baca
  S.lastEnd = Math.max(S.lastEnd, at + dur);
  return a;
}
/* catatan "ada yang bergerak" [mulai, selesai] → lint mencari bagian layar yang diam terlalu lama */
const busy = (S, at, dur) => S.busy.push([at, at + dur]);
function tick(S, at, dur, fn) {
  busy(S, at, dur);
  S.ticks.push(local => fn(easeOut(clamp((local - at) / dur))));
  S.lastEnd = Math.max(S.lastEnd, at + dur);
}
function words(S, el, text, at, step = 0.07, when = null, dur = 0.7) {   // when[i] = waktu kata ke-i (dari ucapan)
  let i = 0, last = null, lastSp = null;
  const parts = [...String(text).matchAll(/\*([^*]+)\*|([^*]+)/g)];
  for (const m of parts) {
    const hl = !!m[1], raw = m[1] || m[2];
    const toks = raw.split(/\s+/).filter(Boolean);
    toks.forEach((w, k) => {
      // tanda baca yang menempel langsung setelah kata tersorot ("*kata*,") ikut kata itu, bukan kata baru
      if (k === 0 && !hl && last && /^\S/.test(raw) && /^[.,;:!?…)"”]+$/.test(w)) { last.textContent += w; return; }
      const o = h('span', 'w'); const n = h('span', 'wi' + (hl ? ' hl' : ''), esc(w));
      o.appendChild(n); el.appendChild(o);
      if (lastSp && k === 0 && last && !/^\s/.test(raw) && hl) { /* sorot menempel ke kata sebelumnya */ }
      lastSp = document.createTextNode(' '); el.appendChild(lastSp);
      R(S, n, 'word', when && when[i] != null ? when[i] : at + i * step, dur); i++; last = n;
    });
  }
}
/* waktu bawaan elemen kepala (judul/eyebrow). Scene PERTAMA: sudah tampil di frame 0 (frame itu = thumbnail). Bila scene masuk lewat transisi, judul sudah ikut terbawa → tidak ada layar kosong. */
const H = (S, at) => (S.pre || S.first ? -2 : S.tr.type === 'wipe' ? Math.max(0, at - 0.15) : at);
const HW = (S, at) => (S.first ? -2 : S.pre ? -0.15 : H(S, at));   // judul per kata: tetap terlihat bergerak saat transisi
const item = (S, el, at) => { S.items.push({ el, at }); return el; };
/* penjelasan item menyusul judulnya saat diucapkan (`textCue`); tempatnya sudah disediakan sejak awal → tidak ada yang bergeser */
const late = (S, c, it) => { const x = c.querySelector('.cx, .lab'), at = A(it.textAt, it.labelAt); if (x && typeof at === 'number') R(S, x, 'rise', at, 0.55); };
const A = (v, dflt) => (typeof v === 'number' ? v : dflt);
const fmtNum = (v, dec, group = true) => new Intl.NumberFormat(M.lang || 'id-ID', { minimumFractionDigits: dec, maximumFractionDigits: dec, useGrouping: group }).format(v);

/* ---------- klip video user ----------
   build.py sudah memecah klip jadi gambar per frame; di sini cukup menggambar frame yang tepat untuk waktu `local`.
   Gambar didekode asinkron → render menunggu framesReady() sebelum memotret, jadi tidak ada frame telat. */
const PEND = []; let NOCLIP = false;
window.framesReady = () => Promise.all(PEND.splice(0));
function clipView(S, c) {
  const cv = h('canvas', 'clipv'); cv.width = c.w; cv.height = c.h; cv.style.objectFit = c.fit || 'cover'; cv.style.objectPosition = c.align || 'center';
  const g = cv.getContext('2d', { alpha: false }); let want = -1;
  S.ticks.push(local => {
    let k = Math.floor((local - c.off) * TL.fps + 0.01); k = c.loop ? ((k % c.n) + c.n) % c.n : clamp(k, 0, c.n - 1);
    if (NOCLIP || k === want) return; want = k;
    const im = new Image(); im.src = asset(`${c.dir}/${String(k + 1).padStart(5, '0')}.jpg`);
    const p = im.decode().then(() => { if (want === k) g.drawImage(im, 0, 0, c.w, c.h); });
    if (RENDER) PEND.push(p); else p.catch(() => {});
  });
  busy(S, Math.max(c.off, -1), c.loop ? S.dur + 9 : c.n / TL.fps);
  return cv;
}

/* ---------- headline block used by most layouts ---------- */
function head(S, d, wrap) {
  const box = h('div', 'hd-wrap blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); box.appendChild(e); R(S, e, 'fade', H(S, 0.1), 0.5); }
  const t = h('h1', 'hd t', rich(d.headline || d.title || ''));
  box.appendChild(t); R(S, t, 'rise', A(d.headlineAt, H(S, 0.18)), 0.7);
  wrap.appendChild(box);
  return box;
}

/* ========================= LAYOUTS ========================= */
const L = {};

L.title = (S, d, root) => {
  const w = h('div', 'l-title'); const left = h('div', 'left');
  if (M.logo) { const lg = h('img', 'logo'); lg.src = asset(M.logo); left.appendChild(lg); R(S, lg, 'fade', H(S, 0.1), 0.6); }
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); left.appendChild(e); R(S, e, 'fade', H(S, 0.2), 0.6); }
  const t = h('h1', 'hd xl t blk'); words(S, t, d.title, A(d.titleAt, HW(S, 0.3))); left.appendChild(t);
  if (d.subtitle) { const s = h('p', 'lede sub t blk', rich(d.subtitle)); left.appendChild(s); R(S, s, 'rise', A(d.subtitleAt, 1.0), 0.7); }
  const art = h('div', 'art blk');
  art.innerHTML = `<svg viewBox="0 0 560 560"><g class="r1"><circle cx="280" cy="280" r="268" fill="none" stroke="var(--accent)" stroke-opacity=".5" stroke-width="3" stroke-dasharray="2 16" stroke-linecap="round"/><circle cx="280" cy="12" r="9" fill="var(--accent)"/></g><g class="r2"><circle cx="280" cy="280" r="200" fill="none" stroke="var(--accent)" stroke-opacity=".35" stroke-width="3"/><circle cx="480" cy="280" r="9" fill="var(--accent)"/></g></svg><div class="core">${icon(d.icon || 'sparkles')}</div>`;
  w.append(left, art); root.appendChild(w);
  if (S.tr.type !== 'morph') R(S, art, 'pop', H(S, 0.35), 0.9);
  const r1 = art.querySelector('.r1'), r2 = art.querySelector('.r2');
  S.ticks.push(local => { r1.style.transformOrigin = '280px 280px'; r1.style.transform = `rotate(${local * 9}deg)`; r2.style.transformOrigin = '280px 280px'; r2.style.transform = `rotate(${-local * 14}deg)`; });
};

L.outro = (S, d, root) => {
  L.title(S, d, root);
  if (d.items && d.items.length) {
    const c = h('div', 'chips'); S.el.querySelector('.left').appendChild(c);
    d.items.forEach((it, i) => {
      const k = h('div', 'chip surface blk t', icon(it.icon || 'check') + `<span>${esc(it.text)}</span>`);
      c.appendChild(k); R(S, k, 'pop', A(it.at, 1.4 + i * 0.3), 0.6);
    });
  }
};

L.section = (S, d, root) => {
  const w = h('div', 'l-section');
  const n = h('div', 'num t blk', String(d.number != null ? d.number : S.index).padStart(2, '0'));
  const tx = h('div', 'txt blk');
  if (d.eyebrow) tx.appendChild(h('div', 'eyebrow t', esc(d.eyebrow)));
  const t = h('h1', 'hd xl t'); words(S, t, d.title, A(d.titleAt, HW(S, 0.35))); tx.appendChild(t);
  if (d.subtitle) { const s = h('p', 'lede t', rich(d.subtitle)); tx.appendChild(s); R(S, s, 'rise', A(d.subtitleAt, 1.0), 0.7); }
  w.append(n, tx); root.appendChild(w);
  R(S, n, 'left', H(S, 0.15), 0.8);
};

L.bullets = (S, d, root) => {
  const w = h('div', 'l-bullets'); const left = h('div', 'blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); left.appendChild(e); R(S, e, 'fade', H(S, 0.1), 0.5); }
  const t = h('h1', 'hd t', rich(d.headline)); left.appendChild(t); R(S, t, 'rise', A(d.headlineAt, H(S, 0.18)), 0.7);
  if (d.lede) { const l = h('p', 'lede t', rich(d.lede)); left.appendChild(l); R(S, l, 'rise', A(d.ledeAt, 0.5), 0.7); }
  const st = h('div', 'stack');
  (d.items || []).forEach(it => {
    const c = h('div', 'card surface blk', `<div class="badge">${icon(it.icon || 'check')}</div><div class="tx"><div class="ct t">${esc(it.title)}</div>${it.text ? `<div class="cx t">${esc(it.text)}</div>` : ''}</div>`);
    st.appendChild(c); R(S, item(S, c, A(it.at, 1)), 'right', A(it.at, 1), 0.65); late(S, c, it);
  });
  w.append(left, st); root.appendChild(w);
};

L.steps = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'steps'); const n = (d.items || []).length;
  cols(g, n);
  (d.items || []).forEach((it, i) => {
    const c = h('div', 'step surface blk', `<div class="no t">${i + 1}</div><div class="ct t">${esc(it.title)}</div>${it.text ? `<div class="cx t">${esc(it.text)}</div>` : ''}`);
    if (i > 0) c.appendChild(h('div', 'join', icon('arrow')));
    g.appendChild(c); R(S, item(S, c, A(it.at, 1)), 'rise', A(it.at, 1), 0.65); late(S, c, it);
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
};

L.stats = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'stats'); const n = (d.items || []).length;
  cols(g, n); g.dataset.n = n;
  (d.items || []).forEach(it => {
    const dec = it.decimals || 0;
    const v = h('div', 'val t hl', ''); const pre = it.prefix || '', suf = it.suffix || '';
    const c = h('div', 'tile surface blk'); c.append(v, h('div', 'lab t', esc(it.label)));
    g.appendChild(c); const at = A(it.at, 1);
    R(S, item(S, c, at), 'rise', at, 0.6); late(S, c, it);
    const grp = it.group !== false;
    v.textContent = pre + fmtNum(0, dec, grp) + suf;
    tick(S, at + 0.1, 1.3, p => { v.textContent = pre + fmtNum(it.value * p, dec, grp) + suf; });
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
};

L.split = (S, d, root) => {
  const w = h('div', 'l-split'); const left = h('div');
  const hb = h('div', 'blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); hb.appendChild(e); R(S, e, 'fade', H(S, 0.1), 0.5); }
  const t = h('h1', 'hd t', rich(d.headline)); hb.appendChild(t); R(S, t, 'rise', A(d.headlineAt, H(S, 0.18)), 0.7);
  if (d.lede) { const l = h('p', 'lede t', rich(d.lede)); hb.appendChild(l); R(S, l, 'rise', A(d.ledeAt, 0.5), 0.7); }
  left.appendChild(hb);
  if (d.items && d.items.length) {
    const p = h('div', 'pts');
    d.items.forEach(it => { const e = h('div', 'pt t', icon(it.icon || 'check') + `<span>${esc(it.text)}</span>`); p.appendChild(e); R(S, item(S, e, A(it.at, 1)), 'left', A(it.at, 1), 0.55); });
    left.appendChild(p);
  }
  const v = d.visual || { type: 'icon', icon: 'sparkles' };
  let panel;
  if (v.type === 'image') {
    panel = h('div', 'panel image blk surface'); const im = h('img'); im.src = asset(v.src); panel.appendChild(im);
  } else if (v.type === 'clip') {
    panel = h('div', 'panel image blk surface'); panel.appendChild(clipView(S, v));
  } else if (v.type === 'phone') {
    // mockup HP: screenshot di dalam bingkai; badge status (mis. "Tersambung") DI DALAM panel, tidak pernah melayang di atas judul
    panel = h('div', 'panel phone blk');
    if (v.badge) { const b = h('div', 'pill t', icon(v.badgeIcon || 'check') + `<span>${esc(v.badge)}</span>`); panel.appendChild(b); R(S, b, 'pop', A(v.badgeAt, 1.4), 0.5); }
    const dv = h('div', 'device'); const im = h('img'); im.src = asset(v.src); dv.appendChild(im); panel.appendChild(dv);
  } else if (v.type === 'code') {
    panel = h('div', 'panel code blk'); panel.appendChild(h('div', 'dots3', '<i></i><i></i><i></i>'));
    const base = A(v.at, 1);
    (v.lines || []).forEach((ln, i) => { const e = h('div', 'ln t', esc(ln) || ' '); panel.appendChild(e); R(S, e, 'fade', base + i * 0.28, 0.35); });
  } else {
    panel = h('div', 'panel icon blk'); panel.appendChild(h('div', 'big', icon(v.icon || 'sparkles')));
    (v.icons || []).slice(0, 4).forEach((n, i) => {
      const s = h('div', 'sat s' + i, icon(n));
      panel.appendChild(s); R(S, s, 'pop', A(v.at, 1) + 0.2 + i * 0.25, 0.6);
    });
  }
  w.append(left, panel); root.appendChild(w);
  if (S.tr.type !== 'morph') R(S, panel, 'pop', A(v.at, H(S, 0.4)), 0.8);
};

L.compare = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'cmp');
  const side = (o, cls, ico) => {
    const c = h('div', 'col surface blk ' + cls, `<div class="tt t">${esc(o.title)}</div>`);
    (o.points || []).forEach(p => {
      const e = h('div', 'pt t', icon(ico) + `<span>${esc(p.text || p)}</span>`); c.appendChild(e);
      if (typeof p.at === 'number') R(S, e, 'left', p.at, 0.5);
    });
    return c;
  };
  const a = side(d.left || {}, 'a', 'x'), b = side(d.right || {}, 'b', 'check');
  const vs = h('div', 'vs', 'VS');
  if (PORTRAIT) g.append(a, vs, b); else g.append(a, b, vs);  // portrait: VS duduk di sela kolom, tak pernah menimpa teks
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
  const la = A((d.left || {}).at, 1), lb = A((d.right || {}).at, 3);
  item(S, a, la); item(S, b, lb);
  R(S, a, 'left', la, 0.7); R(S, b, 'right', lb, 0.7); R(S, vs, 'pop', Math.min(la, lb) + 0.3, 0.5);
};

L.quote = (S, d, root) => {
  const w = h('div', 'l-quote');
  const m = h('div', 'mark', '<svg viewBox="0 0 124 92" width="124" height="92"><path fill="currentColor" d="M8 92V58C8 27 24 8 50 2l5 13C39 22 32 34 31 47h21v45zM70 92V58c0-31 16-50 42-56l5 13c-16 7-23 19-24 32h21v45z"/></svg>'); const q = h('div', 'q t blk'); words(S, q, d.text, S.first ? -2 : A(d.textAt, HW(S, 0.3)), 0.05, S.first ? null : d.textWordAt);
  w.append(m, q);
  if (d.author) { const b = h('div', 'by t', esc(d.author)); w.appendChild(b); R(S, b, 'rise', A(d.authorAt, 1.5), 0.6); }
  root.appendChild(w); R(S, m, 'pop', H(S, 0.1), 0.6);
};

L.timeline = (S, d, root) => {
  if (PORTRAIT) return timelineV(S, d, root);
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'tl'); const items = d.items || [], n = items.length;
  cols(g, n);
  items.forEach((it, i) => {
    const c = h('div', 'it blk');
    const when = h('div', 'when t', esc(it.label || '')); const rail = h('div', 'rail');
    const seg = h('div', 'seg'); seg.style.left = i === 0 ? '34px' : '0'; seg.style.right = i === n - 1 ? 'calc(100% - 34px)' : '0';
    if (n === 1) seg.style.display = 'none';
    const node = h('div', 'node'); rail.append(seg, node);
    c.append(when, rail, h('div', 'ct t', esc(it.title)));
    if (it.text) c.appendChild(h('div', 'cx t', esc(it.text)));
    g.appendChild(c);
    const at = A(it.at, 1); item(S, c, at);
    R(S, when, 'fade', at, 0.5); R(S, node, 'pop', at, 0.5); R(S, seg, 'growx', at, 0.6);
    R(S, c.querySelector('.ct'), 'rise', at + 0.1, 0.6);
    if (it.text) R(S, c.querySelector('.cx'), 'rise', A(it.textAt, at + 0.2), 0.6);
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
};

function timelineV(S, d, root) {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'tlv'); const items = d.items || [], n = items.length;
  items.forEach((it, i) => {
    const row = h('div', 'itv blk');
    const rail = h('div', 'rail'); const node = h('div', 'node'); rail.appendChild(node);
    let seg = null; if (i < n - 1) { seg = h('div', 'seg'); rail.appendChild(seg); }
    const c = h('div', 'cnt');
    c.append(h('div', 'when t', esc(it.label || '')), h('div', 'ct t', esc(it.title)));
    if (it.text) c.appendChild(h('div', 'cx t', esc(it.text)));
    row.append(rail, c); g.appendChild(row);
    const at = A(it.at, 1); item(S, row, at);
    R(S, node, 'pop', at, 0.5); R(S, c, 'rise', at + 0.05, 0.6); late(S, c, it);
    if (seg) { const nx = A(items[i + 1].at, at + 1); R(S, seg, 'growy', Math.max(at + 0.3, nx - 0.5), 0.5); }
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
}

L.bars = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'bars'); const items = d.items || [];
  const max = d.max || Math.max(...items.map(i => i.value));
  items.forEach(it => {
    const dec = it.decimals || 0, suf = it.suffix || d.suffix || '', pre = it.prefix || d.prefix || '';
    const r = h('div', 'bar blk', `<div class="nm t">${esc(it.label)}</div><div class="track"><div class="fill"></div></div><div class="vl t"></div>`);
    g.appendChild(r); const at = A(it.at, 1); item(S, r, at);
    const fill = r.querySelector('.fill'), vl = r.querySelector('.vl');
    R(S, r.querySelector('.nm'), 'left', at, 0.5);
    vl.textContent = pre + fmtNum(0, dec) + suf;
    S.anims.push(Object.assign(fill.animate([{ transform: 'translateX(-100%)' }, { transform: `translateX(${(clamp(it.value / max) - 1) * 100}%)` }],
      { duration: 1100, delay: (at + 0.1) * 1000, fill: 'both', easing: EASE.growx }), {})); S.anims[S.anims.length - 1].pause();
    tick(S, at + 0.1, 1.1, p => { vl.textContent = pre + fmtNum(it.value * p, dec) + suf; });
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
};

/* grafik garis: garis digambar sampai ke titik yang sedang diucapkan. Satu seri; teks memakai warna teks, warna aksen hanya untuk garisnya */
L.line = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const items = d.items || [], n = items.length, W = PORTRAIT ? 856 : 1680, Hh = PORTRAIT ? (M.captions ? 620 : 720) : (M.captions ? 440 : 540), top = 96, bot = 76;
  const body = h('div', 'body'), c = h('div', 'lc blk'); c.style.width = W + 'px'; c.style.height = Hh + 'px';
  const vs = items.map(i => i.value), hi = Math.max(...vs), lo = Math.min(...vs), base = d.min != null ? d.min : Math.min(0, lo), y0 = Hh - bot, cw = W / n;
  const P = items.map((it, i) => [cw * (i + 0.5), y0 - (it.value - base) / ((hi - base) || 1) * (y0 - top)]);
  const len = [0]; for (let i = 1; i < n; i++) len.push(len[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]));
  const dstr = 'M' + P.map(p => p.map(v => v.toFixed(1)).join(' ')).join('L');
  c.innerHTML = `<svg width="${W}" height="${Hh}" viewBox="0 0 ${W} ${Hh}"><path class="ar" d="${dstr}L${P[n - 1][0]} ${y0}L${P[0][0]} ${y0}Z"/><line class="ax" x1="0" x2="${W}" y1="${y0}" y2="${y0}"/><path class="ln" d="${dstr}"/></svg>`;
  const ar = c.querySelector('.ar'), ln = c.querySelector('.ln'), ats = items.map(i => A(i.at, 1));
  ln.style.strokeDasharray = `${len[n - 1]} ${len[n - 1] + 9}`;
  // nilai ditulis di titik yang disebut narasi + awal, akhir, dan puncak — bukan di semua titik
  const say = i => n <= 4 || !items[i].auto || i === 0 || i === n - 1 || vs[i] === hi, dec = d.decimals || 0;
  const arr = [ats[0]]; for (let i = 1; i < n; i++) arr.push(Math.max(ats[i], arr[i - 1]) + 0.4);   // garis berangkat saat titiknya disebut, tiba 0,4 dtk kemudian
  const arrive = i => arr[i];
  items.forEach((it, i) => {
    const x = h('div', 'lx t' + (i === n - 1 ? ' on' : ''), esc(it.label)); x.style.cssText = `left:${P[i][0] - cw / 2}px;width:${cw}px;top:${y0 + 16}px`; c.appendChild(x); R(S, x, 'fade', H(S, 0.45), 0.5);
    const dot = h('div', 'ld'); dot.style.cssText = `left:${P[i][0]}px;top:${P[i][1]}px`; c.appendChild(dot); R(S, dot, 'pop', arrive(i), 0.4);
    if (!say(i)) return;
    const valley = i > 0 && i < n - 1 && vs[i] < vs[i - 1] && vs[i] < vs[i + 1] && y0 - P[i][1] > 90;
    const v = h('div', 'lv t' + (i === n - 1 ? ' on' : ''), esc((it.prefix || d.prefix || '') + fmtNum(it.value, it.decimals ?? dec, it.group !== false) + (it.suffix || d.suffix || '')));
    v.dataset.x = P[i][0]; v.style.top = P[i][1] + (valley ? 22 : i === n - 1 ? -96 : -78) + 'px'; c.appendChild(v); R(S, v, 'fade', arrive(i), 0.35);
  });
  S.after.push(() => c.querySelectorAll('.lv').forEach(v => { v.style.left = clamp(+v.dataset.x - v.offsetWidth / 2, 0, W - v.offsetWidth) + 'px'; }));
  for (let i = 1; i < n; i++) busy(S, arr[i] - 0.4, 0.45);
  S.lastEnd = Math.max(S.lastEnd, arrive(n - 1) + 0.4);
  S.ticks.push(local => {
    let L_ = 0, X = P[0][0];
    for (let i = 1; i < n; i++) { const p = easeIO(clamp((local - arr[i] + 0.4) / 0.4)); if (p > 0) { L_ = len[i - 1] + (len[i] - len[i - 1]) * p; X = P[i - 1][0] + (P[i][0] - P[i - 1][0]) * p; } }
    ln.style.strokeDashoffset = (len[n - 1] - L_).toFixed(2); ln.style.opacity = L_ > 0 ? 1 : 0;
    ar.style.clipPath = `inset(0 ${(P[n - 1][0] - X).toFixed(1)}px 0 0)`; ar.style.opacity = L_ > 0 ? 1 : 0;
  });
  body.appendChild(c); page.appendChild(body); root.appendChild(page);
};

/* donat: bagian dari keseluruhan. Satu warna aksen, tua → muda sesuai urutan; angka langsung di keterangannya */
L.donut = (S, d, root) => {
  const w = h('div', 'l-donut'), left = h('div', 'dt'); head(S, d, left);
  const items = d.items || [], n = items.length, sum = items.reduce((a, i) => a + i.value, 0), tot = d.suffix === '%' ? 100 : sum, r = 220, C = 2 * Math.PI * r;
  const shade = i => `color-mix(in srgb, var(--accent) ${Math.round(100 - i * (68 / Math.max(1, n - 1)))}%, var(--bg))`;
  const ring = h('div', 'ring blk', `<svg viewBox="0 0 560 560"><circle class="tr" cx="280" cy="280" r="${r}"/>${items.map((_, i) => `<circle class="sl" cx="280" cy="280" r="${r}" style="stroke:${shade(i)}"/>`).join('')}</svg>`);
  if (d.center) ring.appendChild(h('div', 'mid', `<div class="mv t">${esc(d.center.value)}</div>${d.center.label ? `<div class="ml t">${esc(d.center.label)}</div>` : ''}`));
  R(S, ring, 'pop', H(S, 0.35), 0.7);
  const lg = h('div', 'lg'); let acc = 0; const dec = d.decimals || 0, gap = n > 1 ? 8 : 0;
  items.forEach((it, i) => {
    const at = A(it.at, 1), a = acc, len = it.value / tot * C; acc += len;
    const e = h('div', 'lr blk', `<i style="background:${shade(i)}"></i><span class="ln_ t">${esc(it.label)}</span><b class="lb_ t">${esc((d.prefix || '') + fmtNum(it.value, dec) + (d.suffix || ''))}</b>`);
    lg.appendChild(e); R(S, item(S, e, at), 'left', at, 0.55);
    const c = ring.querySelectorAll('.sl')[i];
    c.style.strokeDashoffset = (-a - gap / 2).toFixed(2);
    tick(S, at, 0.9, p => { const v = Math.max(0, len * p - gap); c.style.strokeDasharray = `${v.toFixed(2)} ${C.toFixed(2)}`; c.style.opacity = v > 0 ? 1 : 0; });
  });
  left.appendChild(lg); w.append(left, ring); root.appendChild(w);
};

/* klip video user memenuhi layar; teks di atasnya selalu di kotak solid supaya terbaca di gambar apa pun */
L.clip = (S, d, root) => {
  const cv = clipView(S, d.clip); cv.classList.add('full'); root.appendChild(cv);
  const w = h('div', 'l-clip' + (d.position === 'top' ? ' top' : ''));
  if (d.items && d.items.length) { const c = h('div', 'chips'); d.items.forEach((it, i) => { const k = h('div', 'chip surface blk t', icon(it.icon || 'check') + `<span>${esc(it.text)}</span>`); c.appendChild(k); R(S, k, 'pop', A(it.at, 1 + i * 0.4), 0.5); }); w.appendChild(c); }
  if (d.headline) {
    const b = h('div', 'cbox blk'); b.appendChild(h('h1', 'hd t', rich(d.headline))); if (d.lede) b.appendChild(h('p', 'lede t', rich(d.lede)));
    w.appendChild(b); R(S, b, 'rise', A(d.headlineAt, H(S, 0.4)), 0.6);
  }
  root.appendChild(w);
};

/* teks kinetik: satu kalimat pendek memenuhi layar, kata demi kata mengikuti ucapan, lalu diganti kalimat berikutnya */
L.kinetic = (S, d, root) => {
  const w = h('div', 'l-kinetic'), items = d.items || []; S.settles = [];
  items.forEach((it, i) => {
    const hook = S.first && i === 0;   // hook: kalimat pertama utuh sejak frame 0, kata kuncinya menyala saat diucapkan
    const at = hook ? -1 : A(it.at, 0.2), end = i < items.length - 1 ? A(items[i + 1].at, at + 1.5) : Infinity;
    const b = h('div', 'beat blk'), x = h('div', 'kt t');
    if (it.icon) { const ic = h('div', 'kic', icon(it.icon)); b.appendChild(ic); R(S, ic, 'pop', at, 0.5); }
    words(S, x, it.text, at, hook ? 0 : 0.07, hook ? null : it.wordAt, 0.45); b.appendChild(x); w.appendChild(b); b._at = Math.max(0, at); b._end = end;
    if (hook) {
      x.style.transformOrigin = '0 50%'; R(S, x, 'settle', 0, 0.5);
      [...x.querySelectorAll('.wi')].forEach((e, k) => {
        if (!e.matches('.hl')) return;
        const on = it.wordAt ? it.wordAt[k] : 0.3; busy(S, on, 0.2);
        S.ticks.push(local => { const q = (ramp(local, on, 0.18) * 100).toFixed(1) + '%'; e.style.backgroundColor = `color-mix(in srgb, var(--accent) ${q}, var(--tint))`; e.style.color = `color-mix(in srgb, var(--on-accent,#fff) ${q}, var(--accent))`; });
      });
    }
    // kalimat lama selesai pergi SEBELUM kalimat baru masuk → tidak pernah bertumpuk
    S.ticks.push(local => { const out = clamp((local - (end - 0.16)) / 0.15); b.style.opacity = local < at - 0.001 ? 0 : 1 - out; b.style.transform = out > 0 ? `translateY(${(-36 * out).toFixed(1)}px)` : 'none'; });
    const full = Math.max(at, ...(it.wordAt || [at + 0.5])) + 0.5;
    S.settles.push(Math.max(at + 0.05, Math.min(full, end - 0.2, S.dur - 0.45)));
  });
  root.appendChild(w);
};

/* ---------- demo aplikasi ----------
   Layar = screenshot asli user. Semua posisi dinormalkan ke LEBAR screenshot (1 = lebar layar), jadi tidak tergantung ukuran bingkai.
   Tiap kunjungan layar = satu `layer` dengan rangkaian gerak kamera sendiri; klik membuka layer berikutnya dari titik yang diklik. */
const DEV_RATIO = { phone: 2.05, browser: 9 / 16 };   // tinggi/lebar layar; sama dengan storyboard.py & theme.css
const mixv = (a, b, p) => Object.fromEntries(Object.keys(a).map(k => [k, a[k] + (b[k] - a[k]) * p]));
/* rangkaian gerak: tiap segmen berangkat dari posisi saat itu, sehingga boleh memotong segmen sebelumnya tanpa meloncat */
function path0(init) {
  const segs = [], at = t => { let v = init; for (const g of segs) if (t >= g.t) v = mixv(g.a, g.b, easeIO(clamp((t - g.t) / g.d))); return v; };
  return { at, to: (t, d, b) => segs.push({ a: at(t), t, d, b }) };
}
const CURSOR = '<svg viewBox="0 0 24 24" width="72" height="72"><path d="M3 2l7.2 18.4 2.7-7.5 7.5-2.7z" fill="#fff" stroke="#0B1020" stroke-width="1.6" stroke-linejoin="round"/></svg>';
L.demo = (S, d, root) => {
  const br = d.device === 'browser', ratio = DEV_RATIO[br ? 'browser' : 'phone'], items = d.items || [], scr = d.screens;
  const w = h('div', 'l-demo ' + (br ? 'browser' : 'phone')), left = h('div', 'dl'); head(S, d, left);
  const pts = h('div', 'pts');
  items.filter(it => it.text).forEach((it, i) => { const e = h('div', 'pt t', `<b>${i + 1}</b><span>${esc(it.text)}</span>`); pts.appendChild(e); R(S, item(S, e, it.at), 'left', it.at, 0.5); });
  if (pts.children.length) left.appendChild(pts);
  const dv = h('div', 'dv blk'), fr = h('div', 'frame'), screen = h('div', 'screen');
  if (br) fr.appendChild(h('div', 'urlbar', '<i></i><i></i><i></i>' + (d.url ? `<span class="url t">${esc(d.url)}</span>` : '')));
  fr.appendChild(screen); dv.appendChild(fr); w.append(left, dv); root.appendChild(w);
  R(S, dv, 'pop', A(d.at, H(S, 0.35)), 0.8);

  const visits = [], open = (n, t, from) => {
    const el = h('div', 'layer'), pl = h('div', 'plane'), im = h('img', 'shot'); im.src = asset(scr[n].src); pl.appendChild(im); el.appendChild(pl); screen.appendChild(el);
    const v = { el, pl, t, from, H: scr[n].h / scr[n].w, W: scr[n].w, y: 0, cam: path0({ x: 0, y: 0, z: 1 }) }; visits.push(v); return v;
  };
  // bidang pandang yang memusatkan target, tanpa pernah melewati tepi screenshot
  const view = (v, g, z) => ({ z, x: clamp(g.x + g.w / 2 - 0.5 / z, 0, 1 - 1 / z), y: clamp(g.y + g.h / 2 - ratio / 2 / z, 0, Math.max(0, v.H - ratio / z)) });
  let V = open(0, -9, null); const taps = []; S.settles = [];
  items.forEach((it, i) => {
    const v = V, at = it.at, r = it.target && it.target.map(n => n / v.W), g = r && { x: r[0], y: r[1], w: r[2], h: r[3] };
    let end = at + 0.6;
    if (it.do === 'tap') {
      const c = it.clickAt, z = it.zoom || clamp(0.9 / g.w, 1, br ? 1.6 : 1.4), hit = h('div', 'hit');
      Object.assign(hit.style, { left: g.x * 100 + '%', top: g.y / v.H * 100 + '%', width: g.w * 100 + '%', height: g.h / v.H * 100 + '%' }); v.pl.appendChild(hit);
      v.cam.to(at, 0.55, view(v, g, z));
      taps.push({ at, c, v, g, hit, go: it.go }); end = c;
      const next = items[i + 1];
      if (it.go) V = open(it.go - 1, c, taps[taps.length - 1]);
      else if (!next || next.at > c + 0.9) { v.cam.to(c + 0.45, 0.5, { x: 0, y: v.y, z: 1 }); busy(S, c, 0.95); }
      busy(S, at, c - at + 0.45); S.lastEnd = Math.max(S.lastEnd, c + 0.95);
    } else if (it.do === 'zoom') { v.cam.to(at, 0.6, view(v, g, it.zoom || clamp(0.86 / g.w, 1.2, 2.5))); busy(S, at, 0.6); }
    else if (it.do === 'scroll') { v.y = Math.min(it.to / v.W, Math.max(0, v.H - ratio)); v.cam.to(at, 0.8, { x: 0, y: v.y, z: 1 }); busy(S, at, 0.8); end = at + 0.85; }
    else if (it.do === 'show') { V = open(it.go - 1, at, null); busy(S, at, 0.4); }
    S.settles.push(end); S.lastEnd = Math.max(S.lastEnd, end);
  });
  S.settles.push(S.lastEnd + 0.05); S.settles = S.settles.map(t => clamp(t, 0.6, S.dur - 0.45)).filter((t, i, a) => !i || t - a[i - 1] > 0.3);

  const cur = h('div', 'cur' + (br ? '' : ' dot'), br ? CURSOR : ''); if (taps.length) screen.appendChild(cur);
  // posisi kursor di layar: berangkat dari posisi terakhir, menuju target yang ikut bergerak bersama kamera
  // tombol lebar ditekan agak ke kanan supaya tulisannya tidak tertutup
  const tgt = (k, t) => { const c = k.v.cam.at(k.go ? Math.min(t, k.c) : t), fx = br ? 0.72 : k.g.w > 0.4 ? 0.84 : 0.5; return { x: (k.g.x + k.g.w * fx - c.x) * c.z, y: (k.g.y + k.g.h * (br ? 0.6 : 0.5) - c.y) * c.z }; };
  const cursor = t => { let p = { x: 0.8, y: ratio * 1.12 }; for (const k of taps) if (t >= k.at) p = mixv(k.p0, tgt(k, t), easeIO(clamp((t - k.at) / 0.6))); return p; };
  taps.forEach(k => { k.p0 = { x: 0.8, y: ratio * 1.12 }; }); taps.forEach((k, i) => { if (i) { const all = taps.splice(i); k.p0 = cursor(k.at); taps.push(...all); } });
  S.ticks.push(local => {
    const px = screen.clientWidth;
    for (const v of visits) {
      const on = local >= v.t; v.el.style.display = on ? 'block' : 'none'; if (!on) continue;
      const c = v.cam.at(local); v.pl.style.transform = `translate(${(-c.x * c.z * px).toFixed(2)}px,${(-c.y * c.z * px).toFixed(2)}px) scale(${c.z.toFixed(5)})`;
      const p = clamp((local - v.t) / 0.4);
      if (v.from && p < 1) { const o = tgt(v.from, v.t), R_ = Math.hypot(Math.max(o.x, 1 - o.x), Math.max(o.y, ratio - o.y)) * easeIO(p); v.el.style.clipPath = `circle(${(R_ * px).toFixed(1)}px at ${(o.x * px).toFixed(1)}px ${(o.y * px).toFixed(1)}px)`; }
      else v.el.style.clipPath = 'none';
      v.el.style.opacity = v.from || v.t < 0 ? 1 : ramp(local, v.t, 0.3);
    }
    if (!taps.length) return;
    const p = cursor(local); let s = 1;
    for (const k of taps) {
      s -= 0.2 * (ramp(local, k.c - 0.12, 0.12) - ramp(local, k.c, 0.16));
      k.hit.style.opacity = (0.22 * ramp(local, k.at + 0.4, 0.2) + 0.2 * ramp(local, k.c - 0.06, 0.06)) * (1 - ramp(local, k.c + 0.12, 0.25));
    }
    cur.style.transform = `translate(${(p.x * px).toFixed(2)}px,${(p.y * px).toFixed(2)}px) scale(${s.toFixed(4)})`;
    cur.style.opacity = Math.max(...taps.map(k => ramp(local, k.at, 0.15) * (1 - ramp(local, k.c + 0.5, 0.3))));   // kursor hanya ada saat bekerja
  });
};

/* ========================= BUILD ========================= */
function setupBackground() { stage.appendChild(h('div', 'bg')); }
function setupChrome() {
  const c = h('div', 'chrome');
  const chap = h('div', 'chap t'); const brand = h('div', 'brand');
  if (M.logo) { const im = h('img'); im.src = asset(M.logo); brand.appendChild(im); }
  else if (M.brand) brand.innerHTML = `<i></i><span>${esc(M.brand)}</span>`;
  c.append(chap, brand); stage.appendChild(c);
  const p = h('div', 'progress', '<b></b>'); stage.appendChild(p);
  chromeEls = { wrap: c, chap, bar: p.querySelector('b') };
  fx = { wipe: h('div', 'wipe'), ghost: h('div', 'ghost') }; stage.append(fx.ghost, fx.wipe);
}
function setupCaptions() {
  const WORD = M.captionStyle === 'word', MAXC = PORTRAIT ? 20 : 34;
  capEl = h('div', 'cap t' + (WORD ? ' word' : '')); stage.appendChild(capEl);
  for (const sc of TL.scenes) {
    const ws = sc.words || []; let cur = [];
    // teks kinetik yang sudah memuat semua kata ucapan tidak perlu diulang di subtitle
    const nw = s => String(s).toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
    const on = new Set(sc.layout === 'kinetic' ? (sc.items || []).flatMap(i => i.text.replace(/\*/g, '').split(/\s+/)).map(nw) : []);
    const flush = () => {
      if (!cur.length) return;
      if (cur.every(w => on.has(nw(w.w)))) { cur = []; return; }
      capChunks.push({ text: cur.map(x => x.w).join(' '), ws: WORD ? cur.map(x => ({ w: x.w, s: sc.start + x.s })) : null, s: sc.start + cur[0].s, e: sc.start + cur[cur.length - 1].e + 0.25 });
      cur = [];
    };
    for (const w of ws) {
      if (WORD && cur.length && [...cur, w].map(x => x.w).join(' ').length > MAXC) flush();
      cur.push(w);
      const len = cur.map(x => x.w).join(' ').length;
      if (/[.!?…]$/.test(w.w) || (WORD && /[,;:]$/.test(w.w)) || (len > 38 && /[,;:]$/.test(w.w)) || len > 56) flush();
    }
    flush();
  }
  for (let i = 0; i < capChunks.length - 1; i++) capChunks[i].e = Math.min(capChunks[i].e, capChunks[i + 1].s);
}

function buildScene(sc, index) {
  const tr = sc.transition || { type: 'none', dur: 0 }, live = M.motion !== 'calm';
  const S = { d: sc, index, first: index === 0, after: [], start: sc.start, dur: sc.duration, anims: [], ticks: [], items: [], busy: [], lastEnd: 0, tr, pre: ['slide', 'zoom', 'fade', 'morph'].includes(tr.type) };
  S.el = h('section', 'scene'); S.el.dataset.layout = sc.layout; S.el.dataset.id = sc.id;
  const fn = L[sc.layout]; if (!fn) throw new Error('layout tidak dikenal: ' + sc.layout);
  fn(S, sc, S.el); stage.appendChild(S.el);
  S.cam = live && (sc.camera ?? M.camera) === true;   // bawaan MATI: zoom pelan tanpa tujuan tidak menambah arti
  S.focus = live && sc.focus !== false && S.items.length > 1;
  return S;
}

/* ---------- gerak antar scene (transisi) & selama scene (kamera, fokus) ----------
   Transisi berpusat di batas scene: separuh di akhir scene lama, separuh di awal scene baru.
   Semua nilai = fungsi murni dari t, jadi frame ke-N selalu sama. */
const easeIO = p => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
const ramp = (t, at, d) => { const p = clamp((t - at) / d); return p * p * (3 - 2 * p); };
const CAM = 0.035;   // skala kamera 0.965 ↔ 1: tidak pernah > 1, jadi isi tidak mungkin keluar zona aman

/* p: 0→1 sepanjang transisi. out = scene yang pergi. -> {x, y, s, o} */
function pose(type, p, out) {
  const e = easeIO(p), k = out ? -e : 1 - e, r = { x: 0, y: 0, s: 1, o: 1 };
  if (type === 'slide') { if (PORTRAIT) r.y = k * TL.height; else r.x = k * TL.width; }
  else if (type === 'wipe') { r.o = (p < 0.5) === out ? 1 : 0; if (PORTRAIT) r.y = k * 160; else r.x = k * 160; }
  else if (type === 'zoom') { r.o = out ? 1 - ramp(p, 0, 0.55) : ramp(p, 0.4, 0.5); r.s = out ? 1 + 0.1 * e : 0.9 + 0.1 * e; }
  else if (type === 'fade') r.o = out ? 1 - ramp(p, 0, 0.55) : ramp(p, 0.4, 0.55);
  else if (type === 'morph') r.o = out ? 1 - ramp(p, 0, 0.4) : ramp(p, 0.5, 0.35);
  return r;
}

/* kartu yang sedang dibahas menyala, yang sudah lewat meredup; semua kembali penuh saat narasi selesai */
function focus(S, local) {
  if (!S.focus) return;
  const it = S.items, last = it.length - 1, end = Math.max(S.d.lead + S.d.audioDur, it[last].at + 1.2);
  const release = ramp(local, end, 0.5);
  it.forEach((x, i) => {
    const off = i < last ? ramp(local, it[i + 1].at, 0.35) : release;
    const on = ramp(local, x.at + 0.1, 0.35) * (1 - off), dim = i < last ? off * (1 - release) : 0;
    for (const e of x.el.matches('.lr') ? x.el.querySelectorAll('.t') : [x.el]) e.style.filter = dim > 0.004 ? `opacity(${(1 - 0.45 * dim).toFixed(3)})` : '';   // donat: kotak warna tetap penuh supaya cocok dengan irisannya
    if (!x.el.matches('.surface') || x.el.matches('.col')) return;   // compare: warna sisi ✗/✓ punya arti sendiri, cukup diredupkan
    const q = (on * 100).toFixed(1) + '%', mix = (a, b) => (on > 0.004 ? `color-mix(in srgb, ${a} ${q}, ${b})` : '');
    x.el.style.borderColor = mix('var(--accent)', 'var(--line)');
    x.el.style.backgroundColor = mix('var(--tint)', 'var(--surface)');
    const bd = x.el.querySelector('.badge');
    if (bd) { bd.style.backgroundColor = mix('var(--accent)', 'var(--tint)'); bd.style.color = mix('var(--on-accent,#fff)', 'var(--accent)'); }
  });
}

/* morph: kotak/ikon item di scene lama tumbuh menjadi panel/ikon besar di scene baru */
function morphEnds(A_, B_) {
  const n = B_.tr.from, it = A_.items.length ? A_.items[(n || A_.items.length) - 1].el : null;
  const src = (it && (it.querySelector('.badge, .no') || it)) || A_.el.querySelector('.panel, .core');
  return [src, B_.el.querySelector('.panel, .core')];
}
function ghost(A_, B_, p) {
  const [a, b] = morphEnds(A_, B_), g = fx.ghost; if (!a || !b) return;
  const st = stage.getBoundingClientRect(), z = st.width / TL.width, e = easeIO(clamp(p / 0.85));
  const rc = el => { const r = el.getBoundingClientRect(); return [(r.left - st.left) / z, (r.top - st.top) / z, r.width / z, r.height / z]; };
  const ra = rc(a), rb = rc(b), m = ra.map((v, i) => v + (rb[i] - v) * e);
  b.style.opacity = p < 0.8 ? 0 : 1;   // tujuan baru terlihat saat kotak yang tumbuh sudah tiba di tempatnya
  const ca = getComputedStyle(a), cb = getComputedStyle(b), solid = c => !/^(transparent|rgba\(.*, 0\))$/.test(c);
  const cB = solid(cb.backgroundColor) ? cb.backgroundColor : 'var(--surface)', cA = solid(ca.backgroundColor) ? ca.backgroundColor : cB;
  const rad = c => parseFloat(c.borderTopLeftRadius) * (/%/.test(c.borderTopLeftRadius) ? ra[2] / 100 : 1) || 0;
  Object.assign(g.style, { display: 'grid', left: m[0] + 'px', top: m[1] + 'px', width: m[2] + 'px', height: m[3] + 'px', borderRadius: rad(ca) + (rad(cb) - rad(ca)) * e + 'px',
    backgroundColor: `color-mix(in srgb, ${cB} ${(e * 100).toFixed(1)}%, ${cA})`, opacity: 1 - ramp(p, 0.8, 0.2) });
  const key = A_.index + '>' + B_.index;
  if (g.dataset.key !== key) {
    g.dataset.key = key;
    const ic = el => { const s = el.matches('svg') ? el : el.querySelector('.big svg.ico, svg.ico'); return el.matches('.no') ? esc(el.textContent) : s && !el.matches('.panel:not(.icon)') ? s.outerHTML : ''; };
    g.innerHTML = `<div>${ic(a)}</div><div>${ic(b)}</div>`;
  }
  const gl = el => el.querySelector('.big') || el, rel = (el, r) => parseFloat(getComputedStyle(gl(el)).fontSize) / Math.min(r[2], r[3]);
  const f = Math.min(m[2], m[3]) * (rel(a, ra) + (rel(b, rb) - rel(a, ra)) * e) + 'px';
  [[0, ca, 1 - ramp(p, 0.25, 0.3)], [1, getComputedStyle(gl(b)), ramp(p, 0.3, 0.3)]].forEach(([i, c, o]) =>
    Object.assign(g.children[i].style, { fontSize: f, color: c.color, opacity: o }));
}

const showsChrome = S => !['title', 'outro', 'section', 'kinetic', 'clip'].includes(S.d.layout) && S.d.chrome !== false;

function seek(t) {
  let cur = null, tw = null;   // tw = transisi yang sedang berjalan
  scenes.forEach((S, i) => {
    const nx = scenes[i + 1], inD = S.tr.dur / 2, outD = nx ? nx.tr.dur / 2 : 0, local = t - S.start;
    const vis = local >= -inD - 1e-6 && local < S.dur + outD - 1e-6;
    S.el.style.display = vis ? 'block' : 'none';
    if (!vis) return;
    if (local >= -1e-6 && local < S.dur - 1e-6) cur = S;
    for (const a of S.anims) a.currentTime = local * 1000;
    for (const k of S.ticks) k(local);
    focus(S, local);
    let P = { x: 0, y: 0, s: 1, o: 1 };
    if (inD && local < inD) { const p = clamp((local + inD) / (2 * inD)); P = pose(S.tr.type, p, false); tw = { A: scenes[i - 1], B: S, p }; }
    else if (outD && local > S.dur - outD) P = pose(nx.tr.type, clamp((local - S.dur + outD) / (2 * outD)), true);
    else if (!nx) P.o = 1 - ramp(local, S.dur - 0.4, 0.4);
    if (S.cam) { const q = clamp((local + inD) / (S.dur + inD + outD)); P.s *= 1 - CAM * (i % 2 ? q : 1 - q); }
    S.el.style.opacity = P.o;
    S.el.style.transform = P.x || P.y || P.s !== 1 ? `translate(${P.x.toFixed(2)}px,${P.y.toFixed(2)}px) scale(${P.s.toFixed(5)})` : 'none';
  });
  // lapisan transisi
  const w = tw && tw.B.tr.type === 'wipe';
  fx.wipe.style.display = w ? 'block' : 'none';
  if (w) { const k = tw.p < 0.5 ? 1 - easeOut(tw.p * 2) : -Math.pow(tw.p * 2 - 1, 3); fx.wipe.style.transform = PORTRAIT ? `translateY(${(k * 100).toFixed(3)}%)` : `translateX(${(k * 100).toFixed(3)}%)`; }
  if (tw && tw.B.tr.type === 'morph') ghost(tw.A, tw.B, tw.p);
  else { fx.ghost.style.display = 'none'; if (cur && cur.tr.type === 'morph') { const e = cur.el.querySelector('.panel, .core'); if (e) e.style.opacity = 1; } }
  // chrome: label bab & logo memudar halus di batas scene
  let vis = cur && showsChrome(cur) ? 1 : 0, chap = cur, co = 1;
  if (tw) {
    const a = showsChrome(tw.A), b = showsChrome(tw.B);
    vis = a && b ? 1 : a ? 1 - ramp(tw.p, 0, 0.5) : b ? ramp(tw.p, 0.5, 0.5) : 0;
    chap = !a ? tw.B : !b ? tw.A : tw.p < 0.5 ? tw.A : tw.B;
    if (a && b && (tw.A.d.chapter || '') !== (tw.B.d.chapter || '')) co = Math.abs(1 - 2 * tw.p);
    if (PORTRAIT && tw.B.tr.type === 'slide') vis *= 1 - ramp(Math.min(tw.p, 1 - tw.p), 0.02, 0.15);   // konten lewat di bawah label → label menyingkir
  }
  chromeEls.wrap.style.opacity = vis;
  chromeEls.chap.style.opacity = co;
  if (chap) chromeEls.chap.textContent = chap.d.chapter || '';
  chromeEls.bar.style.width = (clamp(t / TL.total) * 100) + '%';
  // subtitle
  if (capEl) {
    const c = capChunks.find(x => t >= x.s - 0.05 && t < x.e);
    capEl.style.opacity = c ? 1 : 0; capEl.classList.toggle('solid', !!cur && cur.d.layout === 'clip');
    if (c && capEl._c !== c) { capEl._c = c; if (c.ws) capEl.innerHTML = c.ws.map(x => `<span>${esc(x.w)}</span>`).join(' '); else capEl.textContent = c.text; }
    if (c && c.ws) { let k = 0; c.ws.forEach((x, i) => { if (t >= x.s - 0.04) k = i; }); [...capEl.children].forEach((e, i) => e.classList.toggle('on', i === k)); }
  }
}
window.seek = seek;
/* saat scene "lengkap" — dipakai lint, auto-fit, dan stills. Teks kinetik punya satu saat per kalimat. */
const settles = S => S.settles || [clamp(S.lastEnd + 0.05, 0.6, S.dur - 0.45)];
window.settleTimes = () => scenes.flatMap(S => settles(S).map((t, i, a) => ({ id: S.d.id + (a.length > 1 ? `-${i + 1}` : ''), t: S.start + t })));

/* ---------- coretan pada kata (`marks`) ----------
   Dipasang setelah ukuran huruf final, menempel pada elemen teksnya sehingga ikut bergerak bersamanya. */
function findText(S, text) {
  const want = text.trim().replace(/\s+/g, ' ').toLowerCase(), whole = new RegExp('(?<![\\p{L}\\p{N}_])' + want.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![\\p{L}\\p{N}_]|[.,]\\d)', 'u');
  for (const el of [...S.el.querySelectorAll('.t')].filter(e => !e.querySelector('.t') && !e.matches('.val,.vl'))) {   // angka berjalan ditulis ulang tiap frame → tidak bisa dicoret
    let s = ''; const map = [], tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (tw.nextNode()) for (let i = 0; i < tw.currentNode.length; i++) { const ch = tw.currentNode.data[i]; if (/\s/.test(ch) && (!s || s.endsWith(' '))) continue; s += /\s/.test(ch) ? ' ' : ch.toLowerCase(); map.push([tw.currentNode, i]); }
    const k = s.search(whole); if (k >= 0 && s.length === map.length) return { el, hit: [map[k], map[k + want.length - 1]] };
  }
  return null;
}
/* lingkaran butuh ruang di kiri-kanan katanya; diberikan SEBELUM ukuran huruf dihitung */
function roomForCircles(S) {
  for (const m of S.d.marks || []) {
    const f = m.type === 'circle' && findText(S, m.text); if (!f) continue;
    const [[a, i], [b, j]] = f.hit;
    if (a === b && !a.parentElement.closest('.w')) { const rg = document.createRange(), sp = h('span', 'mkw'); rg.setStart(a, i); rg.setEnd(b, j + 1); rg.surroundContents(sp); }
    else { const w = n => n.parentElement.closest('.w') || n.parentElement; w(a).style.marginLeft = '.16em'; w(b).style.marginRight = '.16em'; }
  }
}
function placeMarks(S) {
  const NS = 'http://www.w3.org/2000/svg', st = settles(S); S.marks = [];
  for (const m of S.d.marks || []) {
    const f = findText(S, m.text), hit = f && f.hit, el = f && f.el;
    if (!hit) { S.marks.push({ m, err: `teks "${m.text}" tidak ditemukan di layar` }); continue; }
    const beat = el.closest('.beat'), bi = beat ? [...S.el.querySelectorAll('.beat')].indexOf(beat) : st.length - 1; seek(S.start + st[bi]);
    const rg = document.createRange(); rg.setStart(...hit[0]); rg.setEnd(hit[1][0], hit[1][1] + 1);
    const o = el.getBoundingClientRect(), z = o.width / el.offsetWidth || 1, rows = [], fs = parseFloat(getComputedStyle(el).fontSize);
    for (const r of rg.getClientRects()) {
      if (r.width < 1) continue; const c = (r.top + r.bottom) / 2, q = rows.find(x => Math.abs(x.c - c) < r.height / 2);
      if (q) { q.l = Math.min(q.l, r.left); q.r = Math.max(q.r, r.right); } else rows.push({ c, l: r.left, r: r.right });
    }
    let seen = 0; for (let x = el; x && x !== S.el; x = x.parentElement) if (x._at > seen) seen = x._at;
    for (const wi of el.querySelectorAll('.wi')) if (rg.intersectsNode(wi) && wi._at > seen) seen = wi._at;
    const at = Math.max(A(m.at, seen + 0.6), seen + 0.3), dur = m.type === 'circle' ? 0.6 : 0.4;
    if (getComputedStyle(el).position === 'static') el.style.position = 'relative'; el.style.isolation = 'isolate';
    const sv = document.createElementNS(NS, 'svg'); sv.setAttribute('class', 'mk ' + m.type); el.appendChild(sv);
    const N = v => v.toFixed(1), total = rows.reduce((a, q) => a + q.r - q.l, 0); let done = 0;
    for (const q of rows) {
      const x = (q.l - o.left) / z - el.clientLeft, y = (q.c - o.top) / z - el.clientTop, w = (q.r - q.l) / z, p = document.createElementNS(NS, 'path');
      const px = fs * 0.27, ry = fs * 0.66, cx = x + w / 2, rx = w / 2 + px;
      p.setAttribute('d', {
        circle: `M${N(cx + rx * 0.62)} ${N(y - ry * 0.86)}C${N(cx - rx * 0.1)} ${N(y - ry * 1.22)} ${N(cx - rx)} ${N(y - ry * 0.95)} ${N(cx - rx)} ${N(y + ry * 0.04)}C${N(cx - rx)} ${N(y + ry * 1.1)} ${N(cx - rx * 0.3)} ${N(y + ry * 1.08)} ${N(cx + rx * 0.1)} ${N(y + ry * 1.05)}C${N(cx + rx * 0.72)} ${N(y + ry)} ${N(cx + rx)} ${N(y + ry * 0.7)} ${N(cx + rx)} ${N(y)}C${N(cx + rx)} ${N(y - ry * 0.75)} ${N(cx + rx * 0.45)} ${N(y - ry * 1.02)} ${N(cx - rx * 0.05)} ${N(y - ry * 1.02)}`,
        underline: `M${N(x)} ${N(y + fs * 0.5)}Q${N(cx)} ${N(y + fs * 0.42)} ${N(x + w)} ${N(y + fs * 0.49)}`,
        highlight: `M${N(x - fs * 0.08)} ${N(y + fs * 0.05)}H${N(x + w + fs * 0.08)}`,
        strike: `M${N(x - fs * 0.08)} ${N(y + fs * 0.12)}L${N(x + w + fs * 0.08)} ${N(y - fs * 0.04)}`,
      }[m.type]);
      p.setAttribute('pathLength', '1'); p.style.strokeWidth = m.type === 'highlight' ? fs * 1.02 : Math.max(6, fs * 0.075); p.style.strokeDasharray = '1 2'; sv.appendChild(p);
      const t0 = at + dur * done / total, dd = dur * (q.r - q.l) / total; done += q.r - q.l;
      S.ticks.push(local => { const k = easeIO(clamp((local - t0) / dd)); p.style.strokeDashoffset = 1 - k; p.style.opacity = k > 0 ? 1 : 0; });
    }
    busy(S, at, dur); S.lastEnd = Math.max(S.lastEnd, at + dur);
    if (S.settles) S.settles[bi] = clamp(Math.max(S.settles[bi], at + dur + 0.05), 0, Math.min(beat ? beat._end - 0.2 : Infinity, S.dur - 0.45));
    S.marks.push({ m, el, sv, rows: rows.length, late: at + dur > (beat ? Math.min(beat._end, S.dur) : S.dur) - 0.4 });
  }
}

/* ---------- lint layout (dipanggil render.mjs lint) ---------- */
/* ---------- auto-fit: jika isi scene melewati zona aman, rapatkan bertahap ----------
   fit1 = jarak & padding dirapatkan · fit2 = + huruf turun satu tingkat (tetap ≥ ukuran minimum).
   Tidak pernah memperkecil di bawah batas baca; bila fit2 masih meluap, lint gagal → kurangi teks. */
function safeRect() {
  const cs = getComputedStyle(stage), px = v => parseFloat(cs.getPropertyValue(v));
  return { l: px('--pad-x'), r: TL.width - px('--pad-r'), t: px('--pad-top') - 32, b: TL.height - px('--pad-bot') + 16 };
}
/* kata yang terbelah ke dua baris (mis. "Pengembanga|n") — tanda kolom terlalu sempit untuk kata itu */
function brokenWords(root) {
  const out = [], rg = document.createRange();
  for (const o of root.querySelectorAll('.t')) {
    if (o.querySelector('.t')) continue;
    const w = document.createTreeWalker(o, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) {
      const n = w.currentNode, re = /[^\s\-\/.,:;]+/g; let m;
      while ((m = re.exec(n.textContent))) {
        if (m[0].length < 4) continue;
        rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length);
        const tops = new Set([...rg.getClientRects()].filter(r => r.width > 0.5).map(r => Math.round(r.top / 4)));
        if (tops.size > 1) out.push({ o, word: m[0] });
      }
    }
  }
  return out;
}
/* teks kinetik: pakai ukuran TERBESAR yang muat (maks 3 baris landscape / 4 portrait, kata utuh) */
function fitKinetic(S) {
  const sizes = PORTRAIT ? [184, 160, 136, 116, 104, 92, 84] : [216, 184, 152, 128, 112], maxL = PORTRAIT ? 4 : 3;
  [...S.el.querySelectorAll('.beat')].forEach((b, i) => {
    const x = b.querySelector('.kt'); seek(S.start + S.settles[i]);
    for (const fs of sizes) {
      x.style.fontSize = fs + 'px';
      const tops = new Set([...x.querySelectorAll('.w')].map(w => w.offsetTop));
      if (tops.size <= maxL && !brokenWords(b).length && b.offsetHeight <= b.parentElement.clientHeight) break;
    }
  });
}
const maxLines = hd => (PORTRAIT ? (hd.matches('.xl') ? 4 : 3) : hd.closest('.l-demo') ? 4 : hd.matches('.xl') || hd.closest('.l-bullets,.l-split') ? 3 : 2);
function sceneOverflows(S) { return settles(S).some(t => overflowsAt(S, t)); }
function overflowsAt(S, at) {
  seek(S.start + at);
  const SAFE = safeRect(), bad = r => r.width > 0 && (r.left < SAFE.l - 2 || r.right > SAFE.r + 2 || r.top < SAFE.t - 2 || r.bottom > SAFE.b + 2);
  for (const e of S.el.querySelectorAll('.blk, .t')) if (!(e._at > at) && bad(e.getBoundingClientRect())) return true;   // yang belum muncul masih di posisi awal animasinya
  if (brokenWords(S.el).length) return true;
  for (const hd of S.el.querySelectorAll('.hd')) {
    const lh = parseFloat(getComputedStyle(hd).lineHeight), lines = Math.round(hd.getBoundingClientRect().height / lh);
    if (lines > maxLines(hd)) return true;
  }
  return false;
}
function fitScenes() {
  for (const S of scenes) S.after.forEach(f => { S.el.style.display = 'block'; f(); });
  scenes.forEach(roomForCircles);
  for (const S of scenes) {
    if (S.d.layout === 'kinetic') { fitKinetic(S); continue; }
    if (!sceneOverflows(S)) continue;
    S.el.classList.add('fit1'); S.fit = 1;
    if (!sceneOverflows(S)) continue;
    S.el.classList.add('fit2'); S.fit = 2;
  }
  for (const S of scenes) if (S.d.marks) placeMarks(S);
  window.fitReport = scenes.filter(S => S.fit).map(S => ({ scene: S.d.id, fit: S.fit }));
}

window.lint = () => {
  NOCLIP = true;   // tata letak tidak bergantung isi gambar klip
  /* Lint tata letak. level 'error' = gagal; 'warn' = perlu dilihat.
     Diperiksa pada saat semua elemen sudah tampil (settle) DAN disampel tiap 0,25 dtk sepanjang animasi. */
  const out = [], seen = new Set();
  const W = TL.width, H = TL.height, cs0 = getComputedStyle(stage);
  const px = v => parseFloat(cs0.getPropertyValue(v));
  const SAFE = safeRect();
  const MINFS = PORTRAIT ? 36 : 30;
  const nm = e => String((e.className && (e.className.baseVal ?? e.className)) || e.tagName).split(' ')[0];
  const lb = e => `.${nm(e)}${e.textContent && e.textContent.trim() ? ` "${e.textContent.trim().replace(/\s+/g, ' ').slice(0, 26)}"` : ''}`;
  const R0 = r => `${Math.round(r.left)},${Math.round(r.top)}→${Math.round(r.right)},${Math.round(r.bottom)}`;
  const visible = e => { for (let x = e; x && x !== stage; x = x.parentElement) { const c = getComputedStyle(x); if (c.display === 'none' || c.visibility === 'hidden' || parseFloat(c.opacity) < 0.05) return false; } return true; };
  const ov = (a, b, tol = 1.5) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > tol && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > tol;
  const rng = document.createRange();
  const isLeafText = o => !o.querySelector('.t');
  function texts(roots) {
    const items = [];
    for (const root of roots) {
      const owners = (root.matches && root.matches('.t') ? [root] : []).concat([...root.querySelectorAll('.t')]).filter(isLeafText);
      for (const o of owners) {
        if (!visible(o)) continue;
        const w = document.createTreeWalker(o, NodeFilter.SHOW_TEXT);
        while (w.nextNode()) {
          const n = w.currentNode; if (!n.textContent.trim()) continue;
          rng.selectNodeContents(n);
          for (const r of rng.getClientRects()) if (r.width > 1 && r.height > 1) items.push({ o, r });
        }
      }
    }
    return items;
  }
  const glyphs = root => [...root.querySelectorAll('svg.ico, .node, .vs, .join, img:not(.shot), .panel, .dv, .badge, .art, .core, .sat, .pill, .ring')].filter(visible).map(o => ({ o, r: o.getBoundingClientRect() }));
  const blocks = root => [...root.querySelectorAll('.blk')].filter(visible);
  const chromeEls_ = () => visible(chromeEls.wrap) ? [chromeEls.chap, chromeEls.wrap.querySelector('.brand')].filter(Boolean) : [];

  for (const S of scenes) {
    const id = S.d.id;
    const add = (level, kind, msg) => { const k = id + kind + msg.replace(/ \([\d.]+s\)$/, ''); if (!seen.has(k)) { seen.add(k); out.push({ scene: id, level, kind, msg }); } };

    /* ---------- 1. pemeriksaan pada saat settle ---------- */
    for (const st of settles(S)) {
    seek(S.start + st);
    const T = texts([S.el]), G = glyphs(S.el), B = blocks(S.el);
    for (const b of B) {
      const r = b.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.left < SAFE.l - 2 || r.right > SAFE.r + 2 || r.top < SAFE.t - 2 || r.bottom > SAFE.b + 2) add('error', 'safe-area', `${lb(b)} keluar safe area (${R0(r)})`);
    }
    for (const { o, r } of T)
      if (r.left < SAFE.l - 2 || r.right > SAFE.r + 2 || r.top < SAFE.t - 2 || r.bottom > SAFE.b + 2) add('error', 'safe-area', `teks ${lb(o)} keluar safe area (${R0(r)})`);
    // teks vs teks (beda elemen) — inti "teks bertumpuk/gabung"
    for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length; j++) {
      const a = T[i], b = T[j]; if (a.o === b.o) continue;
      if (ov(a.r, b.r)) add('error', 'text-overlap', `teks ${lb(a.o)} bertumpuk dengan ${lb(b.o)}`);
      else {
        const hx = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left) > 0;
        const gap = Math.max(b.r.top - a.r.bottom, a.r.top - b.r.bottom);
        if (hx && gap >= -1.5 && gap < 4) add('warn', 'cramped', `teks ${lb(a.o)} terlalu rapat dengan ${lb(b.o)} (${gap.toFixed(1)}px)`);
      }
    }
    // ikon vs teks
    // ikon/gambar/panel/badge vs teks — kecuali teks itu memang isi elemen tsb (mis. kode di panel)
    for (const g of G) for (const t of T) if (!g.o.contains(t.o) && !t.o.contains(g.o) && ov(g.r, t.r, 2)) add('error', 'visual-overlap', `${lb(g.o)} menutupi teks ${lb(t.o)}`);
    // teks terpotong oleh wadah ber-overflow
    for (const { o, r } of T) {
      for (let x = o; x && x !== stage; x = x.parentElement) {
        const c = getComputedStyle(x);
        if (c.overflowX !== 'visible' || c.overflowY !== 'visible') {
          const q = x.getBoundingClientRect();
          if (r.left < q.left - 2 || r.right > q.right + 2 || r.top < q.top - 3 || r.bottom > q.bottom + 3) { add('error', 'clipped', `teks ${lb(o)} terpotong oleh ${lb(x)}`); break; }
        }
      }
      if (r.left < 0 || r.top < 0 || r.right > W || r.bottom > H) add('error', 'clipped', `teks ${lb(o)} terpotong tepi layar`);
    }
    // chrome (label bab, logo) tidak boleh menabrak konten
    for (const c of chromeEls_()) {
      const cr = c.getBoundingClientRect();
      for (const b of B) if (ov(cr, b.getBoundingClientRect(), 1)) add('error', 'chrome-overlap', `label/logo atas menabrak ${lb(b)}`);
    }
    // font & tracking
    for (const t of S.el.querySelectorAll('.t')) {
      if (!visible(t)) continue;
      const cs = getComputedStyle(t), fs = parseFloat(cs.fontSize), ls = parseFloat(cs.letterSpacing) || 0;
      if (fs < MINFS) add('error', 'font', `teks ${lb(t)} ${fs}px < ${MINFS}px`);
      if (ls / fs < -0.026) add('error', 'tracking', `letter-spacing ${(ls / fs).toFixed(3)}em pada ${lb(t)} — huruf bisa menempel`);
      if (t.scrollWidth > t.clientWidth + 6 && cs.display !== 'inline' && cs.overflow !== 'hidden') add('error', 'overflow', `teks meluap: ${lb(t)}`);
    }
    for (const hd of S.el.querySelectorAll('.hd')) {
      const lh = parseFloat(getComputedStyle(hd).lineHeight), lines = Math.round(hd.getBoundingClientRect().height / lh);
      const max = maxLines(hd);
      if (lines > max) add('error', 'headline', `headline ${lines} baris (maks ${max}): ${lb(hd)}`);
    }
    // ritme: jarak antar saudara sama, sejajar, tinggi kartu sama
    for (const c of S.el.querySelectorAll('.stack,.steps,.stats,.cmp,.bars,.chips,.pts,.tl,.tlv')) {
      const kids = [...c.children].filter(k => visible(k) && !k.matches('.vs')); if (kids.length < 2) continue;
      let rs = kids.map(k => k.getBoundingClientRect());
      if (c.matches('.chips')) {  // chip boleh membungkus ke baris baru: periksa per baris
        const rows = [];
        for (const r of rs) { const g = rows.find(x => Math.abs(x[0].top - r.top) < 2); g ? g.push(r) : rows.push([r]); }
        for (const g of rows) for (let i = 1; i < g.length; i++) if (g[i].left - g[i - 1].right < 8) add('error', 'spacing', `chip terlalu rapat`);
        for (let i = 1; i < rows.length; i++) if (rows[i][0].top - rows[i - 1][0].bottom < 8) add('error', 'spacing', `baris chip terlalu rapat`);
        continue;
      }
      const row = rs.every(r => Math.abs(r.top - rs[0].top) < 2) && rs.some(r => Math.abs(r.left - rs[0].left) > 2);
      const gaps = rs.slice(1).map((r, i) => row ? r.left - rs[i].right : r.top - rs[i].bottom);
      if (Math.max(...gaps) - Math.min(...gaps) > 2) add('error', 'spacing', `jarak antar item ${nm(c)} tidak sama (${gaps.map(g => Math.round(g)).join(', ')} px)`);
      if (Math.min(...gaps) < 8 && !c.matches('.tl,.tlv')) add('error', 'spacing', `item ${nm(c)} terlalu rapat (${Math.round(Math.min(...gaps))} px)`);
      if (row) {
        if (!c.matches('.tl,.chips') && rs.some(r => Math.abs(r.bottom - rs[0].bottom) > 2)) add('error', 'align', `tinggi kartu ${nm(c)} tidak sama`);
        const firsts = kids.map(k => k.querySelector('.t')).filter(Boolean).map(t => t.getBoundingClientRect().top);
        if (firsts.length === kids.length && Math.max(...firsts) - Math.min(...firsts) > 3) add('error', 'align', `teks utama di ${nm(c)} tidak sejajar (selisih ${Math.round(Math.max(...firsts) - Math.min(...firsts))} px)`);
      } else if (rs.some(r => Math.abs(r.left - rs[0].left) > 2)) add('error', 'align', `item ${nm(c)} tidak rata kiri`);
    }
    // gambar/logo rusak atau tidak termuat
    for (const im of [...S.el.querySelectorAll('img'), ...(S === scenes[0] ? document.querySelectorAll('.chrome img') : [])])
      if (!im.complete || im.naturalWidth === 0) add('error', 'image', `gambar gagal dimuat: ${decodeURIComponent(im.getAttribute('src') || '')} — cek file (SVG wajib punya xmlns & ukuran/viewBox)`);
    // flat: tanpa gradasi / bayangan / glow / blur
    for (const e of [S.el, ...S.el.querySelectorAll('*')]) {
      const c = getComputedStyle(e);
      if (/gradient/.test(c.backgroundImage)) add('error', 'flat', `gradasi pada ${lb(e)} — desain wajib flat`);
      if (c.boxShadow !== 'none' || c.textShadow !== 'none') add('error', 'flat', `bayangan/glow pada ${lb(e)} — desain wajib flat`);
      if (/blur|drop-shadow/.test(c.filter + c.backdropFilter)) add('error', 'flat', `blur/drop-shadow pada ${lb(e)}`);
    }
    for (const { o, word } of brokenWords(S.el)) add('error', 'word-break', `kata "${word}" terbelah dua baris di ${lb(o)} — kolom terlalu sempit: pakai kata lebih pendek atau kurangi jumlah item`);
    if (S.fit === 2) add('warn', 'dense', `isi padat — huruf diturunkan satu tingkat agar muat. Lebih rapi bila teks dipersingkat`);
    for (const k of S.marks || []) {
      if (k.err) { add('error', 'mark', k.err); continue; }
      if (k.m.type === 'circle' && k.rows > 1) add('error', 'mark', `"${k.m.text}" terbelah ${k.rows} baris, lingkaran jadi rusak — lingkari kata yang lebih pendek`);
      if (k.late) add('warn', 'mark', `coretan "${k.m.text}" baru selesai di ujung scene — majukan cue-nya`);
      if (!visible(k.el)) continue;
      for (const p of k.sv.children) {
        const r = p.getBoundingClientRect(), q = k.m.type === 'highlight' ? 0 : 4;
        if (r.left - q < SAFE.l - 44 || r.right + q > SAFE.r + 44) add('error', 'mark', `coretan "${k.m.text}" keluar zona aman`);
        for (const t of T) if (t.o !== k.el && ov(r, t.r, 4)) add('error', 'mark', `coretan "${k.m.text}" menyentuh teks ${lb(t.o)}`);
      }
    }
    if (window.__FONT_LOCAL__ && S === scenes[0]) add('warn', 'font-local', `font "${window.__FONT_LOCAL__}" tidak dibundel — tampilan bisa beda di komputer lain`);

    // ikon harus tepat di tengah kotaknya, inti ilustrasi di tengah lingkarannya
    for (const [box, kid] of [['.core', '.ico'], ['.badge', '.ico'], ['.sat', '.ico'], ['.l-title .art', '.core']]) for (const o of S.el.querySelectorAll(box)) {
      const k = o.querySelector(kid); if (!k || !visible(o)) continue;
      const mid = e => { const r = e.getBoundingClientRect(); return [(r.left + r.right) / 2, (r.top + r.bottom) / 2]; }, [ax, ay] = mid(o), [bx, by] = mid(k);
      if (Math.hypot(ax - bx, ay - by) > 3) add('error', 'center', `${kid} tidak di tengah ${box} (meleset ${Math.round(Math.hypot(ax - bx, ay - by))}px)`);
    }
    for (const r of S.el.querySelectorAll('.l-title .art > svg')) {
      const c = r.parentElement.getBoundingClientRect(), q = r.getBoundingClientRect();
      if (Math.abs(c.width - q.width) > 3 || Math.abs(c.left - q.left) > 3) add('error', 'center', 'lingkaran ilustrasi tidak sejajar dengan ikonnya');
    }
    }

    /* ---------- 2. sampel sepanjang animasi ---------- */
    for (let t = 0.05; t < S.dur - 0.05; t += 0.25) {
      seek(S.start + t);
      const b2 = blocks(S.el);
      for (let i = 0; i < b2.length; i++) for (let j = i + 1; j < b2.length; j++) {
        if (b2[i].contains(b2[j]) || b2[j].contains(b2[i])) continue;
        if (ov(b2[i].getBoundingClientRect(), b2[j].getBoundingClientRect(), 4)) add('error', 'motion-overlap', `${lb(b2[i])} menabrak ${lb(b2[j])} saat animasi (${t.toFixed(2)}s)`);
      }
      const t2 = texts([S.el]);
      for (let i = 0; i < t2.length; i++) for (let j = i + 1; j < t2.length; j++)
        if (t2[i].o !== t2[j].o && ov(t2[i].r, t2[j].r, 2)) add('error', 'motion-overlap', `teks ${lb(t2[i].o)} melintasi ${lb(t2[j].o)} saat animasi (${t.toFixed(2)}s)`);
    }

    /* ---------- 3. mutu tontonan (⚠ = pertanyaan, bukan larangan) ---------- */
    const until = S.dur - (scenes[S.index + 1] ? scenes[S.index + 1].tr.dur / 2 : 0.4);
    for (const o of [...S.el.querySelectorAll('.t')].filter(e => isLeafText(e) && !e.matches('.url'))) {
      const beat = o.closest('.beat'), w = o.textContent.trim().split(/\s+/).length, need = 0.5 + 0.3 * w; let from = 0;
      for (let x = o; x && x !== S.el; x = x.parentElement) if (x._at > from) from = x._at;
      const wi = [...o.querySelectorAll('.wi')].map(e => e._at); if (wi.length && !beat) from = Math.max(from, Math.min(...wi));
      const have = Math.min(until, beat ? beat._end - 0.16 : until) - from;
      if (have < need - 0.05) add('warn', 'read', `${lb(o)} hanya tampil ${have.toFixed(1)}s, perlu ±${need.toFixed(1)}s untuk dibaca — munculkan lebih awal atau persingkat`);
    }
    const lim = M.maxStaticGap || 3, ev = [...S.busy].filter(b => b[1] > 0).sort((a, b) => a[0] - b[0]);
    let mark = S.tr.dur / 2; const gaps = [];
    for (const [a, b] of [...ev, [until, until]]) {
      if (a - mark > lim) gaps.push(`${mark.toFixed(1)}–${a.toFixed(1)}s`);
      mark = Math.max(mark, b);
    }
    if (gaps.length) add('warn', 'still', `tidak ada hal baru di layar selama > ${lim} dtk: ${gaps.join(', ')}`);
    if (S.first) {
      seek(0);
      const big = texts([S.el]).filter(x => parseFloat(getComputedStyle(x.o).fontSize) >= 48 && x.r.width > 20);
      if (!big.length && S.d.layout !== 'clip') add('error', 'first-frame', 'frame pertama kosong (jadi thumbnail!) — scene pertama harus langsung menampilkan judul: hapus headlineCue/titleCue');
    }

    /* ---------- 4. subtitle ---------- */
    if (capEl) for (const c of capChunks.filter(c => c.s >= S.start && c.s < S.start + S.dur)) {
      seek((c.s + c.e) / 2);
      const cr = capEl.getBoundingClientRect(), lh = parseFloat(getComputedStyle(capEl).lineHeight);
      if (c.ws && cr.height > lh * 1.6) add('error', 'caption', `subtitle per kata > 1 baris: "${c.text}"`);
      if (cr.left < SAFE.l - 40 || cr.right > SAFE.r + 40) add('error', 'caption', `subtitle melewati zona aman: "${c.text.slice(0, 30)}"`);
      if (cr.height > lh * 2 + 40) add('error', 'caption', `subtitle > 2 baris: "${c.text.slice(0, 30)}"`);
      for (const b of blocks(S.el)) if (ov(cr, b.getBoundingClientRect(), 1)) add('error', 'caption-overlap', `subtitle menutupi ${lb(b)}`);
    }
  }
  return out;
};

/* ---------- boot ---------- */
(async function boot() {
  [TL, ICONS] = await Promise.all([
    fetch('/project/build/timeline.json').then(r => r.json()),
    fetch('/icons.json').then(r => r.json()),
  ]);
  M = TL.meta; stage = document.getElementById('stage');
  PORTRAIT = TL.height > TL.width;
  stage.style.width = TL.width + 'px'; stage.style.height = TL.height + 'px';
  if (PORTRAIT) stage.classList.add('portrait');
  if (M.theme === 'light') stage.classList.add('light');
  if (M.captions) stage.classList.add('caps', ...(M.captionStyle === 'word' ? ['capword'] : []));
  // palet dari proyek user (build.py brand) — satu tema untuk seluruh video
  const pal = M.palette && M.palette[M.theme];
  if (pal) for (const k of ['bg', 'surface', 'surface2', 'line', 'text', 'muted', 'accent']) if (pal[k]) stage.style.setProperty('--' + k, pal[k]);
  if (M.accent) stage.style.setProperty('--accent', M.accent);
  // teks di atas warna aksen: putih atau gelap, mana yang lebih terbaca
  const acc = getComputedStyle(stage).getPropertyValue('--accent').trim();
  const L = hx => { const n = parseInt(hx.slice(1), 16), f = c => (c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; return 0.2126 * f(n >> 16) + 0.7152 * f((n >> 8) & 255) + 0.0722 * f(n & 255); };
  if (/^#[0-9a-f]{6}$/i.test(acc)) { const la = L(acc); stage.style.setProperty('--on-accent', (1.05 / (la + 0.05)) >= ((la + 0.05) / 0.0575) ? '#FFFFFF' : '#0B1020'); }
  if (M.font && M.font.family) {
    const css = Object.entries(M.font.files || {}).map(([w, f]) => `@font-face{font-family:"${M.font.family}";font-weight:${w};src:url("${asset(f)}")}`).join('');
    document.head.appendChild(h('style', null, css + `#stage{--font:"${M.font.family}","Motion Sans",sans-serif}`));
  }
  setupBackground(); setupChrome(); if (M.captions) setupCaptions();
  TL.scenes.forEach((sc, i) => scenes.push(buildScene(sc, i)));
  await document.fonts.ready;
  // pastikan font bawaan benar-benar termuat (tanpa ini browser diam-diam memakai font sistem → layout beda)
  const fam = (M.font && M.font.family) || 'Motion Sans';
  const faces = [...document.fonts].filter(f => f.family.replace(/["']/g, '') === fam);
  if (faces.length) {
    for (const w of [500, 600, 700]) await document.fonts.load(`${w} 40px "${fam}"`);
    if (!M.font || M.font.files) await document.fonts.load('400 34px "Motion Mono"');
    const bad = faces.filter(f => f.status !== 'loaded');
    if (bad.length) throw new Error(`font "${fam}" gagal dimuat (${bad.map(f => f.weight).join(',')}) — cek file font`);
  } else window.__FONT_LOCAL__ = fam;
  await Promise.all([...document.images].map(im => im.decode().catch(() => {})));
  fitScenes();
  seek(0);
  if (!RENDER) preview();
  window.__READY__ = true;
})().catch(e => { window.__ERROR__ = String(e && e.stack || e); console.error(e); });

/* ---------- preview player (buka di browser: audio + scrubber) ---------- */
function preview() {
  const fit = () => { const s = Math.min(innerWidth / TL.width, innerHeight / TL.height); stage.style.transform = `scale(${s})`; stage.style.left = (innerWidth - TL.width * s) / 2 + 'px'; stage.style.top = (innerHeight - TL.height * s) / 2 + 'px'; };
  fit(); addEventListener('resize', fit);
  const ui = document.getElementById('ui'); ui.hidden = false;
  Object.assign(ui.style, { position: 'fixed', left: '16px', right: '16px', bottom: '12px', display: 'flex', gap: '12px', alignItems: 'center', zIndex: 99, color: '#fff', font: '14px system-ui' });
  const aud = document.getElementById('aud'), pp = document.getElementById('pp'), sc = document.getElementById('scrub'), clk = document.getElementById('clock');
  if (TL.previewAudio) aud.src = asset(TL.previewAudio);
  let playing = false, t0 = 0, base = 0;
  const now = () => (aud.src && !aud.paused ? aud.currentTime : base + (performance.now() - t0) / 1000);
  function loop() { if (playing) { const t = Math.min(now(), TL.total - 0.001); seek(t); sc.value = t / TL.total * 1000; clk.textContent = `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`; if (t >= TL.total - 0.01) toggle(); } requestAnimationFrame(loop); }
  function toggle() { playing = !playing; pp.textContent = playing ? '❚❚' : '▶'; if (playing) { base = sc.value / 1000 * TL.total; t0 = performance.now(); aud.currentTime = base; aud.play().catch(() => {}); } else aud.pause(); }
  pp.onclick = toggle;
  sc.oninput = () => { const t = sc.value / 1000 * TL.total; base = t; t0 = performance.now(); aud.currentTime = t; seek(t); };
  addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); toggle(); } });
  loop();
}
