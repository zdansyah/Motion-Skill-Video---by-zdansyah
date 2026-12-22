# Motion Skill Video

Skill Claude untuk membuat video **landscape 16:9 (1920×1080)** atau **portrait 9:16 (1080×1920)** — format selalu ditanyakan dulu — dari skrip dengan **text-to-speech**, di mana animasi menempel tepat pada kata yang diucapkan, tampilan **flat, clean, rapi** (tanpa gradasi), dan hasilnya diaudit otomatis.

Skill: [`.claude/skills/motion-video`](.claude/skills/motion-video/SKILL.md)

## Pakai
Di Claude Code (folder ini), cukup minta: *"Buat video dari skrip ini …"* — skill `motion-video` akan jalan sendiri.
Manual:
```bash
S=.claude/skills/motion-video/scripts/build.py
python3 $S doctor .                         # cek alat
python3 $S init video-saya                  # lalu edit video-saya/storyboard.json
python3 $S all video-saya                   # validate → suara → lint → stills → render → verifikasi
python3 $S serve video-saya                 # preview interaktif dengan audio
```
Butuh: `ffmpeg`, `node` + `playwright` (chromium), `python3`, `edge-tts` (`pip install edge-tts`, perlu internet) atau audio sendiri (`provider: files`).

## Pasang global (semua proyek)
```bash
bash .claude/skills/motion-video/scripts/install_global.sh   # → ~/.claude/skills/motion-video
```

## Kenapa tidak drift
Durasi scene diukur dari audio TTS; semua animasi dihitung dari satu fungsi `seek(t)` dan dirender frame-demi-frame; audio master disusun per-sampel. `verify.py` mengaudit onset suara tiap scene terhadap jadwal animasi.

Contoh portrait (TikTok/Reels, 12 scene): [`examples/demo-portrait`](.claude/skills/motion-video/examples/demo-portrait/storyboard.json). Contoh landscape lengkap 14 scene: [`examples/demo`](.claude/skills/motion-video/examples/demo/storyboard.json). Pelajaran desain dari skill UI/UX acuan: [`reference/lessons-from-nuansa.md`](.claude/skills/motion-video/reference/lessons-from-nuansa.md).

## Gerak
- **Transisi** antar scene otomatis: `wipe` untuk bab baru, `zoom` untuk penekanan, `slide` untuk lanjutan, plus `morph` (item tumbuh jadi scene berikutnya).
- **Fokus**: kartu yang sedang dibahas menyala, yang lain meredup.
- **Demo aplikasi** (`demo`): kursor/ketukan di atas screenshot asli, zoom ke tombol, klik membuka layar berikutnya. Contoh: [`examples/demo-app`](.claude/skills/motion-video/examples/demo-app/storyboard.json).
- **Klip video asli** (`clip`): rekaman toko, produk, atau orang bicara dengan suara aslinya.
- **Grafik garis & donat** (`line`, `donut`) yang tergambar mengikuti ucapan.
- **Coretan** (`marks`): lingkari, garis bawahi, stabilo, atau coret kata tepat saat diucapkan. Contoh keempatnya: [`examples/promo-warung`](.claude/skills/motion-video/examples/promo-warung/storyboard.json).
- **Subtitle `.srt`** ikut dibuat setiap render, siap diunggah ke YouTube.
- **Tiga konsep cerita** ditawarkan dulu bila Anda baru punya topik.
- **Frame pertama langsung berisi** (jadi thumbnail), dan konten portrait menjauh dari area tombol TikTok/Reels/Shorts.
- **Teks kinetik** (`kinetic`): kalimat besar yang muncul kata demi kata mengikuti suara, untuk hook.
- **Subtitle per kata** ala TikTok atau per frasa.
- Mau tenang? `"motion": "calm"`.

## Kenapa teks tidak berantakan
- Font Inter **dibundel** (`player/fonts/`) → wrap & jarak huruf identik di semua komputer.
- Hanya layout pustaka (grid/flex), tracking ≥ −2%, `text-wrap:balance`, jarak kelipatan 8.
- **Auto-fit**: scene yang terlalu padat dirapatkan bertahap, tidak pernah di bawah ukuran minimum.
- `lint` di browser menolak: teks bertumpuk, kata terbelah, teks terpotong/keluar zona aman, ikon/gambar/badge menimpa teks, jarak antar item tidak sama, item tidak sejajar, tabrakan saat animasi, subtitle menutupi konten, gradasi/bayangan, frame pertama kosong. Ia juga memperingatkan layar yang diam > 3 detik dan teks yang terlalu singkat untuk dibaca.
- Uji ketahanan: `python3 .claude/skills/motion-video/scripts/stress.py /tmp/stress` (semua layout × teks maksimum × 2 format × tanpa subtitle/per frasa/per kata).

## Warna & tema ikut proyek Anda
```bash
python3 .claude/skills/motion-video/scripts/build.py init video-saya --from ../website-saya
```
Skill membaca warna (CSS variables, Tailwind, shadcn, Flutter, Android), tema terang/gelap, font, dan logo dari kode Anda — tidak dikarang. Bila proyek punya dua tema, AI wajib bertanya: video **dark** atau **light**?
