# Format `storyboard.json`

```json
{
  "meta":   { ... },
  "scenes": [ { "id": "s01", "layout": "title", "narration": "…", … } ]
}
```

## `meta`
| Kunci | Default | Keterangan |
|---|---|---|
| `title` | – | Judul video; jadi nama file `out/<judul>.mp4` |
| `format` | **wajib** | `"landscape"` (1920×1080) atau `"portrait"` (1080×1920). **Tanyakan user dulu**; kosong/`null` ditolak `validate` |
| `lang` | `id-ID` | Lokal pemformatan angka (`1.250` vs `1,250`) |
| `theme` | **wajib** | `"dark"` \| `"light"`. Ikut proyek user; bila proyek punya dua tema **tanyakan user**. `null` ditolak `validate` |
| `palette` | dari `brand` | `{"light":{bg,surface,surface2,line,text,muted,accent}, "dark":{…}}` — hex solid, dibaca dari proyek user. Dicek kontras (teks ≥ 4.5:1) |
| `palette.<tema>.fill` | dari `brand` (opsional) | Warna **bidang** brand bila berbeda dari aksen teks, mis. lime terang untuk tombol/stabilo + hijau tua untuk teks. Dipakai di nomor, ikon judul, stabilo, scene `tone:"accent"` |
| `brandSource`, `themeOptions` | dari `brand` | Folder proyek sumber & tema yang tersedia (bukti, jangan diisi manual) |
| `accent` | – | Hanya bila tidak ada `palette`: satu warna aksen hex dari logo/brand user (menimpa aksen palet) |
| `shape` | `rounded` | Bentuk sudut kartu/panel: `rounded` \| `soft` \| `sharp`. Diisi `brand` dari radius komponen proyek user |
| `transitions` | `auto` | `auto` = `wipe` untuk babak baru (section/outro/ganti `tone`), `push` saat `chapter` berganti, `fade` selain itu. Atau kunci ke satu jenis: `fade` \| `push` \| `wipe` \| `cut` |
| `focus` | `true` | Kartu yang sedang diucapkan diberi garis aksen. `false` mematikan |
| `logo` | – | `assets/logo.svg|png` (transparan). Muncul kanan-atas & di title/outro |
| `brand` | – | Teks pengganti logo |
| `fps` | `30` | 24 / 25 / 30 / 60 |
| `captions` | **wajib `true`/`false`** | Subtitle ucapan di bawah video. **Tanyakan user dulu**; `null`/kosong ditolak `validate`. `true` otomatis menyisakan ruang bawah |
| `sfx`, `sfxVolume` | `false`, `0.6` | Efek suara sesuai aksi (pop, klik kursor, ketikan, whoosh saat layar bergeser) tepat di waktu visual (tanyakan user) |
| `mustShow` | – | Hal yang wajib muncul (diucapkan atau tertulis): `["gratis ongkir", "garansi\|bergaransi"]`. `\|` = salah satu ejaan. Ada yang terlewat → `validate` menolak |
| `maxStaticGap` | `9` | Peringatan bila layar tanpa elemen baru > N detik |
| `font` | Inter (dibundel) | Diisi `brand` dari font proyek user: `{"family":"Poppins","files":{"500":"assets/fonts/…woff2","700":"…"}}` |
| `fontDisplay` | dari `brand` (opsional) | Font khusus judul & angka besar bila proyek memakai dua font. Bentuknya sama dengan `font` |
| `tts` | lihat bawah | Provider & suara |
| `pronounce` | `{}` | Kamus pelafalan: `{"AI":"a i","SQL":"es kiu el"}` (hanya untuk suara, teks layar tetap) |
| `pacing` | `{lead:.5, tail:.7, cueLead:.12}` | Hening awal/akhir scene (dtk) & berapa dtk elemen muncul *sebelum* kata |
| `targetDuration` | – | Target durasi **total** video (detik). Dicek di `audio` & `verify`; jumlah `targetDuration` scene harus sama |
| `fit` | `{maxSpeed:1.25}` | Batas percepatan suara saat mengepaskan ke `targetDuration` scene |
| `music`, `musicVolume` | –, `0.14` | File musik (di-loop, fade, otomatis *ducking* saat suara). `render` juga membuat versi `.tanpa-musik.mp4` dari gambar yang sama |

### `meta.tts`
| provider | Keterangan |
|---|---|
| `edge` (default) | `{"provider":"edge","voice":"id-ID-ArdiNeural","rate":"+0%","pitch":"+0Hz"}`. Gratis, perlu internet, **timing kata asli** (paling akurat). Suara ID: `ArdiNeural`, `GadisNeural`. `rate`: `-10%` lebih lambat/tenang |
| `files` | Audio sendiri/ElevenLabs/rekaman: taruh `audio/<id-scene>.mp3|wav|m4a`. Timing kata dihitung dari jeda nyata di audio |
| `espeak` | Offline (`espeak-ng`), kualitas robotik; untuk draf |
| `mock` | Suara sintetis (bukan ucapan) untuk uji alur & sinkron. `--provider mock` di CLI |

## `scene` (umum)
| Kunci | Keterangan |
|---|---|
| `id` | unik, `a-z0-9_-` |
| `layout` | salah satu dari tabel di bawah |
| `narration` | teks TTS dengan penanda `[[cue]]`. Kosong + `hold` (dtk) = scene tanpa suara |
| `chapter` | label kecil kiri-atas (tidak tampil di title/section/outro) |
| `targetDuration` | Durasi scene **exact** (detik, dibulatkan ke frame). Suara dipercepat bila perlu, atau diberi hening bila kependekan. Tidak boleh bersama `hold` |
| `chrome` | `false` untuk menyembunyikan label & logo scene itu |
| `pacing` | override `lead/tail/cueLead` untuk scene ini |
| `eyebrow` | teks kecil kapital di atas judul (≤ 24 kar. disarankan) |

| `transition` | paksa cara scene ini MASUK: `fade` \| `push` \| `wipe` \| `cut`. Biasanya tidak perlu diisi |
| `tone` | `"accent"` = latar penuh warna aksen (flat). Hanya `section`, `statement`, `bignum`. Bila dipakai di satu `section`, pakai di semua `section`. Maks. 1–2 di luar itu |
| `mark`, `markCue` | sorotan pada `*kata*` di `headline`: `"underline"` (garis) atau `"marker"` (stabilo), digambar tepat saat diucapkan. `*kata*` ≤ 16 kar. |
| `source` | catatan sumber di bawah (≤ 80; portrait ≤ 44). `false` = angka milik user sendiri. Untuk layout berdata |

Kunci berakhiran `Cue` (mis. `subtitleCue`) atau objek berisi `"cue":"x"` mengikat elemen ke penanda `[[x]]`.

## Layout
Batas karakter di-*enforce* `validate`; lint browser memverifikasi hasil akhirnya. Angka di bawah = **landscape**.

**Portrait** (`meta.format: "portrait"`) memakai semua layout yang sama dalam satu kolom, dengan batas lebih ketat: headline ≤ 52, title (title/outro) ≤ 40, subtitle ≤ 90, lede ≤ 110, `steps`/`timeline` title ≤ 34 & text ≤ 90, `timeline` 3–4 item (vertikal), `split` ≤ 3 poin, `compare` 2–3 poin/sisi, `quote` ≤ 110, `stats` nilai ≤ 8 karakter. Teks minimum 36px dan zona aman atas 200/bawah 260 dijaga `lint`.

### `title` / `outro`
`title` (≤ 44, `*sorot*`), `subtitle` (≤ 110, `subtitleCue`), `eyebrow`, `icon` (ikon pada kartu orbit).
`outro` menambah `items: [{icon, text(≤28), cue}]` (maks 3 chip ajakan).

### `section`
`number` (default urutan), `title` (≤ 40), `subtitle`, `eyebrow`.

### `bullets` — 2–4 kartu
`headline` (≤ 44), `lede` (≤ 130), `items:[{icon, title(≤34), text(≤80), cue}]`.

### `steps` — 2–4 langkah horizontal bernomor
`headline` (≤ 64), `items:[{title, text, cue}]`. Batas per jumlah item (title / text):
2 → 40 / 120 · 3 → 30 / 90 · 4 → 24 / 60.

### `timeline` — 3–5 tonggak
`headline`, `items:[{label(≤12), title, text, cue}]`. Batas: 3 → 30/90 · 4 → 24/60 · 5 → 18/44.

### `stats` — 1–3 angka besar (count-up)
`headline`, `items:[{value, prefix, suffix, decimals, group(false=tanpa pemisah ribuan), label(≤40), cue}]`.
Panjang tampilan angka: 1 tile ≤ 10 · 2 ≤ 7 · 3 ≤ 6 karakter.

### `bars` — 2–6 batang horizontal
`headline`, `suffix`/`prefix`, `max`, `items:[{label(≤20), value, cue}]`.

### `compare` — dua kolom
`headline`, `left:{title(≤28), points[2–4 ≤60; portrait+subtitle ≤44], cue}`, `right:{…}`. Kiri bertanda ✗ (lama/masalah), kanan ✓ + sorot aksen (pilihan yang direkomendasikan).

### `split` — teks kiri, visual kanan
`headline` (≤ 44), `lede`, `items:[{icon, text(≤70), cue}]` (0–4), dan `visual`:
- `{"type":"icon","icon":"video","icons":["clock","target"],"cue":"v"}` (hingga 4 ikon satelit)
- `{"type":"image","src":"assets/foto.jpg","cue":"v"}`
- `{"type":"code","lines":["…"],"cue":"v"}` (1–9 baris, ≤ 34 kar., tampil per baris)
- `{"type":"phone","src":"assets/layar.png","badge":"Tersambung","badgeIcon":"check","badgeCue":"ok","cue":"v"}` — screenshot aplikasi dalam bingkai HP (screenshot tegak, ±9:19). `badge` ≤ 22 kar., muncul di dalam panel.

- `{"type":"draw","src":"assets/x.svg","cue":"v"}` — ilustrasi garis yang menggambar dirinya. Lihat *Ilustrasi* di bawah.
Foto (`image`) membesar sangat pelan agar hidup; `"still":true` mematikan.

### `statement` — tipografi bertahap
`lines:[{text(≤24; portrait ≤28), cue}]` (1–3), `icon`, `eyebrow`. Baris lama meredup saat baris baru diucapkan.
`strikeCue` pada satu baris = baris itu dicoret saat dibantah, lalu baris berikutnya memberi yang benar.

### `bignum` — satu angka raksasa
`value`, `valueCue`, `prefix`, `suffix`, `decimals`, `label` (≤ 90; portrait ≤ 70), `eyebrow`. Tampilan ≤ 12 kar. (portrait ≤ 9).
- `from`: angka awal yang tampil dulu lalu berhitung ke `value` saat diucapkan (mis. 45 → 5). Mengisi layar sebelum cue.
- `short` + `compare:{label, value, cue}`: dua batang dengan panjang sebanding.

### `chart` — garis tren
`headline`, `points:[{label, value, cue?}]` 3–12 (portrait 3–7), `prefix`/`suffix`/`decimals`, `focus` (nomor titik yang ditonjolkan, bawaan terakhir), `source`.
Titik tanpa cue diisi di antara cue terdekat; beri cue minimal di titik awal, titik balik, dan akhir. Sumbu mulai dari nol bila wajar; bila tidak, bidang di bawah garis tidak diarsir.

### `pictogram` — "7 dari 10"
`headline`, `value`, `total` (3–24; portrait 3–20), `icon`, `label` (≤ 60), `valueCue`, `source`.

### `flow` — proses yang mengalir
`headline`, `items:[{icon, title, text?, cue}]` 2–5. Batas title/text: 2 → 30/80 · 3 → 26/70 · 4 → 22/54 · 5 → 18/40.

### `evidence` — kutipan dari dokumen/berita/ulasan nyata
`headline` (≤ 44), `lede`, `doc:{publisher(≤26), date(≤16), title(≤70), excerpt(≤170, *bagian kunci* distabilo), cue, markCue}`.

### `demo` — screenshot dengan kamera, bingkai, dan kursor
`headline`, `frame`: `browser` \| `phone` \| `none` (foto/peta/diagram), `src`, `url`, `steps:[{label(≤42), x, y, w, h, cue}]` (maks. 4; portrait 3), `wideCue` (kamera mundur).
- `x,y,w,h` = **pecahan 0–1 dari ukuran gambar**. Jangan ditebak: `build.py grid <gambar>` membuat kisi, Read hasilnya, lalu isi.
- Per langkah: `src` lain (pindah layar), `"click":false` (tanpa kursor, mis. menunjuk angka), `"zoom":false` (tanpa mendekat).
- `frame:"phone"` di landscape memakai tinggi layar penuh di sisi kanan. Kartu yang disebut tapi tidak muat di satu layar → potret posisi gulir berikutnya dan pasang sebagai `src` langkah itu.
- `cursor:false` untuk seluruh scene, `maxZoom` bawaan 2.2. Screenshot sebaiknya lebar ≥ 2000px agar tetap tajam.

### `reveal` — sebelum/sesudah
`headline`, `before:{src, label(≤24)}`, `after:{src, label, cue}`. Dua gambar **berukuran sama**. Garis menyapu penuh, lalu berhenti di tengah.

### `swap` — satu kalimat, satu kata berganti
`before` (≤ 28; portrait ≤ 30), `items:[{text, icon?, cue}]` 2–5, `after` (opsional, batas sama), `afterCue`, `eyebrow`.
`text` ≤ 20 (portrait ≤ 13, atau ≤ 11 bila ber-ikon). Kata pertama hadir sejak awal supaya kalimat tidak bolong; kata berikutnya masuk tepat saat diucapkan. Kalimat harus tetap benar untuk **setiap** kata. Beri jarak ≥ 0,6 dtk antar kata; panjang kata sebaiknya mirip.

### `search` — mengetik, lalu daftar tersaring
`headline`, `query` (≤ 34; portrait ≤ 22), `queryCue` (mulai mengetik), `resultCue` (menyaring; bawaan sesudah ketikan selesai), `placeholder`, `match` (nomor item yang tersisa, mis. `2` atau `[2,4]`), `items:[{icon, title(≤36; portrait ≤28), text(≤36; portrait ≤32), tags?}]` 3–4, `source`.
`validate` mengecek kata kuncinya memang ada di item yang cocok saja; cocok lewat makna → isi `tags`. Isi daftar bukan data asli → `"source": "data contoh"`.

### `hub` — banyak ke satu, atau satu ke banyak
`headline`, `dir`: `in` (bawaan) \| `out`, `hub:{label(≤26; portrait ≤18), icon, cue?}` atau `"logo": true` (memakai `meta.logo`), `items:[{icon, title(≤28; portrait ≤22), cue}]` 3–5, `source`.
Garis tergambar saat itemnya disebut; `hub.cue` membuat pusatnya berdenyut saat namanya diucapkan. Bila urutannya penting pakai `flow`, bukan `hub`.

## Ilustrasi (`split` → `visual.type: "draw"`)
SVG yang Anda gambar sendiri untuk topik apa pun. Panel menjaganya tetap di tempat. Aturan (ditegakkan `validate`):
- `viewBox` ±480×400, `fill="none" stroke="currentColor" stroke-width="7"`, ujung bulat; 6–20 bentuk.
- Warna hanya `none`, `currentColor`, `var(--accent|--text|--muted|--line|--surface|--tint)`. Tanpa gradasi, teks, gambar, filter, `style`.
- Urutan elemen = urutan digambar: dasar/garis tanah → bentuk besar → detail. Satu bidang aksen saja.
- Benda dikenali dari siluetnya; sisakan ruang kosong. **Lihat hasilnya di `stills`**; tidak mirip → sederhanakan atau pakai ikon/foto.
Contoh: `examples/story/assets/warung.svg`.

### `quote`
`text` (≤ 140, `*sorot*`, `textCue`), `author` (`authorCue`).

## Contoh lengkap
`examples/demo/storyboard.json` (13 scene, layout dasar) · `examples/story/storyboard.json` (10 scene, layout bercerita) · `examples/album/storyboard.json` (6 scene: `swap`, `search`, `hub`, coretan, `mustShow`).

## Batas tambahan agar teks tidak terbelah / bertumpuk
- Judul item `steps` 4 kolom: kata terpanjang ≤ 13 huruf. `timeline` 4 kolom ≤ 16, 5 kolom ≤ 13 (landscape). Ganti kata panjang ("Memperhitungkan") dengan yang pendek ("Hitung").
- Portrait + subtitle: `bullets`/`steps`/`timeline` maks. 3 item.
- Angka `stats` dihitung seperti tampil di layar (dengan titik ribuan): `1250000` + `Rp` = `Rp1.250.000` (11 kar.).
