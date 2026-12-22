---
name: motion-video
description: Membuat video animasi bernarasi untuk topik apa pun — edukasi, promo produk/jasa/aplikasi, company profile, acara, pengumuman, tutorial, presentasi — dalam format LANDSCAPE 16:9 (1920×1080, YouTube/presentasi) atau PORTRAIT 9:16 (1080×1920, TikTok/Reels/Shorts/Status), dari skrip/proyek memakai text-to-speech. Animasi menempel pada kata yang diucapkan, bisa dikunci ke durasi tertentu, desain flat dan rapi dengan warna, tema, font, dan logo yang DIBACA dari proyek user (CSS/Tailwind/shadcn/Flutter/Android). Bisa memakai klip video asli user, grafik, coretan pada kata, dan subtitle .srt. Selalu menanyakan format (portrait/landscape), subtitle, dan tema dark/light bila proyek user punya dua tema. Gunakan saat user minta "buat video", "video dari skrip/teks", "text to speech jadi video", "video animasi/explainer/motion/promo/iklan/TikTok/Reels/Shorts/YouTube", "voice over", "video dari rekaman/klip saya", atau memberi skrip/outline/timestamp yang harus divisualkan dengan suara.
---

# Motion Video — skrip → suara → animasi → MP4 (landscape / portrait)

Skill ini mengubah skrip menjadi video **landscape 1920×1080** atau **portrait 1080×1920** yang suaranya, animasinya, dan durasinya **selalu sinkron**.
Semua dikerjakan lokal: `Python + ffmpeg + Node/Playwright` (render frame-by-frame, bukan rekam layar).

## Lima prinsip (tidak boleh dilanggar)

1. **Audio adalah jam tunggal.** Durasi scene = durasi file audio TTS yang *diukur* (ffprobe) + lead/tail tetap, dibulatkan ke frame. Tidak pernah ditebak → video tidak bisa "lari" dari suara.
2. **Animasi menempel di kata.** Di narasi, tulis penanda `[[nama]]` tepat sebelum kata yang memicu elemen. Waktu kata datang dari boundary TTS (atau jeda nyata di audio), bukan dari perkiraan.
3. **Hanya layout dari pustaka — tidak ada scene buatan sendiri.** 16 layout bergrid, ukuran font minimum 30px, safe area tetap. Tidak ada posisi bebas → tidak ada teks/ikon bertumpuk. `lint` membuktikannya di browser sebelum render, di titik akhir **dan** sepanjang animasi. Lihat "Anti-anomali" di bawah.
4. **Flat & clean — tanpa gradasi.** Latar satu warna solid, satu aksen (≈10% layar), tanpa gradien/glow/bayangan/blur, satu font (Inter, **dibundel** di `player/fonts/` → tampilan sama di semua komputer), 3 berat huruf, satu skala ukuran, spacing kelipatan 8. Eye-catching datang dari **ukuran, kontras, ruang kosong, dan ritme gerak**, bukan dari efek. Lint menolak gradien & bayangan.
5. **Kurangi teks, jangan kecilkan font.** Layar = angka, kata kunci, ikon; suara = penjelasan. Batas karakter ada agar tetap lega.

## Alur kerja

Semua perintah: `python3 .claude/skills/motion-video/scripts/build.py <perintah> <folder-proyek>`

| # | Langkah | Perintah | Hasil |
|---|---------|----------|-------|
| 0 | Cek alat (sekali) | `doctor .` | ffmpeg/node/playwright/edge-tts siap |
| 1 | **Intake** — tanyakan hanya yang belum jelas (lihat bawah) | — | brief |
| 2 | Buat proyek **+ baca identitas proyek user** | `init video-saya --from <folder-kode-user>` (atau `brand video-saya --from …` kemudian) | `storyboard.json` berisi palet/tema/font/logo asli user + `brand.json` (bukti file:baris) |
| 2b | **Tawarkan 3 konsep cerita**, tunggu pilihan (lewati bila user sudah memberi naskah/susunan) → `reference/concepts.md` | — | satu konsep terpilih |
| 3 | **Tulis storyboard** dari skrip user (aturan di bawah) | edit `storyboard.json` | |
| 4 | Validasi cepat | `validate video-saya` | error/peringatan batas karakter, ikon, cue |
| 4b | **Anggaran waktu** (wajib bila user menyebut durasi/detik) | `plan video-saya` | perkiraan durasi & jumlah kata maks per scene vs target |
| 5 | Suara + timeline | `audio video-saya` | `build/timeline.json`, `voice.wav`, tabel durasi |
| 6 | Cek layout di browser | `lint video-saya` | harus **lint OK** (✗ = wajib diperbaiki, ⚠ = lihat di stills) |
| 7 | **Lihat hasilnya** | `stills video-saya` lalu **Read** `build/stills/sheet_*.png` | contact sheet tiap scene |
| 8 | Preview cepat (opsional) | `preview video-saya` | `out/preview.mp4` 960×540 |
| 9 | Render final + audit | `render video-saya` | `out/<judul>.mp4` + `out/<judul>.srt` + laporan `VERIFIKASI`. Versi lama otomatis diarsipkan ke `out/archive/` |

`all <proyek>` menjalankan 4→9 berurutan (termasuk contact sheet, tanpa preview).
`lint`/`stills`/`render` mendeteksi sendiri bila storyboard atau audio berubah dan membangun ulang timeline; `render` keluar dengan error bila VERIFIKASI gagal — jangan serahkan videonya. Preview interaktif dengan audio: `serve <proyek>` → buka `http://localhost:8765`.

**Wajib sebelum render final:** `lint` = OK dan Anda sudah **melihat contact sheet** (langkah 7) serta memperbaiki apa pun yang janggal. Jangan render 10 menit lalu baru menemukan teks salah.

Kecepatan render terukur ±1× durasi video di 4 core (36 dtk video ≈ 29 dtk render di 1080p); video 10 menit ≈ 10–15 menit. Jalankan di background untuk video panjang dan beri tahu user. Render ulang scene yang tidak berubah tidak perlu TTS ulang (cache per teks+suara).

## Anti-anomali — kenapa satu scene bisa "beda sendiri" dan cara mencegahnya

Gejala yang pernah terjadi: satu scene tampil lain dari yang lain — badge/mockup HP menimpa judul, judul terpotong, font atau warna latar berbeda, teks menempel/bertumpuk. Penyebabnya hampir selalu satu dari ini:

| Penyebab | Pencegahan (wajib) |
|---|---|
| AI membuat **scene/HTML/CSS sendiri** karena layout pustaka "kurang pas" (mis. HP + badge melayang + garis putus-putus) | **Dilarang.** Jangan mengedit `player/` per video dan jangan menambah elemen berposisi bebas. Pilih layout yang ada; untuk cara pakai aplikasi pakai `demo` (kursor/ketukan di atas screenshot asli), untuk satu screenshot diam pakai `split` + `visual.type:"phone"`, untuk rekaman video pakai `clip`. Bila benar-benar tidak ada layout yang cocok, katakan ke user — jangan improvisasi. |
| Elemen muncul/bergerak lalu **menabrak teks di tengah animasi** | `lint` menyampel tiap 0,25 dtk (`motion-overlap`) dan memeriksa ikon/gambar/panel/badge vs teks (`visual-overlap`). |
| **Font sistem berbeda** (Inter tidak terpasang → font pengganti lebih lebar → teks membungkus beda, huruf menempel) | Font dibundel; runtime gagal keras bila font tidak termuat. Jangan mengganti `meta.font` tanpa file font. |
| Teks terlalu panjang untuk kolom | Auto-fit (`fit1` rapatkan jarak → `fit2` turunkan huruf satu tingkat, tetap ≥ minimum) lalu `lint` menolak sisanya: `safe-area`, `text-overlap`, `word-break` (kata terbelah), `clipped`, `spacing`/`align` (jarak & perataan tidak konsisten). ⚠ `dense` = sudah dipadatkan otomatis — lebih rapi bila teks diringkas. |
| Gaya per scene berbeda / warna tidak cocok dengan brand user | Satu `meta.theme` + palet dari proyek user (`brand --from`) untuk seluruh video; lint menolak gradasi/bayangan. |

Setelah mengubah `player/theme.css` atau `player/runtime.js` (pengembang skill), jalankan **`python3 scripts/stress.py <folder-sementara>`**: semua layout × semua jumlah item × teks di batas maksimum × kedua format × dengan/tanpa subtitle harus lint OK.

## Gerak (motion) — hidup secara bawaan, tetap tertib

Semua ini otomatis; storyboard biasa sudah bergerak tanpa tambahan apa pun. Durasi scene dan sinkron suara **tidak** berubah.

| Gerak | Perilaku | Atur |
|---|---|---|
| **Transisi** | `auto`: bab/judul/penutup → `wipe` (panel aksen menyapu), penekanan (`kinetic`/`quote`/`stats`) → `zoom`, lanjutan → `slide` (portrait: geser ke atas) | `scene.transition` atau `meta.transition`: `auto · slide · wipe · zoom · fade · none` |
| **Morph** | nomor/ikon/kartu item scene lama tumbuh menjadi panel/ikon besar scene baru | `scene.transition: {"type":"morph","from":2}` (2 = item ke-2 scene sebelumnya) |
| **Fokus** | item yang sedang dibahas menyala, yang sudah lewat meredup, semua kembali saat narasi selesai | `scene.focus: false` untuk mematikan |
| **Frame pertama** | scene pertama sudah menampilkan judul sejak frame 0 (frame itu jadi thumbnail); kata sorot hook menyala saat diucapkan | jangan beri `headlineCue`/`titleCue` di scene pertama — `lint` menolak |
| **Kamera** | **mati** secara bawaan: zoom pelan terus-menerus tanpa tujuan membuat video terasa buatan mesin. Zoom yang punya tujuan ada di `demo` | `meta.camera: true` / `scene.camera: true` bila user memintanya |
| **Teks kinetik** | layout `kinetic`: kalimat pendek memenuhi layar, kata muncul saat kata yang sama diucapkan | lihat *Pilih layout* |

Aturan pakai:
- Biarkan `auto`. Override hanya bila ada alasan cerita; **morph maks. 1–2 per video** dan hanya bila scene baru memang membahas item itu.
- `kinetic` untuk hook, pernyataan kunci, dan jeda antar bab — bukan untuk penjelasan. Maks. ±1 per 4 scene; portrait: sangat disarankan sebagai scene pertama.
- User minta tenang/formal → `meta.motion: "calm"` (tanpa fokus, transisi memudar).
- **Isi jeda, jangan biarkan layar diam > 3 dtk.** Penjelasan kartu bisa menyusul judulnya (`textCue` pada item `bullets`/`steps`/`timeline`/`stats`), dan poin `compare` bisa muncul satu per satu (`{"text":"…","cue":"x"}`). Lihat `examples/demo` scene s03 dan s08.

## Demo aplikasi/website (layout `demo`)

Kursor atau titik ketuk bergerak di atas **screenshot asli user**, menekan tombol, lalu layar berikutnya terbuka dari titik yang ditekan. Format & aksi: `reference/storyboard-format.md`. Contoh: `examples/demo-app`.

1. **Minta screenshot asli** dari user (sebutkan layar mana saja), atau ambil sendiri dari aplikasi/website user yang bisa dibuka. **Jangan pernah menggambar tampilan palsu**; satu tombol karangan merusak kepercayaan.
2. **Read** tiap screenshot, ukur tombolnya, tulis `target: [x, y, lebar, tinggi]` dalam piksel screenshot itu.
3. Taruh `[[cue]]` di kata kerja ("[[a]] Tekan simpan"): kursor berangkat di kata itu dan klik ±0,65 dtk kemudian. Beri jarak antar aksi ≥ 1,2 dtk; `audio` memperingatkan aksi yang terpotong.
4. `stills` memotret **saat tiap tombol ditekan**: periksa titik ketuknya benar-benar di tombol yang dimaksud.
5. Tampilkan hanya langkah yang membuktikan janji video (2–4 aksi per scene), akhiri dengan layar hasil.

## Klip video asli user (layout `clip`, atau `visual.type:"clip"` di `split`)

Rekaman toko, produk, layar, atau orang bicara tampil di dalam video. Gambarnya diambil per frame, jadi tetap tepat waktu. Format: `reference/storyboard-format.md`. Contoh: `examples/promo-warung`.

1. **Lihat isinya dulu**, jangan menebak dari nama file: `ffmpeg -i klip.mp4 -vf "fps=1,scale=240:-1,tile=6x4" -frames:v 1 lembar.png` lalu **Read**. Pilih potongan `from`/`to` (detik) yang paling jelas, 3–8 dtk per potongan.
2. Salin klip ke `assets/` proyek. Video tegak cocok untuk portrait, mendatar untuk landscape; bila berlawanan pakai `split` (`validate` memperingatkan).
3. Suara klip **mati** secara bawaan. `"volume": 0.3` untuk suasana (otomatis mengecil saat narator bicara).
4. **Orang bicara** → `"speech": true`: suara orang itu menjadi suara scene, tanpa TTS. `narration` = transkrip persis ucapannya. Anda tidak bisa mendengar audio: **minta transkrip ke user**, jangan mengarang ucapan orang. Potong `from`/`to` tepat sebelum dan sesudah kalimat.
5. Pastikan user berhak memakai rekaman itu; tanyakan bila ada wajah orang lain atau data pribadi yang terlihat. Jangan memakai klip dari internet tanpa izin.

## Coretan pada kata (`marks`)

Lingkaran, garis bawah, stabilo, atau coret yang tergambar tepat saat katanya diucapkan: `"marks":[{"type":"circle","text":"Rp99.000","cue":"h"}]`. Berlaku di semua teks layar kecuali angka berjalan `stats`/`bars`. **Maks. 1 coretan per scene** (2–3 hanya untuk pasangan harga lama–baru), dan tidak di setiap scene. `strike` = salah/lama, `circle` = angka/kata yang harus diingat, `underline` = penegasan, `highlight` = frasa kunci dalam kalimat.

## Subtitle terpisah (`.srt`)

`render` selalu menulis `out/<judul>.srt` (atau `srt <proyek>` tanpa render). Ini berkas untuk diunggah sebagai teks tertutup di YouTube/Facebook, terpisah dari subtitle yang menempel di gambar (`meta.captions`); tidak perlu ditanyakan, cukup sebutkan di laporan.

## Panduan format

| | Landscape 16:9 | Portrait 9:16 |
|---|---|---|
| Ukuran | 1920×1080 | 1080×1920 |
| Cocok untuk | YouTube, presentasi, webinar, website | TikTok, Reels, Shorts, Status, Story |
| Durasi umum | 2–20+ menit | 15–90 detik (maks ±3 menit) |
| Scene | 15–45 dtk, 40–110 kata | **5–12 dtk, 15–35 kata** |
| Hook | ≤ 15 dtk | **1–3 detik pertama** harus menarik |
| Jeda `lead`/`tail` | 0.5 / 0.7 dtk | 0.35 / 0.5 dtk (otomatis) |
| Layar diam maks | 3 dtk (⚠ `still`) | 3 dtk (⚠ `still`) |
| Zona aman | samping 120, atas 120, bawah 96 | kiri 72, **kanan 152** (tombol suka/komentar), **atas 224, bawah 420** (nama akun & caption); subtitle berhenti di y=1500 |
| Tata letak | 2 kolom (teks kiri, visual kanan), baris horizontal | **1 kolom bertumpuk**, timeline vertikal, kartu langkah berbaris |
| Teks minimum | 30px | **36px** (layar ponsel kecil) |
| Batas teks | lihat storyboard-format.md | lebih ketat: headline ≤ 52, title ≤ 40, text item ≤ 90 (4 item: ≤ 56) |

Portrait: satu gagasan per scene, kalimat sangat pendek, angka besar, ajakan (simpan/ikuti/bagikan) di scene terakhir. Subtitle (bila disetujui user) sangat disarankan di portrait karena banyak ditonton tanpa suara — tawarkan, tetap tanyakan.
Zona aman portrait dihitung untuk unggahan biasa. Untuk **iklan berbayar** panduan platform jauh lebih ketat (kira-kira y 288–1248): katakan ke user dan minta mereka cek pratinjau di pengelola iklan.

## Tentukan cakupan dulu
| Permintaan | Lakukan |
|---|---|
| Video baru dari skrip | Gerbang keputusan (format dulu!) → alur 0→9 |
| Versi portrait/landscape dari video yang sudah ada | Salin proyek, ubah `meta.format`, **tulis ulang** narasi/teks sesuai panduan format, ulangi `validate` → `audio` → `lint` |
| Ubah teks/angka/satu scene | Edit `storyboard.json` → `audio` (hanya scene berubah yang di-TTS) → `lint` → `stills` → `render` |
| Ganti suara/tema/warna | Ubah `meta` → `audio` (suara baru di-cache ulang) → `stills` → `render` |
| Revisi skrip besar | Setujui narasi dulu, baru storyboard; jangan render sebelum narasi final |

## Kontrol waktu — saat user menetapkan durasi (WAJIB dipakai)

Dua jenis permintaan, keduanya ditangani agar hasil tidak gagal atau melar:

**A. Hanya TTS (tanpa target waktu)** — durasi mengikuti suara; sinkron dijamin oleh prinsip 1–2. Tidak perlu `targetDuration`.

**B. User menetapkan waktu** ("video 5 menit", "scene ini 12 detik", skrip bertimestamp `00:00–00:12 …`):
1. Terjemahkan ke `targetDuration` (detik) **per scene** dan `meta.targetDuration` (total). Dari timestamp: durasi scene = start berikutnya − start ini (scene terakhir = akhir − start). Jumlah `targetDuration` harus = target total.
2. Jalankan `plan` **sebelum** TTS. Perbaiki teks sampai tidak ada baris `TERLALU PANJANG` / `terlalu sepi`. Aturan praktis: Indonesia ≈ 14 karakter/dtk (≈ 2,3 kata/dtk), Inggris ≈ 15; kurangi `lead`+`tail` (±1,2 dtk) dari target scene.
3. `audio` mengukur durasi asli lalu **mengepaskan** otomatis:
   - terlalu panjang → suara dipercepat (`atempo`, nada tetap) hingga muat, maks `meta.fit.maxSpeed` (default 1.25×); animasi ikut menyesuaikan karena timing kata ikut diskalakan. >1.15× diberi peringatan (terdengar cepat → lebih baik pangkas narasi);
   - terlalu pendek → sisa waktu menjadi hening di akhir (peringatan bila sepi >3 dtk → tambah narasi);
   - mustahil muat → **ditolak** dengan saran "pangkas jadi ≤ N kata". Perbaiki teks, jangan naikkan `maxSpeed` melewati 1.3.
4. `verify` memeriksa **TIMING BUDGET**: tiap scene ber-target = target persis (±1 frame) dan total = target video.

Durasi scene hasil `targetDuration` **tepat ke frame**, sehingga titik waktu (mis. scene ke-3 mulai di 00:24.000) pasti sesuai permintaan. Jangan pernah memperpanjang video dengan menurunkan kecepatan suara atau mematikan fit; ubah teks atau target.

## Identitas visual = milik proyek user (bukan karangan Anda)

Video harus terasa satu keluarga dengan website/aplikasi user. **Sebelum menulis storyboard, periksa proyek user dulu:**

1. Ada kode proyek (repo web, Next/React/Vue, Tailwind, shadcn, Flutter, Android, landing page HTML)? → `build.py brand <video> --from <folder>` (atau `init … --from`). Skrip membaca CSS variables, `.dark`/`[data-theme]`, Tailwind v3/v4 (`@theme`, oklch), shadcn (HSL), `theme.ts`/`colors.ts`, design tokens JSON, Flutter `Color(0xFF…)`/`darkTheme`, Android `colors.xml`/`values-night`, font (`next/font`, Google Fonts, `@font-face`, `--font-sans`, pubspec) dan logo — lalu menulis `meta.palette` per tema, logo, font ke storyboard. Font Google tanpa file lokal diunduh otomatis (bila internet ada).
2. **Baca laporannya dan tunjukkan ringkasannya ke user** (warna aksen, latar, font, logo, sumbernya). Peran yang tidak ditemukan ditandai *turunan*; aksen "BAWAAN SKILL" artinya proyek tidak punya warna brand → **tanyakan**.
3. Tidak ada kode? Ambil dari bahan user (logo, screenshot, brosur, website): warna dari logo/brand, bukan selera Anda. Tidak ada bahan sama sekali → tanyakan warna brand & logo; bila user menyerahkan, pakai bawaan skill dan **sebutkan** di laporan.
4. Gradasi di brand **diratakan** ke warna solid dominan (video tetap flat). Logo bergradasi → minta versi flat, atau pakai dengan izin user.
5. Satu video = satu tema + satu palet. Jangan mencampur, jangan menambah warna di luar palet (kecuali merah ✗ di `compare`).

## Gerbang keputusan — TANYAKAN dulu, jangan putuskan sendiri

Sebelum membuat storyboard final, tanyakan hal berikut dalam **satu pesan** (pakai `AskUserQuestion` bila tersedia; sertakan opsi "lewati, pakai rekomendasi"):

0. **Format video?** (PERTANYAAN PERTAMA, wajib) — *"Video ini untuk di mana — landscape (YouTube, presentasi, website) atau portrait (TikTok, Reels, Shorts, Status WA)?"* Opsi: **Landscape 16:9 · 1920×1080** / **Portrait 9:16 · 1080×1920**.
   - Jangan menebak dari topik. `validate` menolak storyboard sampai `meta.format` diisi `"landscape"` atau `"portrait"` (nilai awal proyek baru = `null`).
   - Bila user menyebut platform, cukup konfirmasi: YouTube/presentasi/webinar/website → landscape; TikTok/Reels/Shorts/Status/Story → portrait.
   - Format menentukan ritme, bukan hanya ukuran — lihat *Panduan format* di bawah. Video yang sama untuk dua platform = dua storyboard terpisah (teks & ritme berbeda), bukan sekadar di-crop.
0b. **Tema dark atau light?** — wajib ditanyakan **bila proyek user punya dua tema** (laporan `brand`: "proyek punya DUA tema"): *"Website/aplikasi Anda punya tema terang dan gelap — videonya mau DARK atau LIGHT?"*. Proyek hanya punya satu tema → pakai itu dan sebutkan. Tanpa proyek → tanyakan sekalian. `validate` menolak sampai `meta.theme` diisi `"dark"`/`"light"` (nilai awal = `null`). Palet tema terpilih diambil dari `meta.palette[theme]`.
1. **Subtitle?** — *"Mau pakai subtitle (teks ucapan TTS tampil di bawah video)?"* Opsi: **Tidak (rekomendasi untuk video penjelasan bersih)** / **Ya, per kata** (besar, kata yang diucapkan disorot — gaya TikTok) / **Ya, per frasa** (kecil di bawah — gaya YouTube).
   - **Jangan pernah menyalakan subtitle/caption/transkrip di layar tanpa jawaban user.** `validate` menolak storyboard sampai `meta.captions` diisi `true`/`false` secara eksplisit (nilai awal proyek baru = `null`).
   - Bila "Ya": `meta.captions: true` + `meta.captionStyle: "word"|"phrase"` (bila kosong: portrait = per kata, landscape = per frasa) (layout otomatis menyisakan ruang bawah, lint ikut menjaga).
2. **Efek suara?** (whoosh pergantian scene, pop hanya di momen penting seperti angka & ajakan, klik di `demo`; bervariasi, tepat di waktu visual) → `meta.sfx`. Default **tidak** bila tidak dijawab.
3. **Musik latar?** → `meta.music` (otomatis menurun saat ada suara). Default tidak.
4. **Ada titik waktu yang harus pas?** (durasi total/per scene/timestamp) → bagian *Kontrol waktu*.

Pertanyaan yang jawabannya sudah jelas dari permintaan user tidak perlu ditanyakan ulang.

## Intake (maks. satu pesan, lewati yang sudah diketahui)

- **Tujuan & audiens** video, serta **durasi target** (menentukan jumlah scene: ±150 kata ≈ 1 menit). Apakah ada titik waktu yang harus tepat (timestamp)? Jika ya → bagian *Kontrol waktu*.
- **Skrip**: sudah ada? Jika belum, tulis dari outline lalu minta user setujui *narasinya* dulu (revisi teks murah, revisi render mahal).
- **Bahasa & suara**: default `edge` (gratis, perlu internet). Indonesia: `id-ID-ArdiNeural` (pria), `id-ID-GadisNeural` (wanita). Inggris: `en-US-AndrewNeural`, `en-US-AriaNeural`. Atau user punya rekaman/ElevenLabs → provider `files`.
- **Brand**: diambil dari proyek user (`brand --from`). Yang tidak ada di proyek (logo, nama brand) baru ditanyakan.
- **Baca bahan user dulu** (website, proyek, logo, foto, brosur): pakai warna, nama, dan aset aslinya. **Harga, tanggal, syarat, nama, angka diambil dari bahan user — jangan dikarang.** Jika belum ada, tulis placeholder jelas dan tandai di laporan.
- Jangan memakai nama/logo merek pihak lain sehingga tampak seperti akun/produk resminya.

Bila user tidak menjawab: tema & warna tetap dari proyek user bila ada; bila tidak ada proyek, pakai default (dark, aksen `#5B8CFF`, suara Ardi, tanpa musik) **dan sebutkan di laporan**.

## Menulis storyboard

Format lengkap: `reference/storyboard-format.md`. Contoh utuh 14 scene: `examples/demo/storyboard.json`.

### Tiga konsep dulu
User hanya memberi topik/produk? Tawarkan **3 konsep** dengan pintu masuk berbeda (nama, hook, alur layout, bahan yang dibutuhkan), rekomendasikan satu, tunggu pilihan. Kirim dalam satu pesan dengan pertanyaan Gerbang keputusan. Aturan & bank ide: `reference/concepts.md`. User sudah memberi naskah, susunan scene, atau bilang "langsung saja" → lewati.

### Naskah dulu, tunggu persetujuan
Susun naskah dengan alur: **hook → masalah/rasa penasaran → isi utama → bukti/cara → ajakan**. Hook harus terasa di ~5 detik pertama (janji nilai, pertanyaan tajam, atau angka mengejutkan); tawarkan 3 pilihan hook bila user ingin lebih menarik. Tunjukkan naskah (`build.py script <proyek>` menghasilkan `out/naskah.txt`, `--elevenlabs` menambah tag `<break>`), **tunggu disetujui**, baru storyboard/render. Untuk suara non-edge (ElevenLabs/rekaman sendiri) simpan per scene sebagai `audio/<id>.mp3` dan pakai provider `files`.

### Pola scene menurut topik
| Topik | Urutan layout yang bagus |
|---|---|
| Edukasi/tutorial | `title` → `bullets` (agenda) → [`section` → `steps`/`split` → `stats`] ×bab → recap `bullets` → `outro` |
| Promo produk/jasa | `title` (hook) → `bullets` (masalah) → `split` (produk: image) → `stats`/`bars` (bukti) → `compare` (vs alternatif) → `outro` (satu ajakan + kontak) |
| Aplikasi/software | `kinetic`/`title` (masalah) → `demo` (cara pakai di layar asli) → `demo`/`split` (hasilnya) → `stats` (bukti) → `outro` |
| Acara/pengumuman | `title` → `stats` (tanggal, lokasi, kuota) → `timeline` (rundown) → `bullets` (syarat) → `outro` (daftar) |
| Company profile | `title` → `quote` (visi) → `stats` (angka perusahaan) → `timeline` (sejarah) → `bullets` (layanan) → `outro` |

**Irama visual:** layar tidak boleh statis lama. Beri cue elemen baru minimal tiap ±3 dtk; `lint` memperingatkan (`still`) bila lebih lama (`meta.maxStaticGap`), dan (`read`) bila teks tampil kurang dari 0,5 dtk + 0,3 dtk per kata.

### Narasi (untuk telinga, bukan mata)
- Kalimat pendek (≤ 22 kata), satu gagasan per kalimat. Tulis seperti bicara.
- **Eja angka & singkatan sebagaimana diucapkan**: "tiga puluh frame per detik", bukan "30 fps"; huruf besar yang harus dibaca per huruf → tambahkan ke `meta.pronounce` (`"HD": "ha de"`). Teks di layar boleh angka. `validate` menandai angka/simbol/singkatan yang belum dieja dan memberi ejaannya — ikuti; singkatan yang memang dibaca apa adanya cukup didaftarkan sama (`"UMKM": "UMKM"`).
- Jangan membaca ulang teks layar kata demi kata. Layar = ringkasan/penegas, suara = penjelasan.
- Satu scene = satu ide, **15–45 detik** (≈ 40–110 kata). Lebih panjang → pecah.

### Struktur video panjang
`title` (hook ≤ 15 dtk, janji nilai) → agenda singkat (`bullets`/`steps`) → per bab: `section` + 2–4 scene isi → bagian bukti (`stats`/`bars`/`compare`) → `quote` atau recap (`bullets`) → `outro` (satu ajakan). Beri `chapter` pada tiap scene (label kecil di kiri-atas + progress bar).

### Pilih layout menurut isi
(Batas karakter di tabel = landscape; portrait lebih ketat dan dijaga `validate`.)
| Isi | Layout | Batas |
|---|---|---|
| Pembuka / penutup | `title` / `outro` | title ≤ 44 kar., outro ≤ 3 chip |
| Pergantian bab | `section` | title ≤ 40 kar. |
| 2–4 poin dengan penjelasan | `bullets` | title ≤ 34, text ≤ 80 |
| Urutan/proses | `steps` (2–4) atau `timeline` (3–5) | lihat tabel di referensi |
| Angka kunci | `stats` (1–3) | value pendek |
| Membandingkan besar antar hal | `bars` (2–6) | label ≤ 20 kar. |
| Naik-turun dari waktu ke waktu | `line` (3–8 titik, portrait 6) | satu garis; label pendek |
| Pembagian dari satu keseluruhan | `donut` (2–5 bagian) | jumlah persen ≤ 100; > 5 bagian → gabung jadi "Lainnya" |
| Rekaman asli user | `clip` | headline ≤ 44, ≤ 3 chip |
| Dua pilihan/sebelum-sesudah | `compare` | 2–4 poin tiap sisi ≤ 60 kar. |
| Penjelasan + ilustrasi/gambar/kode | `split` | visual: `icon` / `image` / `code` / `phone` / `clip` |
| Cara pakai aplikasi/website | `demo` | 1–5 aksi, 1–6 screenshot |
| Kutipan/pernyataan kuat | `quote` | ≤ 140 kar. |
| Hook / kalimat pukulan | `kinetic` (1–6 kalimat bergantian) | ≤ 40 kar. (portrait 32) per kalimat |

**Ritme:** jangan pakai layout yang sama >2 scene berturut-turut; selingi layout padat (`bullets`, `steps`) dengan layout lega (`section`, `quote`, `stats`). Jangan memaksa isi: batas karakter ada agar rapi — **ringkas teksnya, jangan kecilkan font**.

### Cue (inti sinkronisasi)
```json
"narration": "Ada tiga masalah. [[a]] Pertama, suara tidak sinkron. [[b]] Kedua, teks bertumpuk.",
"items": [ {"title":"Tidak sinkron","cue":"a"}, {"title":"Bertumpuk","cue":"b"} ]
```
- `[[a]]` menempel ke **kata berikutnya**; elemen muncul ±0,12 dtk sebelum kata itu diucapkan.
- **Setiap item/elemen animasi wajib punya cue.** Tanpa cue, waktunya dibagi rata (tidak sinkron) dan `validate` memberi peringatan.
- Urutan cue harus sama dengan urutan item. Hindari cue di 1 detik terakhir scene.
- Elemen kepala (headline/title) muncul otomatis di awal; subtitle/lede/visual bisa diberi `subtitleCue`/`ledeCue`/`visual.cue`.
- `*kata*` di judul = sorot warna aksen (maks. 1–2 kata per judul).

### Ikon, logo, gambar
- Ikon hanya dari `player/icons.json` (63 ikon: `check, zap, shield, users, clock, trending, rocket, bulb, target, chart, code, …`). Nama tak dikenal ditolak `validate`.
- Warna: dari `meta.palette[theme]` hasil `brand` (bg, surface, surface2, line, text, muted, accent). Tanpa proyek: satu aksen `meta.accent` dari logo/brand. Teks di atas aksen otomatis putih/gelap sesuai kontras. Jangan mengarang warna.
- Logo: `meta.logo` (svg/png transparan, tinggi ≥ 72px) otomatis di pojok kanan-atas + halaman judul.
- Gambar: `split` dengan `visual:{"type":"image","src":"assets/foto.jpg"}` (rasio ±760×640, di-crop *cover*). Jangan menaruh gambar di layout lain.
- Screenshot aplikasi/HP: `split` dengan `visual:{"type":"phone","src":"assets/layar.png","badge":"Tersambung","badgeIcon":"check","badgeCue":"ok","cue":"v"}` — bingkai HP flat, badge (≤ 22 kar.) selalu di dalam panel di atas HP, tidak menimpa judul.
- Font kustom: `meta.font = {"family":"Poppins","files":{"400":"assets/f/p4.woff2","800":"assets/f/p8.woff2"}}`.

## Setelah build — yang harus Anda lakukan

1. Baca output `audio`: tabel durasi + sumber timing. `boundaries` (edge) paling akurat; `anchored/estimated` (file sendiri/espeak) ±100–250 ms — cukup, tapi beri jarak antar cue ≥ 0,6 dtk.
2. `lint` harus bersih (tanpa ✗). Jika ada ✗: ringkas teks / ganti kata panjang / kurangi item / pecah scene, **bukan** mengecilkan font, mengubah CSS, atau mematikan lint. ⚠ `dense`/`cramped` → periksa scene itu di stills; sebaiknya ringkas. ⚠ `still` (layar diam) / `read` (kurang waktu baca) → perbaiki cue atau narasi, atau pertahankan dengan alasan yang Anda sebutkan ke user.
3. `stills` → **Read** setiap `sheet_N.png`. Periksa dengan `reference/qa-checklist.md` (teks terpotong, kesalahan ketik, ikon tak relevan, ruang kosong janggal).
4. `render`. Laporan `VERIFIKASI` harus **LOLOS**: resolusi, jumlah frame, durasi audio = video (< 1 frame), frame pertama berisi, SYNC AUDIT (onset suara tiap scene vs jadwal animasi), loudness ≈ −16 LUFS.
5. **Jujur soal yang belum diperiksa** (mis. "video belum saya tonton utuh; saya cek contact sheet + audit otomatis"). Laporkan ke user: path file, durasi, jumlah scene, suara/provider, hasil verifikasi (salin angkanya), dan apa pun yang kompromi. Jangan klaim "sinkron sempurna" tanpa laporan LOLOS.

## Troubleshooting singkat
- `edge-tts gagal`: tidak ada internet / host `speech.platform.bing.com` diblokir (proxy `HTTPS_PROXY` & CA `SSL_CERT_FILE` sudah dipakai otomatis) → pakai `--provider files` (taruh `audio/<id>.mp3`) atau `espeak`. `--provider mock` hanya untuk uji alur (suara sintetis, bukan ucapan).
- Kata dilafalkan salah → `meta.pronounce`, atau tulis ejaan fonetik di narasi (teks layar tetap benar karena terpisah).
- `audio` menolak scene ("tidak muat di targetDuration") → pangkas narasi sesuai saran jumlah kata, atau naikkan target scene dan kurangi scene lain.
- Cue terasa terlambat/terlalu awal → `meta.pacing.cueLead` (default 0.12; naikkan ke 0.2 agar visual lebih dulu).
- Jeda antar scene terlalu panjang/pendek → `meta.pacing.lead` (0.5) / `tail` (0.7), atau per scene `pacing`.
- Klip terlihat buram → sumbernya kecil; pakai `split`, bukan `clip` penuh. Video HP (rotasi, HDR) sudah ditangani otomatis.
- Mau subtitle → `meta.captions: true` (otomatis menyisakan ruang bawah).
- Scene tanpa suara (jeda visual) → kosongkan `narration` dan beri `"hold": 4`.
- Render terhenti di tengah → ulangi `render`; TTS tidak diulang (cache), hanya render.
