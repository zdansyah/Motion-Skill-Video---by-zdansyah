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

let TL, ICONS, M, stage, scenes = [], chromeEls = {}, capChunks = [], capEl, PORTRAIT = false;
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
};
const EASE = {
  growy: 'cubic-bezier(.3,.7,.2,1)',
  rise: 'cubic-bezier(.2,.8,.2,1)', fade: 'ease-out', pop: 'cubic-bezier(.34,1.45,.64,1)',
  left: 'cubic-bezier(.2,.8,.2,1)', right: 'cubic-bezier(.2,.8,.2,1)',
  growx: 'cubic-bezier(.3,.7,.2,1)', word: 'cubic-bezier(.2,.9,.2,1)',
};

function R(S, el, kind, at, dur = 0.6) {
  const a = el.animate(KF[kind], { duration: dur * 1000, delay: Math.max(0, at) * 1000, fill: 'both', easing: EASE[kind] });
  a.pause();
  S.anims.push(a);
  S.lastEnd = Math.max(S.lastEnd, at + dur);
  return a;
}
function tick(S, at, dur, fn) {
  S.ticks.push(local => fn(easeOut(clamp((local - at) / dur))));
  S.lastEnd = Math.max(S.lastEnd, at + dur);
}
function words(S, el, text, at, step = 0.07) {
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
      R(S, n, 'word', at + i * step, 0.7); i++; last = n;
    });
  }
}
const A = (v, dflt) => (typeof v === 'number' ? v : dflt);
const fmtNum = (v, dec, group = true) => new Intl.NumberFormat(M.lang || 'id-ID', { minimumFractionDigits: dec, maximumFractionDigits: dec, useGrouping: group }).format(v);

/* ---------- headline block used by most layouts ---------- */
function head(S, d, wrap) {
  const box = h('div', 'hd-wrap blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); box.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const t = h('h1', 'hd t', rich(d.headline || d.title || ''));
  box.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7);
  wrap.appendChild(box);
  return box;
}

/* ========================= LAYOUTS ========================= */
const L = {};

L.title = (S, d, root) => {
  const w = h('div', 'l-title'); const left = h('div', 'left');
  if (M.logo) { const lg = h('img', 'logo'); lg.src = asset(M.logo); left.appendChild(lg); R(S, lg, 'fade', 0.1, 0.6); }
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); left.appendChild(e); R(S, e, 'fade', 0.2, 0.6); }
  const t = h('h1', 'hd xl t blk'); words(S, t, d.title, A(d.titleAt, 0.3)); left.appendChild(t);
  if (d.subtitle) { const s = h('p', 'lede sub t blk', rich(d.subtitle)); left.appendChild(s); R(S, s, 'rise', A(d.subtitleAt, 1.0), 0.7); }
  const art = h('div', 'art blk');
  art.innerHTML = `<svg viewBox="0 0 560 560"><g class="r1"><circle cx="280" cy="280" r="268" fill="none" stroke="var(--accent)" stroke-opacity=".5" stroke-width="3" stroke-dasharray="2 16" stroke-linecap="round"/><circle cx="280" cy="12" r="9" fill="var(--accent)"/></g><g class="r2"><circle cx="280" cy="280" r="200" fill="none" stroke="var(--accent)" stroke-opacity=".35" stroke-width="3"/><circle cx="480" cy="280" r="9" fill="var(--accent)"/></g></svg><div class="core">${icon(d.icon || 'sparkles')}</div>`;
  w.append(left, art); root.appendChild(w);
  R(S, art, 'pop', 0.35, 0.9);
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
  const t = h('h1', 'hd xl t'); words(S, t, d.title, A(d.titleAt, 0.35)); tx.appendChild(t);
  if (d.subtitle) { const s = h('p', 'lede t', rich(d.subtitle)); tx.appendChild(s); R(S, s, 'rise', A(d.subtitleAt, 1.0), 0.7); }
  w.append(n, tx); root.appendChild(w);
  R(S, n, 'left', 0.15, 0.8);
};

L.bullets = (S, d, root) => {
  const w = h('div', 'l-bullets'); const left = h('div', 'blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); left.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const t = h('h1', 'hd t', rich(d.headline)); left.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7);
  if (d.lede) { const l = h('p', 'lede t', rich(d.lede)); left.appendChild(l); R(S, l, 'rise', A(d.ledeAt, 0.5), 0.7); }
  const st = h('div', 'stack');
  (d.items || []).forEach(it => {
    const c = h('div', 'card surface blk', `<div class="badge">${icon(it.icon || 'check')}</div><div class="tx"><div class="ct t">${esc(it.title)}</div>${it.text ? `<div class="cx t">${esc(it.text)}</div>` : ''}</div>`);
    st.appendChild(c); R(S, c, 'right', A(it.at, 1), 0.65);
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
    g.appendChild(c); R(S, c, 'rise', A(it.at, 1), 0.65);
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
    R(S, c, 'rise', at, 0.6);
    const grp = it.group !== false;
    v.textContent = pre + fmtNum(0, dec, grp) + suf;
    tick(S, at + 0.1, 1.3, p => { v.textContent = pre + fmtNum(it.value * p, dec, grp) + suf; });
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
};

L.split = (S, d, root) => {
  const w = h('div', 'l-split'); const left = h('div');
  const hb = h('div', 'blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); hb.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const t = h('h1', 'hd t', rich(d.headline)); hb.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7);
  if (d.lede) { const l = h('p', 'lede t', rich(d.lede)); hb.appendChild(l); R(S, l, 'rise', A(d.ledeAt, 0.5), 0.7); }
  left.appendChild(hb);
  if (d.items && d.items.length) {
    const p = h('div', 'pts');
    d.items.forEach(it => { const e = h('div', 'pt t', icon(it.icon || 'check') + `<span>${esc(it.text)}</span>`); p.appendChild(e); R(S, e, 'left', A(it.at, 1), 0.55); });
    left.appendChild(p);
  }
  const v = d.visual || { type: 'icon', icon: 'sparkles' };
  let panel;
  if (v.type === 'image') {
    panel = h('div', 'panel image blk surface'); const im = h('img'); im.src = asset(v.src); panel.appendChild(im);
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
  R(S, panel, 'pop', A(v.at, 0.4), 0.8);
};

L.compare = (S, d, root) => {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'cmp');
  const side = (o, cls, ico) => {
    const c = h('div', 'col surface blk ' + cls, `<div class="tt t">${esc(o.title)}</div>`);
    (o.points || []).forEach(p => c.appendChild(h('div', 'pt t', icon(ico) + `<span>${esc(p)}</span>`)));
    return c;
  };
  const a = side(d.left || {}, 'a', 'x'), b = side(d.right || {}, 'b', 'check');
  const vs = h('div', 'vs', 'VS');
  g.append(a, b, vs); body.appendChild(g); page.appendChild(body); root.appendChild(page);
  const la = A((d.left || {}).at, 1), lb = A((d.right || {}).at, 3);
  R(S, a, 'left', la, 0.7); R(S, b, 'right', lb, 0.7); R(S, vs, 'pop', Math.min(la, lb) + 0.3, 0.5);
};

L.quote = (S, d, root) => {
  const w = h('div', 'l-quote');
  const m = h('div', 'mark hl', '“'); const q = h('div', 'q t blk'); words(S, q, d.text, A(d.textAt, 0.3), 0.05);
  w.append(m, q);
  if (d.author) { const b = h('div', 'by t', esc(d.author)); w.appendChild(b); R(S, b, 'rise', A(d.authorAt, 1.5), 0.6); }
  root.appendChild(w); R(S, m, 'pop', 0.1, 0.6);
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
    const at = A(it.at, 1);
    R(S, when, 'fade', at, 0.5); R(S, node, 'pop', at, 0.5); R(S, seg, 'growx', at, 0.6);
    R(S, c.querySelector('.ct'), 'rise', at + 0.1, 0.6);
    if (it.text) R(S, c.querySelector('.cx'), 'rise', at + 0.2, 0.6);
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
    const at = A(it.at, 1);
    R(S, node, 'pop', at, 0.5); R(S, c, 'rise', at + 0.05, 0.6);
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
    g.appendChild(r); const at = A(it.at, 1);
    const fill = r.querySelector('.fill'), vl = r.querySelector('.vl');
    R(S, r.querySelector('.nm'), 'left', at, 0.5);
    vl.textContent = pre + fmtNum(0, dec) + suf;
    S.anims.push(Object.assign(fill.animate([{ transform: 'scaleX(0)' }, { transform: `scaleX(${clamp(it.value / max)})` }],
      { duration: 1100, delay: (at + 0.1) * 1000, fill: 'both', easing: EASE.growx }), {})); S.anims[S.anims.length - 1].pause();
    tick(S, at + 0.1, 1.1, p => { vl.textContent = pre + fmtNum(it.value * p, dec) + suf; });
  });
  body.appendChild(g); page.appendChild(body); root.appendChild(page);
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
}
function setupCaptions() {
  capEl = h('div', 'cap t'); stage.appendChild(capEl);
  for (const sc of TL.scenes) {
    const ws = sc.words || []; let cur = [];
    const flush = () => {
      if (!cur.length) return;
      capChunks.push({ text: cur.map(x => x.w).join(' '), s: sc.start + cur[0].s, e: sc.start + cur[cur.length - 1].e + 0.25 });
      cur = [];
    };
    for (const w of ws) {
      cur.push(w);
      const len = cur.map(x => x.w).join(' ').length;
      if (/[.!?…]$/.test(w.w) || (len > 38 && /[,;:]$/.test(w.w)) || len > 56) flush();
    }
    flush();
  }
  for (let i = 0; i < capChunks.length - 1; i++) capChunks[i].e = Math.min(capChunks[i].e, capChunks[i + 1].s);
}

function buildScene(sc, index) {
  const S = { d: sc, index, start: sc.start, dur: sc.duration, anims: [], ticks: [], lastEnd: 0 };
  S.el = h('section', 'scene'); S.el.dataset.layout = sc.layout; S.el.dataset.id = sc.id;
  const fn = L[sc.layout]; if (!fn) throw new Error('layout tidak dikenal: ' + sc.layout);
  fn(S, sc, S.el); stage.appendChild(S.el);
  // fade/slide masuk & keluar scene: satu animasi, offset eksplisit -> tidak saling menimpa
  const inF = Math.min(0.5, S.dur * 0.2) / S.dur, outF = 1 - Math.min(0.4, S.dur * 0.15) / S.dur;
  const first = index === 0, last = index === TL.scenes.length - 1;
  const a = S.el.animate([
    { opacity: first ? 1 : 0, transform: first ? 'none' : 'translateY(18px)', offset: 0, easing: 'cubic-bezier(.2,.8,.2,1)' },
    { opacity: 1, transform: 'none', offset: inF },
    { opacity: 1, transform: 'none', offset: outF, easing: 'ease-in' },
    { opacity: 0, transform: 'translateY(-14px)', offset: 1 },
  ], { duration: S.dur * 1000, fill: 'both' });
  a.pause(); S.anims.push(a);
  return S;
}

function seek(t) {
  let cur = null;
  for (const S of scenes) {
    const local = t - S.start;
    const vis = local >= -1e-6 && local < S.dur - 1e-6;
    S.el.style.display = vis ? 'block' : 'none';
    if (!vis) continue;
    cur = S;
    const ms = local * 1000;
    for (const a of S.anims) a.currentTime = ms;
    for (const k of S.ticks) k(local);
  }
  // chrome
  const showChrome = cur && !['title', 'outro', 'section'].includes(cur.d.layout) && cur.d.chrome !== false;
  chromeEls.wrap.style.opacity = showChrome ? 1 : 0;
  if (cur) chromeEls.chap.textContent = cur.d.chapter || '';
  chromeEls.bar.style.width = (clamp(t / TL.total) * 100) + '%';
  // captions
  if (capEl) {
    const c = capChunks.find(x => t >= x.s - 0.05 && t < x.e);
    if (c) { if (capEl.textContent !== c.text) capEl.textContent = c.text; capEl.style.opacity = 1; } else capEl.style.opacity = 0;
  }
}
window.seek = seek;
window.settleTimes = () => scenes.map(S => ({ id: S.d.id, t: S.start + clamp(S.lastEnd + 0.05, 0.6, S.dur - 0.45) }));

/* ---------- lint layout (dipanggil render.mjs lint) ---------- */
window.lint = () => {
  const out = [];
  const cs0 = getComputedStyle(stage), W = TL.width, H = TL.height;
  const px = v => parseFloat(cs0.getPropertyValue(v));
  const SAFE = { l: px('--pad-x'), r: W - px('--pad-x'), t: px('--pad-top') - 32, b: H - px('--pad-bot') + 16 };
  const MINFS = PORTRAIT ? 36 : 30;
  for (const S of scenes) {
    const upTo = clamp(S.lastEnd + 0.05, 0.6, S.dur - 0.45);
    seek(S.start + upTo);
    const id = S.d.id, add = (kind, msg) => out.push({ scene: id, kind, msg });
    const blks = [...S.el.querySelectorAll('.blk')];
    for (const b of blks) {
      const r = b.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.left < SAFE.l - 2 || r.right > SAFE.r + 2 || r.top < SAFE.t - 2 || r.bottom > SAFE.b + 2)
        add('safe-area', `${b.className.split(' ')[0]} keluar safe area (${Math.round(r.left)},${Math.round(r.top)} → ${Math.round(r.right)},${Math.round(r.bottom)})`);
    }
    for (let i = 0; i < blks.length; i++) for (let j = i + 1; j < blks.length; j++) {
      if (blks[i].contains(blks[j]) || blks[j].contains(blks[i])) continue;
      const a = blks[i].getBoundingClientRect(), b = blks[j].getBoundingClientRect();
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left), oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 4 && oy > 4) add('overlap', `${blks[i].className.split(' ')[0]} bertabrakan dengan ${blks[j].className.split(' ')[0]}`);
    }
    for (const t of S.el.querySelectorAll('.t')) {
      const cs = getComputedStyle(t), fs = parseFloat(cs.fontSize);
      if (fs < MINFS) add('font', `teks "${t.textContent.slice(0, 30)}" ${fs}px < ${MINFS}px`);
      if (t.scrollWidth > t.clientWidth + 6 && cs.display !== 'inline' && cs.overflow !== 'hidden') add('overflow', `teks meluap: "${t.textContent.slice(0, 30)}"`);
    }
    for (const e of S.el.querySelectorAll('*')) {
      const cs = getComputedStyle(e);
      if (/gradient/.test(cs.backgroundImage)) add('flat', `gradasi terdeteksi pada .${String(e.className.baseVal ?? e.className).split(' ')[0]} — desain harus flat`);
      if (cs.boxShadow !== 'none') add('flat', `bayangan terdeteksi pada .${String(e.className.baseVal ?? e.className).split(' ')[0]}`);
    }
    for (const hd of S.el.querySelectorAll('.hd')) {
      const lh = parseFloat(getComputedStyle(hd).lineHeight), lines = Math.round(hd.getBoundingClientRect().height / lh);
      const max = PORTRAIT ? (hd.classList.contains('xl') ? 4 : 3) : (hd.classList.contains('xl') || hd.closest('.l-bullets,.l-split') ? 3 : 2);
      if (lines > max) add('headline', `headline ${lines} baris (maks ${max}): "${hd.textContent.slice(0, 40)}"`);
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
  if (M.captions) stage.classList.add('caps');
  if (M.accent) stage.style.setProperty('--accent', M.accent);
  if (M.accent2) stage.style.setProperty('--accent2', M.accent2);
  if (M.font && M.font.family) {
    const css = Object.entries(M.font.files || {}).map(([w, f]) => `@font-face{font-family:"${M.font.family}";font-weight:${w};src:url("${asset(f)}")}`).join('');
    document.head.appendChild(h('style', null, css + `#stage{--font:"${M.font.family}",Inter,system-ui,sans-serif}`));
  }
  setupBackground(); setupChrome(); if (M.captions) setupCaptions();
  TL.scenes.forEach((sc, i) => scenes.push(buildScene(sc, i)));
  await document.fonts.ready;
  await Promise.all([...document.images].map(im => im.decode().catch(() => {})));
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
