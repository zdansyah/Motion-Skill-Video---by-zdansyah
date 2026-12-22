# Design system (1920×1080 landscape)

Tujuan: **simple, clean, rapi, bersih — tetap eye-catching.** Kesan "mahal" datang dari disiplin, bukan dekorasi.

## Portrait 1080×1920 (TikTok/Reels/Shorts)
- Zona aman: kiri **72**, kanan **152**, atas **224**, bawah **420** (subtitle berhenti di y=1500; konten di atasnya) — area di luar itu tertutup UI platform (nama akun, caption, tombol suka/komentar). Label bab di y=136, progress bar di tepi atas.
- Satu kolom; headline + konten **dikelompokkan di tengah vertikal**; kartu langkah berbaris (angka kiri), timeline vertikal, `compare` bertumpuk, panel visual di bawah teks.
- Skala teks portrait: **36 · 40 · 42 · 48 · 80 · 104** (angka stat 132–200); minimum 36px.
- Prinsip flat, satu aksen, kosakata gerak tetap sama dengan landscape.

## Grid & safe area (landscape)
- Kanvas 1920×1080, margin kiri/kanan **120px**, atas **120px** (label bab di y=48), bawah **96px** (200px bila `captions`).
- Layout halaman: *headline* di atas (maks. 2 baris), konten di area sisa, **terpusat vertikal**. Layout dua kolom: grid `5fr/7fr` (bullets) atau `1fr/760px` (split).
- Tidak ada elemen absolut bebas. Semua posisi berasal dari CSS grid/flex di `player/theme.css`; lint menolak apa pun yang keluar safe area atau bertabrakan.

## Tipografi (Inter — dibundel sebagai "Motion Sans" di `player/fonts/`, OFL)
| Peran | Ukuran | Berat |
|---|---|---|
| Judul besar (title/section/outro) | 112px, line-height 1.06 | 700, tracking −2% |
| Headline halaman | 76px (64px di layout dua kolom), line-height 1.12, `text-wrap:balance` | 700, tracking −1.8% |
| Judul kartu | 40px | 700 |
| Isi / lede | 32–38px | 500, warna *muted* |
| Eyebrow / label | 26–30px KAPITAL, tracking 14–16% | 700–800 |
| Angka stat | 112–200px (menurut jumlah tile) | 700, tabular |
**Tracking tidak pernah lebih rapat dari −2%** (lint menolak < −2.6%: huruf menempel). **Minimum 30px.** Video dilihat di layar kecil/ponsel; teks kecil = gagal lint.

## Warna — flat, 60-30-10
- **60%** latar solid (`#0B1020` gelap / `#F5F7FC` terang) · **30%** kartu/teks/garis (permukaan solid `#141B30`, garis `#26304D`) · **10%** satu aksen (sorot kata, angka, ikon, progress, tombol/badge).
- **Tanpa gradasi, glow, bayangan, blur, tekstur.** Tint aksen = campuran solid (`--tint`). Logo juga flat.
- Maks. 1–2 kata disorot per judul. Merah lembut hanya untuk ✗ di `compare`.
- Kontras teks ≥ 4.5:1 (lint font/kontras, QA manual untuk tema terang).

## Ritme visual tanpa gradasi
Karena tidak ada dekorasi, kualitas ditentukan oleh: (1) ukuran yang berani (judul 112px, angka 112–200px), (2) ruang kosong ≥ 40%, (3) satu titik fokus per scene, (4) gerak yang menempel di kata, (5) selingan layout lega.

## Skala (token)
- Teks: **30 · 34 · 40 · 48 · 64 · 76 · 112** (+ angka besar). Berat: **500 · 600 · 700**.
- Spacing: kelipatan 8 (8, 16, 24, 32, 40, 48, 56, 64…). Radius 24/28/40.

## Gerak (satu kosakata)
| Nama | Dipakai untuk | Durasi |
|---|---|---|
| `rise` | headline, kartu langkah, lede | 0.6–0.7s, ease-out cubic |
| `pop` | ikon, node, panel, chip (overshoot kecil) | 0.5–0.9s |
| `left`/`right` | kartu bullets, poin, kolom compare | 0.55–0.7s |
| `word` | judul besar, per kata, stagger 70 ms | 0.7s |
| `growx` | garis timeline, batang | 0.6–1.1s |
| count-up | angka stat & bar | 1.1–1.3s |
| transisi scene | `slide`/`zoom` 0.6s · `wipe`/`morph` 0.7s · `fade` 0.5s, berpusat di batas scene | otomatis memendek bila hening antar scene sempit |
| coretan (`marks`) | tergambar 0.4s (lingkaran 0.6s) mulai dari katanya diucapkan; `strike` memakai merah ✗, lainnya aksen | menandai satu kata, bukan hiasan |
| line / donut | garis & irisan tumbuh sampai data yang sedang diucapkan | satu warna aksen; irisan = tingkat terang berbeda dari warna itu (tiap irisan tetap solid), bukan pelangi |
| demo | kursor 0.6s → klik 0.65s setelah cue → layar baru membuka dari titik klik 0.4s; zoom 0.55s, gulir 0.8s | setiap gerak punya penyebab di layar |
| kamera | mati secara bawaan (`camera: true`: skala 0.965 ↔ 1) | zoom tanpa tujuan = kesan buatan mesin |
| fokus | item aktif: garis aksen + latar tint; item lewat: redup 45% | 0.35s |

Judul scene baru sudah terbawa masuk bersama transisi → tidak ada layar kosong di antara scene. Latar tetap satu warna solid. Tidak ada goyang, blur masuk, atau efek *pencar*.

## Ritme untuk video panjang
- Setiap 2–4 scene isi, sisipkan scene "napas" (`section`, `quote`, `stats`).
- Maks. 1 sorotan visual baru tiap kalimat; jangan menampilkan >4 elemen sekaligus.
- Jangan ulangi layout yang sama >2 kali berturut-turut.
- Gunakan ikon yang **bermakna** (bukan dekorasi); jika ragu pakai `check`/`sparkles`.

## Hal yang dilarang
Gradien/glow/bayangan · teks <30px · gambar di luar `split` · aksen kedua · animasi tanpa cue · posisi manual · menurunkan batas karakter untuk "memuat" teks · mematikan lint.

## Auto-fit (bila isi padat)
Runtime mengukur tiap scene setelah font termuat. Bila ada teks/blok keluar zona aman, headline melebihi batas baris, atau kata terbelah:
`fit1` jarak/padding dirapatkan (tetap kelipatan 8) → `fit2` huruf turun satu tingkat (76→64, 40→36, 34→30; portrait 80→68, 48→42, 40→36).
Tidak pernah di bawah minimum. Bila masih meluap → lint ✗ → teks harus diringkas.

## Palet dari proyek user
Peran warna sama untuk semua proyek; nilainya diambil dari kode user oleh `build.py brand`:
| Peran | Dipakai untuk | Sumber umum |
|---|---|---|
| `bg` | latar (60%) | `--background`, `bg`, body background |
| `surface` / `surface2` | kartu, panel, track bar | `--card`, `--surface`, `--muted` |
| `line` | garis tepi kartu | `--border`, `divider` |
| `text` / `muted` | teks utama / sekunder | `--foreground`, `--muted-foreground` |
| `accent` | sorot kata, angka, ikon, badge, bar (10%) | `brand`/`primary` yang berwarna (primary monokrom → cari warna brand lain) |
Teks di atas aksen dipilih otomatis (putih/gelap) menurut kontras. Gradasi brand → warna solid pertama.
