# Pelajaran dari skill `nuansa-ui-ux-design` (untuk coding) → diterapkan ke video

Sumber: github.com/zdansyah/nuansa-ui-ux-design-Skill-Agent (skill UI/UX web). Prinsipnya sama: **rapi karena disiplin sistem, bukan dekorasi.**

| Pelajaran di sana | Diterapkan di motion-video |
|---|---|
| Uji satu kalimat: *bersih, rapi, tidak kebanyakan teks* | Prinsip 4–5 di SKILL.md; batas karakter di `validate` |
| Warna 60-30-10, satu aksen, gradien paling banyak satu & halus | Lebih ketat: **nol gradasi**, satu aksen ≈10% |
| 1–2 font, 6–8 ukuran, 2–3 berat | Inter, skala 30/34/40/48/64/76/112, berat 500/600/700 |
| Spacing kelipatan 4/8, grid 12 kolom | Spacing kelipatan 8, grid CSS tetap, safe area |
| Whitespace ≥ 40% layar pertama | Layout lega, scene "napas" (`section`, `quote`, `stats`) |
| Hierarki: satu aksi primer, "seen first" | Satu titik fokus per scene; headline selalu muncul pertama |
| Hapus dulu, baru rapikan; teks pindah ke struktur (angka, chip, ikon) | Layar = ringkasan, suara = penjelasan; "ringkas teks, jangan kecilkan font" |
| Komponen bersama + token, bukan gaya per halaman | Layout pustaka + `theme.css` tunggal; tidak ada posisi manual |
| Gerbang verifikasi terukur (`check_all.js`: PASS/FAIL) | `lint` + `verify.py` (SYNC AUDIT, durasi, frame, loudness) |
| Cek setiap state, bukan happy path | Cek tiap scene lewat `stills` sebelum render; cek dengan data terpanjang |
| Tentukan cakupan dulu (quick fix / satu halaman / redesign) | Tabel "Tentukan cakupan dulu" di SKILL.md |
| `evals/` dengan prompt + grader tertulis | `evals/` di skill ini (kasus + grader) |
| Identitas sendiri, standar kualitas sama | Brand: logo + satu aksen; sistem tetap sama |
