# QA checklist (jalankan sebelum melapor selesai)

## A. Setelah `validate`/`audio`
- [ ] 0 error; peringatan "item tanpa cue" = **nol** (kecuali disengaja).
- [ ] Tabel durasi masuk akal: tiap scene 8–45 dtk; total ≈ target user (±10%).
- [ ] Sumber timing: `boundaries`/`synthetic` (akurat) atau `anchored` (baik). Jika `estimated` → cue berjarak ≥ 0,6 dtk.
- [ ] Peringatan "rawan salah baca oleh TTS" = nol (angka dieja, singkatan masuk `meta.pronounce`).
- [ ] Tidak ada peringatan cue terbalik / terlalu dekat akhir scene.

## A0. Gerbang keputusan
- [ ] Topik tanpa naskah: **3 konsep sudah ditawarkan** dan user memilih.
- [ ] **Format (portrait/landscape) sudah ditanyakan** dan `meta.format` sesuai jawaban; ritme & panjang teks sesuai format (portrait: scene pendek, hook 1–3 dtk).
- [ ] Identitas **dibaca dari proyek user** (`brand --from`) atau dari bahan user; ringkasan warna/font/logo sudah ditunjukkan ke user. Tidak ada warna karangan.
- [ ] Bila proyek punya dua tema: **dark/light sudah ditanyakan**; `meta.theme` sesuai jawaban.
- [ ] Subtitle sudah **ditanyakan** (tidak / per kata / per frasa); `meta.captions` & `captionStyle` sesuai jawaban (bukan tebakan).
- [ ] Efek suara & musik sesuai jawaban user.
- [ ] Harga/tanggal/syarat/nama/angka cocok dengan bahan user (tidak ada yang dikarang). Logo/nama bukan milik pihak lain.
- [ ] Peringatan `still` (layar diam > 3 dtk) dan `read` (kurang waktu baca) dari `lint` = nol, atau dipertahankan dengan alasan.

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
- [ ] Kontras: teks muted masih terbaca (tema terang: periksa khusus).

- [ ] Frame pertama layak jadi thumbnail: hook/judul terbaca, bukan layar kosong.
- [ ] `demo`: screenshot asli milik user; di tiap still titik ketuk berada di tombol yang benar; tidak ada data pribadi (nama, nomor, saldo asli) yang ikut terlihat.
- [ ] `clip`: isi potongan sudah **dilihat**; wajah/produk tidak terpotong dan tidak tertutup kotak teks; user berhak memakai rekamannya; transkrip `speech` berasal dari user, bukan karangan.
- [ ] `line`/`donut`: angka = data user; jumlah persen benar; `min` ≠ 0 disebutkan di layar.
- [ ] `marks`: mengenai kata yang tepat, ≤ 1 per scene (pasangan harga: 2), tidak di tiap scene.
- [ ] Gerak: transisi `auto` dipakai kecuali ada alasan; morph ≤ 2; `kinetic` tidak dipakai untuk penjelasan. (Di stills, item yang redup itu wajar: yang menyala = sedang dibahas.)

## C. Setelah `render` (laporan `VERIFIKASI`)
- [ ] Resolusi sesuai format (1920×1080 / 1080×1920), fps sesuai, jumlah frame = timeline.
- [ ] Durasi video = durasi audio (selisih < 1 frame).
- [ ] SYNC AUDIT lolos (deviasi onset ≤ 300 ms; praktisnya < 100 ms untuk `boundaries`).
- [ ] Lead-in hening, tidak ada suara bocor antar scene.
- [ ] Loudness −19…−13 LUFS (target −16), tidak clipping.
- [ ] Buka `out/preview.mp4` atau `serve` dan tonton ≥ 3 titik (awal, tengah, akhir) bila memungkinkan; pastikan kata yang diucapkan = elemen yang muncul.

## D. Laporan ke user
Path file (`.mp4` + `.srt`) · durasi · jumlah scene · provider+suara · hasil VERIFIKASI (angka) · kompromi/peringatan · cara revisi (ubah narasi/teks di `storyboard.json`, jalankan `render` lagi; TTS yang tidak berubah di-cache).
