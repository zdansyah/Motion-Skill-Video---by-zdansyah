# Pelajaran dari skill video/gambar lain

Yang diambil adalah **ide dan prinsip**; kode di skill ini ditulis sendiri.

| Sumber | Hak cipta | Lisensi |
|---|---|---|
| github.com/CK42BB/vox-explainer-skill | © 2026 Kingsley | MIT |
| github.com/cloveric/claude-drawing-skill | © 2026 cloveric | MIT |
| github.com/bangtutorial/bang-motion | © 2026 Bang Tutorial | MIT |
| github.com/Vincentwei1021/video-shotcraft | © 2026 Wei Yihao | Apache-2.0 |

Saudaranya, `video-talkcraft`, ikut dilihat, tetapi lisensinya non-komersial: **tidak ada kode, aset, atau teksnya yang dipakai**.

## Diambil
| Dari | Ide | Jadi apa di sini |
|---|---|---|
| Vox | Alur pembuka → penutup yang menjawab pembuka; satu gagasan per bagian; anggaran kata; kalimat untuk telinga | `storytelling.md` §2–4 |
| Vox | Bukti tampil di layar, kalimat kunci distabilo | layout `evidence`, `mark: "marker"` |
| Vox | Foto diam diberi gerak sangat pelan | zoom 5% pada `split` foto (teks tidak ikut bergerak) |
| Drawing | Garis yang menggambar dirinya, palet terbatas, ruang kosong | ikon besar & `visual.type: "draw"` |
| Drawing | Periksa gambar dengan mata, bukan hanya kode jalan | `stills --at`, kisi `grid` |
| Bang | Uji "apakah ini cuma slide?" | tes anti-slide + peringatan `validate` |
| Bang | Tiga kandidat konsep sebelum mulai; susunan tidak diulang antar video | `storytelling.md` §1 |
| Bang | Kamera mendekat ke elemen yang sedang diceritakan, lalu mundur; klik terasa | layout `demo` |
| Bang | Informasi baru = respons visual baru | fokus kartu mengikuti ucapan, `statement` bertahap |
| Bang | Transisi harus punya alasan | `wipe` babak baru, `push` pindah topik, `fade` lanjutan |
| Bang | Bidang warna solid sebagai penanda | `tone: "accent"` |
| Bang | Jangan mengarang fakta; yang disebut harus tampil | `source`, `storytelling.md` §5 & §7 |
| Shotcraft | Satu slot kata berganti di kalimat yang diam | layout `swap` (kata diikat ke ucapan, bukan ke ketukan) |
| Shotcraft | Mengetik lalu daftar menyaring dirinya; kecepatan orang sungguhan, ada jeda sebelum menyaring | layout `search` |
| Shotcraft | Banyak sumber tersambung ke satu titik | layout `hub` (dua arah) |
| Shotcraft | Info kunci harus "bernapas"; nama brand tertahan ≥ 1 dtk | jeda akhir otomatis berdasarkan waktu baca |
| Shotcraft | Daftar hal wajib dicocokkan dengan isi video | `meta.mustShow` |
| Shotcraft | Nilai keterbacaan di ukuran HP; garis penting jangan tipis | `stills --phone`, subtitle & garis penghubung dibesarkan |
| Shotcraft | Bunyi mengikuti aksi; bunyi beruntun berselang-seling dan mengecil | `sfx.py` |
| Shotcraft | Ukur geseran suara di file jadi, bukan percaya pada rencana | pemeriksaan suara di dalam MP4 |
| Shotcraft | Serahkan versi dengan dan tanpa musik | `.tanpa-musik.mp4` |
| Shotcraft | Pemeriksaan akhir oleh "mata baru", bukti per detik | `qa-checklist.md` §C2, `storytelling.md` §5b |

## Tidak diambil, dan alasannya
| Ide | Alasan |
|---|---|
| Gradasi, glow, butiran, tekstur kertas, blur, bayangan | user minta flat, bersih, tanpa gradasi |
| Subtitle menyala otomatis | user minta selalu ditanyakan dulu |
| Gambar/suara lewat API berbayar | skill harus jalan gratis di komputer sendiri |
| Teks miring, terpotong tepi, melayang bebas | sumber teks bertumpuk dan scene yang "beda sendiri" |
| Kamera menggeser seluruh layar termasuk teks | teks jadi sulit dibaca; kamera hanya bergerak di dalam bingkai gambar |
| Lukisan cat air/minyak/3D, kartun ber-rig, bridge After Effects | gaya khusus; skill ini harus netral untuk topik apa pun |
| Font wajib "berkarakter" | font ikut proyek user |
| Kamera 3D, halaman miring, orbit, layar melengkung | teks miring sulit dibaca; bertentangan dengan rapi & bersih |
| Neon, kaca, cahaya menyapu, partikel, glitch, layar bergetar, kilat putih | bukan flat/bersih |
| Gerakan mengikuti ketukan musik | di sini jamnya **suara narasi**; dua jam = risiko lari |
| Mengunduh efek suara Freesound | lisensi per file harus diurus; bunyi dibuat sendiri, bebas hak cipta |
| Render lewat Remotion, ekspor CapCut/JianYing, unggah otomatis | menambah lisensi/akun pihak ketiga; hasil MP4 bisa dibuka di editor mana pun |
