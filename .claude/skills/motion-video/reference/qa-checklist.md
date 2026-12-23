# QA checklist (jalankan sebelum melapor selesai)

## A. Setelah `validate`/`audio`
- [ ] 0 error; peringatan "item tanpa cue" = **nol** (kecuali disengaja).
- [ ] Tabel durasi masuk akal: tiap scene 8–45 dtk; total ≈ target user (±10%).
- [ ] Sumber timing: `boundaries`/`synthetic` (akurat) atau `anchored` (baik). Jika `estimated` → cue berjarak ≥ 0,6 dtk.
- [ ] Tidak ada peringatan cue terbalik / terlalu dekat akhir scene.

## A0. Gerbang keputusan
- [ ] **Format (portrait/landscape) sudah ditanyakan** dan `meta.format` sesuai jawaban; ritme & panjang teks sesuai format (portrait: scene pendek, hook 1–3 dtk).
- [ ] Identitas **dibaca dari proyek user** (`brand --from`) atau dari bahan user; ringkasan warna/font/logo sudah ditunjukkan ke user. Tidak ada warna karangan.
- [ ] Bila proyek punya dua tema: **dark/light sudah ditanyakan**; `meta.theme` sesuai jawaban.
- [ ] Subtitle sudah **ditanyakan** dan `meta.captions` sesuai jawaban (bukan tebakan).
- [ ] Efek suara & musik sesuai jawaban user.
- [ ] Harga/tanggal/syarat/nama/angka cocok dengan bahan user (tidak ada yang dikarang). Logo/nama bukan milik pihak lain.
- [ ] Tidak ada layar statis > 9 dtk (peringatan `audio` nol).

## A2. Bila user menetapkan waktu
- [ ] `plan` tidak menampilkan TERLALU PANJANG; jumlah `targetDuration` = target video.
- [ ] Tidak ada scene dipercepat >1.15× tanpa alasan; tidak ada scene sepi >3 dtk.
- [ ] Verifikasi: TIMING BUDGET ✓ dan total video = target.

## B. Setelah `lint` + `stills` (lihat gambar sungguhan!)
- [ ] `lint OK` tanpa ✗ (termasuk: tanpa gradien/bayangan, font ≥30, tidak keluar safe area, tidak ada teks bertumpuk/terbelah/terpotong, jarak antar item sama, item sejajar, aman sepanjang animasi).
- [ ] Setiap ⚠ (`dense`, `cramped`) sudah dilihat di stills; bila terlihat padat → ringkas teks.
- [ ] Tidak ada scene yang "beda sendiri": semua dari layout pustaka, satu tema, satu aksen, tidak ada HTML/CSS tambahan.
- [ ] Squint test: dari contact sheet, tiap scene punya **1 titik fokus**; aksen hanya ±10% layar.
- [ ] Tidak ada typo/teks terpotong; nama, angka, dan istilah sama persis dengan skrip user.
- [ ] Judul tidak yatim (satu kata di baris kedua) — ubah kata/ringkas.
- [ ] Ikon relevan dengan isi; logo terbaca di latar.
- [ ] Tidak ada ruang kosong janggal (scene hampir kosong → tambah poin atau ganti layout `quote`/`section`).
- [ ] Layout berikutnya tidak identik >2 kali berturut-turut.
- [ ] Tes anti-slide (`storytelling.md` §6) dijawab dari contact sheet; peringatan "terasa seperti slide" nol.
- [ ] `demo`: `stills --at <id-scene>` → bingkai pas di elemen yang diucapkan, kursor tidak menutupi angka/teks penting.
- [ ] `draw`: benda langsung dikenali; `reveal`: kedua gambar seukuran.
- [ ] Yang disebut di narasi terlihat di layar. Data punya `source` (atau `false` = milik user). Kutipan `evidence` benar-benar ada.
- [ ] Layar demo diisi data contoh → tulis di `source` ("data contoh"). Fitur yang di aplikasinya masih "segera hadir" tidak diklaim sudah jalan.
- [ ] `stills --phone` sudah dilihat: semua teks penting terbaca seukuran HP, garis penghubung tidak putus/hilang.
- [ ] `meta.mustShow` diisi dari permintaan user dan semuanya ✓. Tiap hal wajib punya scene yang **memperlihatkannya**, bukan sekadar kata yang lewat.
- [ ] Kontras: teks muted masih terbaca (tema terang: periksa khusus).

## C. Setelah `render` (laporan `VERIFIKASI`)
- [ ] Resolusi sesuai format (1920×1080 / 1080×1920), fps sesuai, jumlah frame = timeline.
- [ ] Durasi video = durasi audio (selisih < 1 frame).
- [ ] SYNC AUDIT lolos (deviasi onset ≤ 150 ms untuk `boundaries`, praktisnya < 80 ms; ≤ 300 ms untuk sumber lain). Selisih yang besar dan **searah di semua scene** = jeda tetap mesin suara, bukan kebetulan.
- [ ] Suara di dalam MP4 = jadwal (awal/tengah/akhir): geseran < 1 frame dan **sama** di tiga titik. Angkanya membesar ke akhir = video lari.
- [ ] Lead-in hening, tidak ada suara bocor antar scene.
- [ ] Loudness −19…−13 LUFS (target −16), tidak clipping.
- [ ] Buka `out/preview.mp4` atau `serve` dan buat lembar bingkai tiap 2 detik dari MP4 (`ffmpeg -i video.mp4 -vf "fps=1/2,scale=480:-1,tile=6x6" -frames:v 1 lembar.png`) lalu lihat: tidak ada layar kosong, subtitle tidak bersisa satu kata; pastikan kata yang diucapkan = elemen yang muncul.

## C2. Tonton sebagai orang lain (sebelum mengirim)
Lupakan alasan di balik tiap pilihan; nilai hanya yang terlihat di bingkai MP4, bandingkan dengan permintaan user. Tiap temuan ditulis dengan detiknya ("0:14 judul mepet daftar"), lalu diperbaiki. Yang tidak bisa dinilai (mis. pelafalan) ditulis "belum diperiksa", bukan "lolos".
- [ ] Penonton tahu topiknya dalam 5 detik pertama? Ajakannya jelas di akhir?
- [ ] Semua yang diminta user ada; tidak ada klaim yang tidak ia sebut.
- [ ] Dua scene bersebelahan tidak mengatakan hal yang sama.

## D. Laporan ke user
Path file · durasi · jumlah scene · provider+suara · hasil VERIFIKASI (angka) · kompromi/peringatan · cara revisi (ubah narasi/teks di `storyboard.json`, jalankan `render` lagi; TTS yang tidak berubah di-cache).
