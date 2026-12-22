# Pelajaran dari tiga skill video/gambar

Ketiganya berlisensi MIT. Yang diambil adalah **ide dan prinsip**; kode di skill ini ditulis sendiri.

| Sumber | Hak cipta |
|---|---|
| github.com/CK42BB/vox-explainer-skill | © 2026 Kingsley |
| github.com/cloveric/claude-drawing-skill | © 2026 cloveric |
| github.com/bangtutorial/bang-motion | © 2026 Bang Tutorial |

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
