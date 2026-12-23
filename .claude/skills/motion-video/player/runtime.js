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

// angka dan satuannya tidak boleh terpisah baris ("5 km")
const esc = s => String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c])).replace(/(\d) ([a-zA-Z]{1,3})(?![\w])/g, '$1\u00a0$2');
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
/* ikon garis yang menggambar dirinya sendiri (tiap goresan berurutan) */
function drawIcon(S, box, at, dur = 0.8) { drawStrokes(S, box.querySelector('svg.ico'), at, dur); }
function drawStrokes(S, svg, at, dur) {
  const all = [...svg.querySelectorAll('path,circle,rect,line,polyline,polygon,ellipse')], step = dur / Math.max(1, all.length);
  all.forEach((e, i) => {
    const t = at + i * step, filled = getAttrFill(e), hasStroke = strokeOf(e);
    if (!hasStroke) { R(S, e, 'fade', at + dur * 0.8 + i * 0.03, 0.4); return; }
    e.setAttribute('pathLength', '1'); e.style.strokeDasharray = '1.02 1.02';
    const a = e.animate([{ strokeDashoffset: 1.02, opacity: 0, fillOpacity: 0 }, { opacity: 1, fillOpacity: 0, offset: 0.08 }, { fillOpacity: filled ? 0 : 1, offset: 0.7 }, { strokeDashoffset: 0, opacity: 1, fillOpacity: 1 }],
      { duration: Math.max(0.35, step * 1.6) * 1000, delay: Math.max(0, t) * 1000, fill: 'both', easing: 'cubic-bezier(.5,0,.2,1)' });
    a.pause(); S.anims.push(a); S.lastEnd = Math.max(S.lastEnd, t + Math.max(0.35, step * 1.6));
  });
}
const attrUp = (e, k) => { for (let x = e; x && x.getAttribute; x = x.parentElement) { const v = x.getAttribute(k); if (v) return v; if (x.tagName === 'svg') break; } return null; };
const getAttrFill = e => { const v = attrUp(e, 'fill'); return v !== 'none'; };
const strokeOf = e => { const v = attrUp(e, 'stroke'); return !!v && v !== 'none'; };
/* sorot lembut pada item yang SEDANG diucapkan → mata tahu harus melihat ke mana */
function focusOn(S, els, ats) {
  if (M.focus === false || els.length < 2) return;
  S.ticks.push(t => els.forEach((e, i) => {
    const end = i < els.length - 1 ? ats[i + 1] : ats[i] + 2.6;
    e.style.setProperty('--on', Math.min(clamp((t - ats[i] - 0.15) / 0.3), 1 - clamp((t - end) / 0.3)).toFixed(3));
  }));
}
/* sorotan judul: d.mark = "underline" | "marker" menggambar garis/stabilo di bawah *kata* pada d.markCue */
const marked = (d, s) => d.mark ? esc(s).replace(/\*([^*]+)\*/g, `<span class="hl mk ${d.mark}"><i></i><span>$1</span></span>`) : rich(s);
function drawMarks(S, d, el) { el.querySelectorAll('.mk>i').forEach((m, i) => R(S, m, 'growx', A(d.markAt, 1.0) + i * 0.3, 0.5)); }
function sourceNote(S, d, wrap) {
  if (!d.source) return;
  const e = h('div', 'srcnote t blk', esc(/^en/i.test(M.lang || '') ? 'Source: ' : 'Sumber: ') + esc(d.source)); wrap.appendChild(e); R(S, e, 'fade', d.layout === 'bignum' ? A(d.valueAt, 0.4) + 0.5 : 0.8, 0.5);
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
  const t = h('h1', 'hd t', marked(d, d.headline || d.title || ''));
  box.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7); drawMarks(S, d, t);
  wrap.appendChild(box);
  return box;
}

const sc_svg = {};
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
  R(S, art, 'pop', 0.35, 0.9); drawIcon(S, art.querySelector('.core'), 0.7, 0.9);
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
  const t = h('h1', 'hd t', marked(d, d.headline)); left.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7); drawMarks(S, d, t);
  if (d.lede) { const l = h('p', 'lede t', rich(d.lede)); left.appendChild(l); R(S, l, 'rise', A(d.ledeAt, 0.5), 0.7); }
  const st = h('div', 'stack');
  (d.items || []).forEach(it => {
    const c = h('div', 'card surface blk', `<div class="badge">${icon(it.icon || 'check')}</div><div class="tx"><div class="ct t">${esc(it.title)}</div>${it.text ? `<div class="cx t">${esc(it.text)}</div>` : ''}</div>`);
    st.appendChild(c); R(S, c, 'right', A(it.at, 1), 0.65);
  });
  focusOn(S, [...st.children], (d.items || []).map(it => A(it.at, 1)));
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
  focusOn(S, [...g.children], (d.items || []).map(it => A(it.at, 1)));
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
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
  focusOn(S, [...g.children], (d.items || []).map(it => A(it.at, 1)));
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
};

L.split = (S, d, root) => {
  const w = h('div', 'l-split'); const left = h('div');
  const hb = h('div', 'blk');
  if (d.eyebrow) { const e = h('div', 'eyebrow t', esc(d.eyebrow)); hb.appendChild(e); R(S, e, 'fade', 0.1, 0.5); }
  const t = h('h1', 'hd t', marked(d, d.headline)); hb.appendChild(t); R(S, t, 'rise', A(d.headlineAt, 0.18), 0.7); drawMarks(S, d, t);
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
    if (v.still !== true) S.ticks.push(t => { im.style.transform = `scale(${(1 + 0.05 * clamp(t / S.dur)).toFixed(5)})`; }); // foto tetap "hidup"; teks tidak ikut bergerak
  } else if (v.type === 'phone') {
    // mockup HP: screenshot di dalam bingkai; badge status (mis. "Tersambung") DI DALAM panel, tidak pernah melayang di atas judul
    panel = h('div', 'panel phone blk');
    if (v.badge) { const b = h('div', 'pill t', icon(v.badgeIcon || 'check') + `<span>${esc(v.badge)}</span>`); panel.appendChild(b); R(S, b, 'pop', A(v.badgeAt, 1.4), 0.5); }
    const dv = h('div', 'device'); const im = h('img'); im.src = asset(v.src); dv.appendChild(im); panel.appendChild(dv);
  } else if (v.type === 'code') {
    panel = h('div', 'panel code blk'); panel.appendChild(h('div', 'dots3', '<i></i><i></i><i></i>'));
    const base = A(v.at, 1);
    (v.lines || []).forEach((ln, i) => { const e = h('div', 'ln t', esc(ln) || ' '); panel.appendChild(e); R(S, e, 'fade', base + i * 0.28, 0.35); });
  } else if (v.type === 'draw') {
    // ilustrasi garis buatan sendiri (SVG flat, sudah diperiksa validate) yang menggambar dirinya
    panel = h('div', 'panel draw blk', sc_svg[v.src] || ''); const sv = panel.querySelector('svg');
    if (!sv) throw new Error('SVG ilustrasi tidak terbaca: ' + v.src);
    sv.removeAttribute('width'); sv.removeAttribute('height'); drawStrokes(S, sv, A(v.at, 0.4) + 0.3, v.dur || 2.4);
  } else {
    panel = h('div', 'panel icon blk'); panel.appendChild(h('div', 'big', icon(v.icon || 'sparkles'))); drawIcon(S, panel.querySelector('.big'), A(v.at, 0.4) + 0.2, 1.1);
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
  if (PORTRAIT) g.append(a, vs, b); else g.append(a, b, vs);  // portrait: VS duduk di sela kolom, tak pernah menimpa teks
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
  const la = A((d.left || {}).at, 1), lb = A((d.right || {}).at, 3);
  R(S, a, 'left', la, 0.7); R(S, b, 'right', lb, 0.7); R(S, vs, 'pop', Math.min(la, lb) + 0.3, 0.5);
};

L.quote = (S, d, root) => {
  const w = h('div', 'l-quote');
  const m = h('div', 'mark', '<svg viewBox="0 0 124 92" width="124" height="92"><path fill="currentColor" d="M8 92V58C8 27 24 8 50 2l5 13C39 22 32 34 31 47h21v45zM70 92V58c0-31 16-50 42-56l5 13c-16 7-23 19-24 32h21v45z"/></svg>'); const q = h('div', 'q t blk'); words(S, q, d.text, A(d.textAt, 0.3), 0.05);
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
    // rangka samar tampil sejak awal supaya layar tidak kosong; terisi aksen tepat saat disebut
    const gs = seg.cloneNode(), gn = h('div', 'node gh'); gs.classList.add('gh');
    const node = h('div', 'node'); rail.append(gs, gn, seg, node); R(S, gs, 'fade', 0.4, 0.5); R(S, gn, 'fade', 0.4 + i * 0.08, 0.5);
    c.append(when, rail, h('div', 'ct t', esc(it.title)));
    if (it.text) c.appendChild(h('div', 'cx t', esc(it.text)));
    g.appendChild(c);
    const at = A(it.at, 1);
    R(S, when, 'fade', at, 0.5); R(S, node, 'pop', at, 0.5); R(S, seg, 'growx', at, 0.6);
    R(S, c.querySelector('.ct'), 'rise', at + 0.1, 0.6);
    if (it.text) R(S, c.querySelector('.cx'), 'rise', at + 0.2, 0.6);
  });
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
};

function timelineV(S, d, root) {
  const page = h('div', 'page'); head(S, d, page);
  const body = h('div', 'body'); const g = h('div', 'tlv'); const items = d.items || [], n = items.length;
  items.forEach((it, i) => {
    const row = h('div', 'itv blk');
    const rail = h('div', 'rail'); const gn = h('div', 'node gh'), node = h('div', 'node'); rail.append(gn, node); R(S, gn, 'fade', 0.4 + i * 0.08, 0.5);
    let seg = null; if (i < n - 1) { const gs = h('div', 'seg gh'); seg = h('div', 'seg'); rail.prepend(gs, seg); R(S, gs, 'fade', 0.4, 0.5); }
    const c = h('div', 'cnt');
    c.append(h('div', 'when t', esc(it.label || '')), h('div', 'ct t', esc(it.title)));
    if (it.text) c.appendChild(h('div', 'cx t', esc(it.text)));
    row.append(rail, c); g.appendChild(row);
    const at = A(it.at, 1);
    R(S, node, 'pop', at, 0.5); R(S, c, 'rise', at + 0.05, 0.6);
    if (seg) { const nx = A(items[i + 1].at, at + 1); R(S, seg, 'growy', Math.max(at + 0.3, nx - 0.5), 0.5); }
  });
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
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
  body.appendChild(g); page.appendChild(body); sourceNote(S, d, page); root.appendChild(page);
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
    const ws = sc.words || [], len = a => a.map(x => x.w).join(' ').length, MAX = 56;
    const put = a => capChunks.push({ text: a.map(x => x.w).join(' '), s: sc.start + a[0].s, e: sc.start + a[a.length - 1].e + 0.25 });
    const sents = []; let cur = [];
    for (const w of ws) { cur.push(w); if (/[.!?…]$/.test(w.w)) { sents.push(cur); cur = []; } }
    if (cur.length) sents.push(cur);
    // kalimat 1–2 kata ("Halo.") menempel ke kalimat berikutnya, tidak berkedip sendirian
    for (let i = 0; i < sents.length - 1; i++) if (len(sents[i]) < 14 && len(sents[i]) + len(sents[i + 1]) < MAX) { sents[i + 1] = [...sents[i], ...sents[i + 1]]; sents[i] = []; }
    // kalimat panjang dibagi SEIMBANG, sebisa mungkin sesudah koma: tidak ada sisa satu kata di baris terakhir
    for (const s of sents) {
      if (!s.length) continue;
      const L0 = len(s), k = Math.ceil(L0 / MAX), ideal = L0 / k, best = [0], prev = [0];
      for (let j = 1; j <= s.length; j++) {
        best[j] = Infinity;
        for (let i = 0; i < j; i++) {
          const n = len(s.slice(i, j)); if (n > MAX && j - i > 1) continue;
          const c = best[i] + ((n - ideal) / 10) ** 2 + 6 + (j < s.length && !/[,;:]$/.test(s[j - 1].w) ? 5 : 0) + (n < 14 ? 30 : 0);
          if (c < best[j]) { best[j] = c; prev[j] = i; }
        }
      }
      const cuts = []; for (let j = s.length; j > 0; j = prev[j]) cuts.unshift([prev[j], j]);
      cuts.forEach(([i, j]) => put(s.slice(i, j)));
    }
  }
  for (let i = 0; i < capChunks.length - 1; i++) capChunks[i].e = Math.min(capChunks[i].e, capChunks[i + 1].s);
}

function buildScene(sc, index) {
  const S = { d: sc, index, start: sc.start, dur: sc.duration, anims: [], ticks: [], lastEnd: 0 };
  S.el = h('section', 'scene'); S.el.dataset.layout = sc.layout; S.el.dataset.id = sc.id;
  const fn = L[sc.layout]; if (!fn) throw new Error('layout tidak dikenal: ' + sc.layout);
  fn(S, sc, S.el); stage.appendChild(S.el);
  if (sc.tone === 'accent') S.el.dataset.tone = 'accent';
  // transisi punya ARTI: wipe = babak baru, push = pindah topik (bab), fade = lanjutan pikiran yang sama
  S.enter = transitionOf(index); const next = index < TL.scenes.length - 1 ? transitionOf(index + 1) : 'fade';
  S.T = Math.min(0.55, S.dur * 0.2);
  const inF = (S.enter === 'fade' ? Math.min(0.5, S.dur * 0.2) : S.T) / S.dur, outF = 1 - Math.min(0.4, S.dur * 0.15) / S.dur;
  const EIO = 'cubic-bezier(.65,0,.2,1)', ax = PORTRAIT ? 'Y' : 'X';
  const from = { fade: { opacity: 0, transform: 'translateY(18px)', easing: 'cubic-bezier(.2,.8,.2,1)' }, cut: {}, push: { transform: `translate${ax}(100%)`, easing: EIO },
    wipe: { clipPath: PORTRAIT ? 'inset(100% 0 0 0)' : 'inset(0 0 0 100%)', easing: EIO } }[index === 0 ? 'cut' : S.enter];
  const base = { opacity: 1, transform: 'none', clipPath: 'inset(0 0 0 0)' };
  const a = S.el.animate([{ ...base, ...from, offset: 0 }, { ...base, offset: inF }, { ...base, offset: outF, easing: 'ease-in' },
    next === 'fade' ? { ...base, opacity: 0, transform: 'translateY(-14px)', offset: 1 } : { ...base, offset: 1 }], { duration: S.dur * 1000, fill: 'both' });
  a.pause(); S.anims.push(a);
  return S;
}

function transitionOf(i) {
  const sc = TL.scenes[i], pv = TL.scenes[i - 1]; if (!pv) return 'fade';
  if (sc.transition) return sc.transition;
  if (M.transitions && M.transitions !== 'auto') return M.transitions;
  if (['section', 'outro'].includes(sc.layout) || (sc.tone || '') !== (pv.tone || '')) return 'wipe';
  if (sc.chapter && pv.chapter && sc.chapter !== pv.chapter) return 'push';
  return 'fade';
}
const hasChrome = S => S && !['title', 'outro', 'section'].includes(S.d.layout) && S.d.chrome !== false && S.d.tone !== 'accent';
/* nilai cubic-bezier(.65,0,.2,1) — sama persis dengan easing scene yang masuk, jadi kedua tepi menempel */
function bez(x, x1 = 0.65, y1 = 0, x2 = 0.2, y2 = 1) {
  x = clamp(x); let a = 0, b = 1, u = x; const f = (u, p, q) => 3 * (1 - u) * (1 - u) * u * p + 3 * (1 - u) * u * u * q + u * u * u;
  for (let i = 0; i < 30; i++) { u = (a + b) / 2; f(u, x1, x2) < x ? a = u : b = u; }
  return f(u, y1, y2);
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
  // push/wipe: scene lama ditahan di posisi akhirnya di bawah scene baru sampai tertutup → tidak ada layar kosong
  const pv = cur && cur.index > 0 ? scenes[cur.index - 1] : null, lt = cur ? t - cur.start : 0;
  if (pv && ['push', 'wipe'].includes(cur.enter) && lt < cur.T && !window.__SOLO__) {
    pv.el.style.display = 'block';
    for (const a of pv.anims) a.currentTime = pv.dur * 1000 - 0.01;
    for (const k of pv.ticks) k(pv.dur);
    pv.el.style.translate = cur.enter === 'push' ? (PORTRAIT ? `0 ${-100 * bez(lt / cur.T)}%` : `${-100 * bez(lt / cur.T)}% 0`) : 'none';
  }
  for (const S of scenes) if (!(S === pv && pv.el.style.display === 'block')) S.el.style.translate = 'none';
  // chrome
  const showChrome = hasChrome(cur), same = !pv || hasChrome(pv) === showChrome, cp = same ? 1 : clamp((lt - (['push', 'wipe'].includes(cur.enter) ? cur.T : 0)) / 0.3);
  chromeEls.wrap.style.opacity = showChrome ? cp : (same ? 0 : 1 - clamp(lt / 0.15));
  chromeEls.wrap.parentElement.classList.toggle('on-tone', !!cur && cur.d.tone === 'accent' && lt > cur.T * 0.5);
  if (cur) chromeEls.chap.textContent = cur.d.chapter || '';
  chromeEls.bar.style.width = (clamp(t / TL.total) * 100) + '%';
  // captions
  if (capEl) {
    const c = capChunks.find(x => t >= x.s - 0.05 && t < x.e);
    if (c) {
      if (capEl.textContent !== c.text) { // dua baris: kotaknya mengikuti lebar teks, bukan selebar layar
        capEl.style.width = ''; capEl.textContent = c.text; const cs = getComputedStyle(capEl);
        if (capEl.clientHeight > 1.6 * parseFloat(cs.lineHeight) + 2 * parseFloat(cs.paddingTop)) { const g = document.createRange(); g.selectNodeContents(capEl); capEl.style.width = Math.ceil(Math.max(...[...g.getClientRects()].map(r => r.width)) + 2 * parseFloat(cs.paddingLeft) + 2) + 'px'; }
      }
      capEl.style.opacity = 1;
    } else capEl.style.opacity = 0;
  }
}
window.seek = seek;
window.settleTimes = () => scenes.map(S => ({ id: S.d.id, t: S.start + clamp(S.lastEnd + 0.05, 0.6, S.dur - 0.45) }));

/* ---------- lint layout (dipanggil render.mjs lint) ---------- */
/* ---------- auto-fit: jika isi scene melewati zona aman, rapatkan bertahap ----------
   fit1 = jarak & padding dirapatkan · fit2 = + huruf turun satu tingkat (tetap ≥ ukuran minimum).
   Tidak pernah memperkecil di bawah batas baca; bila fit2 masih meluap, lint gagal → kurangi teks. */
function safeRect() {
  const cs = getComputedStyle(stage), px = v => parseFloat(cs.getPropertyValue(v));
  return { l: px('--pad-x'), r: TL.width - px('--pad-x'), t: px('--pad-top') - 32, b: TL.height - px('--pad-bot') + 16 };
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
const settleOf = S => S.start + clamp(S.lastEnd + 0.05, 0.6, S.dur - 0.45);
function sceneOverflows(S) { return [settleOf(S), ...(S.checks || []).map(t => S.start + t)].some(t => overflowAt(S, t)); }
function overflowAt(S, t0) {
  seek(t0);
  const SAFE = safeRect(), bad = r => r.width > 0 && (r.left < SAFE.l - 2 || r.right > SAFE.r + 2 || r.top < SAFE.t - 2 || r.bottom > SAFE.b + 2);
  for (const e of S.el.querySelectorAll('.blk, .t')) if (bad(e.getBoundingClientRect())) return true;
  const note = S.el.querySelector('.srcnote'); // isi tidak boleh menyentuh catatan sumber (HP di landscape punya kolom sendiri)
  if (note) { const y = note.getBoundingClientRect().top - 12; for (const e of S.el.querySelectorAll('.body .blk')) if (!e.closest('.php .dframe') && e.getBoundingClientRect().bottom > y) return true; }
  const sr = S.el.querySelector('.srch'); if (sr && !PORTRAIT && sr.offsetHeight > sr.parentElement.clientHeight + 4) return true; // daftar tidak memakan jarak ke judul
  if (brokenWords(S.el).length) return true;
  for (const hd of S.el.querySelectorAll('.hd')) {
    const lh = parseFloat(getComputedStyle(hd).lineHeight), lines = Math.round(hd.getBoundingClientRect().height / lh);
    if (lines > (PORTRAIT ? (hd.classList.contains('xl') ? 4 : 3) : (hd.classList.contains('xl') || hd.closest('.l-bullets,.l-split,.l-evidence') ? 3 : 2))) return true;
  }
  return false;
}
function fitScenes() {
  for (const S of scenes) {
    if (!sceneOverflows(S)) continue;
    S.el.classList.add('fit1'); S.fit = 1;
    if (!sceneOverflows(S)) continue;
    S.el.classList.add('fit2'); S.fit = 2;
  }
  window.fitReport = scenes.filter(S => S.fit).map(S => ({ scene: S.d.id, fit: S.fit }));
}

window.lint = () => {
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
  // bagian yang benar-benar terlihat: gambar yang di-zoom di dalam bingkai terpotong oleh bingkainya
  const clipped = o => {
    const q = o.getBoundingClientRect(), r = { left: q.left, top: q.top, right: q.right, bottom: q.bottom };
    for (let x = o.parentElement; x && x !== stage; x = x.parentElement) if (getComputedStyle(x).overflowX !== 'visible') {
      const c = x.getBoundingClientRect(); r.left = Math.max(r.left, c.left); r.top = Math.max(r.top, c.top); r.right = Math.min(r.right, c.right); r.bottom = Math.min(r.bottom, c.bottom);
    }
    return r;
  };
  const glyphs = root => [...root.querySelectorAll('svg.ico, .node, .vs, .join, img, .panel, .badge, .art, .core, .sat, .pill, .fn, .cd, .dframe, .rfm, .doc, .hbn')].filter(visible).map(o => ({ o, r: clipped(o) })).filter(g => g.r.right > g.r.left && g.r.bottom > g.r.top);
  const blocks = root => [...root.querySelectorAll('.blk')].filter(visible);
  const chromeEls_ = () => visible(chromeEls.wrap) ? [chromeEls.chap, chromeEls.wrap.querySelector('.brand')].filter(Boolean) : [];

  for (const S of scenes) {
    const id = S.d.id;
    const add = (level, kind, msg) => { const k = id + kind + msg; if (!seen.has(k)) { seen.add(k); out.push({ scene: id, level, kind, msg }); } };
    const settle = S.start + clamp(S.lastEnd + 0.05, 0.6, S.dur - 0.45);

    /* ---------- 1. pemeriksaan pada saat settle ---------- */
    seek(settle);
    for (const c of S.checks || []) if (overflowAt(S, S.start + c)) add('error', 'safe-area', `isi melewati zona aman di detik ${c.toFixed(1)} (sebelum daftar tersaring) — kurangi item atau ringkas teks`);
    seek(settle);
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
      if (t.scrollWidth > t.clientWidth + (t.querySelector('.mw') ? 24 : 6) && cs.display !== 'inline' && cs.overflow !== 'hidden') add('error', 'overflow', `teks meluap: ${lb(t)}`);
    }
    for (const hd of S.el.querySelectorAll('.hd')) {
      const lh = parseFloat(getComputedStyle(hd).lineHeight), lines = Math.round(hd.getBoundingClientRect().height / lh);
      const max = PORTRAIT ? (hd.classList.contains('xl') ? 4 : 3) : (hd.classList.contains('xl') || hd.closest('.l-bullets,.l-split,.l-evidence') ? 3 : 2);
      if (lines > max) add('error', 'headline', `headline ${lines} baris (maks ${max}): ${lb(hd)}`);
    }
    // ritme: jarak antar saudara sama, sejajar, tinggi kartu sama
    for (const c of S.el.querySelectorAll('.stack,.steps,.stats,.cmp,.bars,.chips,.pts,.tl,.tlv,.fl,.dl,.lines,.srs,.hbl')) {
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
      if (Math.min(...gaps) < 8 && !c.matches('.tl,.tlv,.fl')) add('error', 'spacing', `item ${nm(c)} terlalu rapat (${Math.round(Math.min(...gaps))} px)`);
      if (row) {
        if (!c.matches('.tl,.chips,.fl') && rs.some(r => Math.abs(r.bottom - rs[0].bottom) > 2)) add('error', 'align', `tinggi kartu ${nm(c)} tidak sama`);
        const firsts = kids.map(k => k.querySelector('.t')).filter(Boolean).map(t => t.getBoundingClientRect().top);
        if (firsts.length === kids.length && Math.max(...firsts) - Math.min(...firsts) > 3) add('error', 'align', `teks utama di ${nm(c)} tidak sejajar (selisih ${Math.round(Math.max(...firsts) - Math.min(...firsts))} px)`);
      } else if (rs.some(r => Math.abs(r.left - rs[0].left) > 2)) add('error', 'align', `item ${nm(c)} tidak rata kiri`);
    }
    for (const c of S.el.querySelectorAll('.art .core')) {  // ikon harus tepat di pusat lingkarannya
      const a = c.getBoundingClientRect(), b = c.closest('.art').querySelector('.r2 circle').getBoundingClientRect();
      if (Math.abs((a.left + a.right - b.left - b.right) / 2) > 3 || Math.abs((a.top + a.bottom - b.top - b.bottom) / 2) > 3) add('error', 'align', 'ikon judul tidak di tengah lingkarannya');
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
    if (window.__FONT_LOCAL__ && S === scenes[0]) add('warn', 'font-local', `font "${window.__FONT_LOCAL__}" tidak dibundel — tampilan bisa beda di komputer lain`);

    /* ---------- 2. sampel sepanjang animasi ---------- */
    for (let t = 0.05; t < S.dur - 0.05; t += 0.25) {
      seek(S.start + t);
      const b2 = blocks(S.el);
      for (let i = 0; i < b2.length; i++) for (let j = i + 1; j < b2.length; j++) {
        if (b2[i].contains(b2[j]) || b2[j].contains(b2[i])) continue;
        if (ov(b2[i].getBoundingClientRect(), b2[j].getBoundingClientRect(), 4)) add('error', 'motion-overlap', `${lb(b2[i])} menabrak ${lb(b2[j])} saat animasi (${t.toFixed(2)}s)`);
      }
      // yang terpotong bingkainya sendiri (kata berganti, baris yang menutup) memang tidak terlihat → bandingkan bagian yang tampak saja
      const t2 = texts([S.el]).map(({ o, r }) => { const c = clipped(o); return { o, r: { left: Math.max(r.left, c.left), top: Math.max(r.top, c.top), right: Math.min(r.right, c.right), bottom: Math.min(r.bottom, c.bottom) } }; }).filter(x => x.r.right > x.r.left && x.r.bottom > x.r.top);
      for (let i = 0; i < t2.length; i++) for (let j = i + 1; j < t2.length; j++)
        if (t2[i].o !== t2[j].o && ov(t2[i].r, t2[j].r, 2)) add('error', 'motion-overlap', `teks ${lb(t2[i].o)} melintasi ${lb(t2[j].o)} saat animasi (${t.toFixed(2)}s)`);
    }

    /* ---------- 3. subtitle ---------- */
    if (capEl) for (const c of capChunks.filter(c => c.s >= S.start && c.s < S.start + S.dur)) {
      seek((c.s + c.e) / 2);
      const cr = capEl.getBoundingClientRect(), lh = parseFloat(getComputedStyle(capEl).lineHeight);
      if (cr.height > lh * 2 + 40) add('error', 'caption', `subtitle > 2 baris: "${c.text.slice(0, 30)}"`);
      for (const b of blocks(S.el)) if (ov(cr, b.getBoundingClientRect(), 1)) add('error', 'caption-overlap', `subtitle menutupi ${lb(b)}`);
    }
  }
  return out;
};

/* ---------- boot ---------- */
(async function boot() {
  if (document.readyState === 'loading') await new Promise(r => addEventListener('DOMContentLoaded', r));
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
  // palet dari proyek user (build.py brand) — satu tema untuk seluruh video
  const pal = M.palette && M.palette[M.theme];
  if (pal) for (const k of ['bg', 'surface', 'surface2', 'line', 'text', 'muted', 'accent']) if (pal[k]) stage.style.setProperty('--' + k, pal[k]);
  if (M.accent) stage.style.setProperty('--accent', M.accent);
  const fill = !M.accent && pal && pal.fill; // warna bidang brand (tombol/stabilo) bila berbeda dari aksen teks, mis. lime terang + tulisan hitam
  if (fill) { stage.style.setProperty('--fill', fill); stage.style.setProperty('--tk', '28%'); stage.style.setProperty('--stab', fill); }
  // teks di atas warna aksen: putih atau gelap, mana yang lebih terbaca
  const acc = getComputedStyle(stage).getPropertyValue('--accent').trim();
  const L = hx => { const n = parseInt(hx.slice(1), 16), f = c => (c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; return 0.2126 * f(n >> 16) + 0.7152 * f((n >> 8) & 255) + 0.0722 * f(n & 255); };
  if (/^#[0-9a-f]{6}$/i.test(acc)) { const la = L(acc); stage.style.setProperty('--on-accent', (1.05 / (la + 0.05)) >= ((la + 0.05) / 0.0575) ? '#FFFFFF' : '#0B1020');
    if (fill) stage.style.setProperty('--on-fill', 1.05 / (L(fill) + 0.05) >= (L(fill) + 0.05) / 0.0575 ? '#FFFFFF' : M.theme === 'light' ? pal.text : pal.bg); }
  if (M.font && M.font.family) {
    const css = Object.entries(M.font.files || {}).map(([w, f]) => `@font-face{font-family:"${M.font.family}";font-weight:${w};src:url("${asset(f)}")}`).join('');
    document.head.appendChild(h('style', null, css + `#stage{--font:"${M.font.family}","Motion Sans",sans-serif}`));
  }
  if (M.fontDisplay && M.fontDisplay.family) {
    const css = Object.entries(M.fontDisplay.files || {}).map(([w, f]) => `@font-face{font-family:"${M.fontDisplay.family}";font-weight:${w};src:url("${asset(f)}")}`).join('');
    document.head.appendChild(h('style', null, css + `#stage{--font-d:"${M.fontDisplay.family}",var(--font,"Motion Sans"),sans-serif}`));
  }
  // bentuk sudut ikut proyek user (radius komponen di kodenya): rounded / soft / sharp
  stage.style.setProperty('--rk', { rounded: 1, soft: 0.5, sharp: 0.12 }[M.shape] ?? 1);
  stage.style.setProperty('--brand-c', fill || acc); stage.style.setProperty('--on-brand', getComputedStyle(stage).getPropertyValue(fill ? '--on-fill' : '--on-accent').trim() || '#FFFFFF');
  for (const sc of TL.scenes) if (sc.visual && sc.visual.type === 'draw') sc_svg[sc.visual.src] = await fetch(asset(sc.visual.src)).then(r => r.text());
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
  if (M.fontDisplay) { const f = M.fontDisplay.family, w = Object.keys(M.fontDisplay.files || {}); await Promise.all(w.map(x => document.fonts.load(`${x} 40px "${f}"`)));
    if ([...document.fonts].some(x => x.family.replace(/["']/g, '') === f && x.status !== 'loaded')) throw new Error(`font judul "${f}" gagal dimuat — cek file font`); }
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
