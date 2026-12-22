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
| `brandSource`, `themeOptions` | dari `brand` | Folder proyek sumber & tema yang tersedia (bukti, jangan diisi manual) |
| `accent` | – | Hanya bila tidak ada `palette`: satu warna aksen hex dari logo/brand user (menimpa aksen palet) |
| `logo` | – | `assets/logo.svg|png` (transparan). Muncul kanan-atas & di title/outro |
| `brand` | – | Teks pengganti logo |
| `fps` | `30` | 24 / 25 / 30 / 60 |
| `captions` | **wajib `true`/`false`** | Subtitle ucapan di bawah video. **Tanyakan user dulu**; `null`/kosong ditolak `validate`. `true` otomatis menyisakan ruang bawah |
| `captionStyle` | portrait `word`, landscape `phrase` | `word` = beberapa kata besar, kata yang diucapkan disorot (gaya TikTok); `phrase` = satu frasa di kotak bawah |
| `motion` | `dynamic` | `calm` = tanpa fokus, transisi `fade` |
| `camera` | `false` | `true` = zoom pelan 3,5% di semua scene. Hanya bila user memintanya |
| `transition` | `auto` | Transisi bawaan: `auto`/`slide`/`wipe`/`zoom`/`fade`/`none` |
| `sfx`, `sfxVolume` | `false`, `0.6` | Efek suara tepat di waktu visual: whoosh menurut jenis transisi, pop di momen penting, klik di `demo`; 3 variasi bergiliran (tanyakan user) |
| `maxStaticGap` | `3` | `lint` memperingatkan (`still`) bila layar tanpa hal baru > N detik |
| `font` | Inter (dibundel) | Diisi `brand` dari font proyek user: `{"family":"Poppins","files":{"500":"assets/fonts/…woff2","700":"…"}}` |
| `tts` | lihat bawah | Provider & suara |
| `pronounce` | `{}` | Kamus pelafalan: `{"AI":"a i","SQL":"es kiu el"}` (hanya untuk suara, teks layar tetap) |
| `pacing` | `{lead:.5, tail:.7, cueLead:.12}` | Hening awal/akhir scene (dtk) & berapa dtk elemen muncul *sebelum* kata |
| `targetDuration` | – | Target durasi **total** video (detik). Dicek di `audio` & `verify`; jumlah `targetDuration` scene harus sama |
| `fit` | `{maxSpeed:1.25}` | Batas percepatan suara saat mengepaskan ke `targetDuration` scene |
| `music`, `musicVolume` | –, `0.14` | File musik (di-loop, fade, otomatis *ducking* saat suara) |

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
| `transition` | Transisi **masuk** ke scene ini (menimpa `meta.transition`). Morph: `{"type":"morph","from":2}` — sumber: scene `title/bullets/steps/stats/split/compare`; tujuan: `split/title/outro`. Tanpa `from` = item terakhir |
| `focus` | `false` mematikan sorot item di scene ini |
| `camera` | `true` menyalakan zoom pelan di scene ini (bawaan mati) |
| `chrome` | `false` untuk menyembunyikan label & logo scene itu |
| `pacing` | override `lead/tail/cueLead` untuk scene ini |
| `marks` | 1–3 coretan pada kata: `[{"type":"circle\|underline\|highlight\|strike","text":"…","cue":"x"}]`. `text` ≤ 28 kar., **persis** seperti di layar (tanpa `*`). Tanpa `cue` = segera setelah teksnya tampil. Tidak bisa pada angka berjalan `stats`/`bars` |
| `eyebrow` | teks kecil kapital di atas judul (≤ 24 kar. disarankan) |

Kunci berakhiran `Cue` (mis. `subtitleCue`) atau objek berisi `"cue":"x"` mengikat elemen ke penanda `[[x]]`.

## Layout
Batas karakter di-*enforce* `validate`; lint browser memverifikasi hasil akhirnya. Angka di bawah = **landscape**.

**Portrait** (`meta.format: "portrait"`) memakai semua layout yang sama dalam satu kolom, dengan batas lebih ketat: headline ≤ 52, title (title/outro) ≤ 40, subtitle ≤ 90, lede ≤ 110, `steps`/`timeline` title ≤ 34 & text ≤ 90 (`bullets`/`steps` 4 item: text ≤ 56), `timeline` 3–4 item (vertikal), `split` ≤ 3 poin, `compare` 2–3 poin/sisi, `quote` ≤ 110, `stats` nilai ≤ 8 karakter. Teks minimum 36px dan zona aman (kiri 72, kanan 152, atas 224, bawah 420) dijaga `lint`.

**Penjelasan menyusul judul:** item `bullets`/`steps`/`timeline`/`stats` boleh punya `textCue`; judul muncul di `cue`, penjelasannya di `textCue`. Tempatnya sudah disediakan, jadi tidak ada yang bergeser.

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

### `line` — perubahan dari waktu ke waktu (satu garis)
`headline` (≤ 64), `prefix`/`suffix`/`decimals`, `min` (dasar sumbu, bawaan 0), `items` = 3–8 titik (portrait ≤ 6) `{label, value, cue?}`. Garis tergambar sampai titik yang sedang diucapkan; titik **tanpa** cue dibagi rata di antara titik yang ber-cue, jadi cukup beri cue pada titik yang disebut. Label nilai hanya tampil di titik penting (awal, akhir, ber-cue).
Label ≤ 14 (7–8 titik: 10; portrait 9 / 5 titik: 7 / 6 titik: 6). `min` selain 0 membesar-besarkan perubahan: sebutkan di layar bila dipakai.

### `donut` — bagian dari keseluruhan
`headline` (≤ 44), `suffix`/`prefix`, `items` = 2–5 `{label(≤20), value(>0), cue}` dari terbesar ke terkecil, `center:{value(≤7), label(≤14)}` opsional. Dengan `suffix:"%"` jumlahnya harus ≤ 100.

### `clip` — video asli user, penuh layar
```json
{"id":"toko","layout":"clip","headline":"Warung ramai, *untung* tipis?","position":"top",
 "clip":{"src":"assets/toko.mp4","from":3.5,"to":9,"volume":0.3},
 "narration":"Warung ramai terus, tapi untungnya tipis?"}
```
`clip`: `src`, `from`/`to` (detik, bawaan seluruh video), `volume` 0–1 (bawaan 0), `loop`, `fit` `cover`|`contain`, `align` `center|top|bottom|left|right` (bagian yang dipertahankan saat terpotong), `speech`.
Opsional: `headline` (≤ 44), `lede` (≤ 60, mis. jabatan), `items` ≤ 3 chip `{icon, text(≤28), cue}`, `position:"top"`. Semua teks berada di atas kotak solid agar terbaca di gambar apa pun.
- `speech:true` = suara scene diambil dari video; `narration` wajib berisi transkripnya. Tidak bisa bersama `targetDuration`/`loop`/`cue`.
- Tanpa `narration` dan `hold`: durasi scene = panjang potongan.
- Klip lebih pendek dari scene → gambar terakhir diam (`audio` memperingatkan) kecuali `loop:true`.

### `compare` — dua kolom
`headline`, `left:{title(≤28), points[2–4 ≤60; portrait+subtitle ≤36], cue}`, `right:{…}`. Tiap poin boleh teks biasa atau `{"text":"…","cue":"x"}` agar muncul satu per satu. Kiri bertanda ✗ (lama/masalah), kanan ✓ + sorot aksen (pilihan yang direkomendasikan).

### `split` — teks kiri, visual kanan
`headline` (≤ 44), `lede`, `items:[{icon, text(≤70), cue}]` (0–4), dan `visual`:
- `{"type":"icon","icon":"video","icons":["clock","target"],"cue":"v"}` (hingga 4 ikon satelit)
- `{"type":"image","src":"assets/foto.jpg","cue":"v"}`
- `{"type":"code","lines":["…"],"cue":"v"}` (1–9 baris, ≤ 34 kar., tampil per baris)
- `{"type":"phone","src":"assets/layar.png","badge":"Tersambung","badgeIcon":"check","badgeCue":"ok","cue":"v"}` — screenshot aplikasi dalam bingkai HP (screenshot tegak, ±9:19). `badge` ≤ 22 kar., muncul di dalam panel.

- `{"type":"clip","src":"assets/produk.mp4","from":0,"to":6,"loop":true,"cue":"v"}` — klip di dalam panel; pilihan sama dengan layout `clip`.

### `quote`
`text` (≤ 140, `*sorot*`, `textCue`), `author` (`authorCue`). Bila kutipan itu juga diucapkan, tiap kata muncul saat diucapkan.

### `kinetic` — teks besar mengikuti ucapan (hook, pernyataan kunci)
`items:[{text(≤40, portrait ≤32, `*sorot*`), icon?, cue}]` (1–6 kalimat, tampil bergantian memenuhi layar). Item pertama boleh tanpa cue (tampil langsung).
Tulis `text` dengan kata yang **sama** seperti di narasi → tiap kata muncul tepat saat diucapkan; kata yang tidak ada di narasi menyusul 70 ms setelah kata sebelumnya. Ukuran huruf dipilih otomatis (terbesar yang muat). Kata terpanjang ≤ 24 huruf (portrait 15). Taruh cue kalimat berikutnya setelah jeda (koma/titik) agar kata terakhir sempat terbaca.
```json
{"id":"hook","layout":"kinetic","narration":"Tagihan listrik, [[b]] bikin kaget?",
 "items":[{"text":"Tagihan *listrik*"},{"text":"bikin *kaget?*","cue":"b","icon":"zap"}]}
```
Bila subtitle aktif dan semua kata narasi sudah ada di layar, subtitle scene itu disembunyikan (tidak dobel).

### `demo` — cara pakai aplikasi/website di atas screenshot asli
`headline` (≤ 44; browser landscape ≤ 36), `device`: `"phone"` (bawaan) | `"browser"` (+ `url` ≤ 40, portrait ≤ 30), `screens:[{src}]` (1–6 screenshot), `items` = 1–5 aksi berurutan:

| `do` | Isi | Yang terjadi |
|---|---|---|
| `tap` | `target:[x,y,lebar,tinggi]`, `go`?, `zoom`? | kursor (browser) / titik ketuk (HP) menuju target, menekan; `go: 2` membuka screenshot ke-2 dari titik klik |
| `zoom` | `target`, `zoom`? (1–3) | mendekat ke bagian yang dibahas |
| `scroll` | `to` | menggulir sampai y=`to` menjadi tepi atas layar (screenshot panjang) |
| `show` | `go` | berganti layar tanpa klik (mis. hasil selesai dimuat) |

Semua koordinat = **piksel screenshot yang sedang tampil**. Tiap aksi: `cue` + `text` opsional (label langkah, ≤ 40, portrait ≤ 34). `validate` menolak target di luar gambar atau yang belum tergulir ke layar. Screenshot HP ideal ≥ 2,05× lebarnya, browser 16:9.
```json
{"id":"cara","layout":"demo","device":"phone","headline":"Catat jualan, *langsung*",
 "narration":"[[a]] Tekan catat penjualan. [[b]] Lalu simpan.",
 "screens":[{"src":"assets/beranda.png"},{"src":"assets/catat.png"}],
 "items":[{"do":"tap","target":[40,324,700,126],"go":2,"text":"Catat penjualan","cue":"a"},
          {"do":"tap","target":[40,1294,700,126],"text":"Simpan","cue":"b"}]}
```

## Contoh lengkap
`examples/demo/storyboard.json` (14 scene, semua layout, morph) · `examples/demo-portrait/storyboard.json` (hook kinetik, subtitle per kata) · `examples/demo-app/storyboard.json` (demo aplikasi HP & browser; aplikasinya fiktif) · `examples/promo-warung/storyboard.json` (klip, donat, garis, coretan; klip ilustrasi, angka fiktif).

## Batas tambahan agar teks tidak terbelah / bertumpuk
- Judul item `steps` 4 kolom: kata terpanjang ≤ 13 huruf. `timeline` 4 kolom ≤ 16, 5 kolom ≤ 13 (landscape). Ganti kata panjang ("Memperhitungkan") dengan yang pendek ("Hitung").
- Portrait + subtitle: `bullets`/`steps`/`timeline` maks. 3 item, `bars` maks. 5.
- Angka `stats` dihitung seperti tampil di layar (dengan titik ribuan): `1250000` + `Rp` = `Rp1.250.000` (11 kar.).
