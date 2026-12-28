# FRANKENSTATE dan 100 pembanding

**Catatan privat · 28 Desember 2026 · versi 560ac39**

[Unduh artikel dan demo privat](../Frankenstate-Sentinel-Privat.zip?raw=1) · [Matriks 100 peserta](Frankenstate-100-Pembanding.csv)

Ekstrak ZIP lalu buka `Preview.html` untuk artikel atau `Recovery.html` dan pilih **Timing** untuk membandingkan S-036 dengan S-048.

## Kesimpulan

**Layak bersaing, belum ada dasar untuk menjamin tiga besar.** Delapan proyek memperoleh nilai tertinggi yang sama di dokumen pembanding. Empat di antaranya belum ada di CSV 101 kandidat terdahulu. Nilai tersebut berasal dari dokumen pengguna. DEV belum memberikan hasil penjurian dalam sumber yang ditinjau.

Saya akan membuka demo dengan satu keputusan yang bisa diuji dalam beberapa detik. Stok 0 dan izin aktif berasal dari dua revisi. Ketika model melihat stok terbaru, tiga unit sudah tersedia. Dengan biaya yang sama pada dua uji utama, sistem mempertahankan delapan dari delapan keputusan layak dan menahan 12 usulan berbahaya. Perubahan ini juga diuji pada kasus kursi dan keanggotaan.

## Tiga kriteria resmi

[DEV menjelaskan kriteria dan ketentuan lomba](https://dev.to/challenges/sentry-2026-12-02). Perbandingan ini tidak mengasumsikan bobot skor.

| Kriteria | Bukti di versi saat ini | Batas yang perlu jelas |
| --- | --- | --- |
| Kegunaan Sentry Agent Tracing | Ekspor menunjukkan kapan dua pembacaan terlambat. Pemeriksaan menemukan selisih 14 span, menguji pengiriman sebelum agen selesai, lalu mencocokkan setiap ID beserta induknya. | Angka penolakan Sentry bersifat agregat. Keadaan saat transaksi berasal dari SQLite. |
| Kejelasan penjelasan | Pilih **Timing** untuk membandingkan masukan, keluaran, ID alat, dan ID panggilan Qwen. Buka **Inspector** untuk pembacaan ulang dan **Delivery** untuk bukti pengiriman. | Artikel panjang. Jalur paling singkat menuju bukti terbaru adalah tautan perbandingan di bagian pembuka. |
| Orisinalitas dan kreativitas | Dua fakta bisa benar saat dibaca tetapi tidak pernah berlaku bersamaan. Sistem memeriksa bukti yang bisa mengubah keputusan sebelum model, lalu memeriksa ulang ketika menulis. | Pesaing juga memeriksa versi. Pembeda terkuat ialah menunjukkan dua jenis kegagalan dan pemulihannya dalam satu contoh yang bisa diulang. |

## Delapan proyek dengan nilai 29/30 di PDF

Angka peserta lain di bawah berasal dari laporan penulis. Setiap proyek mengukur tugas berbeda.

| Proyek | Kekuatan yang dilaporkan | Arti bagi FRANKENSTATE |
| --- | --- | --- |
| [Trace Resurrection](https://dev.to/ridwannurudeen/i-killed-my-ai-agent-and-revived-it-from-its-sentry-trace-one-step-was-missing-and-a-28-lamp-now-1h64) | Menghentikan agen secara paksa pada 39 percobaan dan mendeteksi aksi yang terlewat di trace. | Perlihatkan ID yang hilang beserta catatan independen. Jangan menganggap HTTP 200 sebagai bukti indeks. |
| [Elsewhere](https://dev.to/kelashik/eight-agents-had-drafts-in-7-seconds-my-code-kept-the-family-waiting-sentry-challenge-aii) | Menelusuri langkah serah terima yang hilang meskipun operasi selesai. Dampak buruk turun dari 9/13 ke 1/12 pada kelompok terkait. | Mulai dari konsekuensi manusiawi seperti pesanan yang semestinya diproses tetapi ditunda. |
| [AgentSan](https://dev.to/hassan_shah_733ea1eb37c88/nothing-went-wrong-in-50-runs-my-sentry-traces-predicted-how-it-would-2d5c) | Menemukan 86 dari 87 urutan berbahaya. Ada pengujian tambahan pada tim dan model berbeda. | Mereka lebih kuat dalam validasi lintas konteks. Empat kontrol lokal kita hanya menguji dua kasus. |
| [Deadpan](https://dev.to/rayyer/i-rebuilt-24-silent-bugs-from-your-posts-sentry-turned-red-for-2-of-them-1pnn) | Diagnosis tepat naik dari 33 ke 61 pada 72 percobaan setelah bukti trace diperbaiki. | Tunjukkan bagaimana Inspector menandai bukti yang hilang. Kita belum mengukur ketepatan diagnosis lintas aplikasi. |
| [Pemeriksa penarikan produk](https://dev.to/kyisaiah47/my-agent-said-a-recalled-steamer-wasnt-recalled-199-of-its-searches-said-ok-and-found-nothing-52kg) | Menunjukkan 199 dari 310 pencarian berstatus berhasil tetapi kosong. Mengevaluasi perubahan pada produk baru. | Bedakan alat yang berhasil dari keputusan yang benar. Pengujian independen atas kebijakan terbaru masih menjadi celah. |
| [BlameShift](https://dev.to/karmanyaiyer/blameshift-forensic-debugging-of-a-git-bisect-mcp-agent-with-sentry-agent-tracing-and-catching-an-1np7) | Mencapai 24/24 hasil terbukti pada versi ketiga dan memangkas total token 75,8% dibanding versi kedua. | Angka sempurna saja kurang membedakan. Kita mempertahankan biaya kedua uji dan memeriksa 22 hasil lain satu per satu. |
| [Did It Look?](https://dev.to/josegas/my-smart-home-swore-it-checked-the-front-door-so-i-asked-the-trace-p9g) | Pemeriksaan ulang menurunkan kesalahan dari 443/1.350 ke 0/1.350 di set utama dan dari 27/36 ke 0/36 pada TV fisik. | Pembanding paling dekat untuk data basi. Kasus kita memperlihatkan dua fakta berbeda dan pemeriksaan pada batas transaksi. |
| [House-sitter](https://dev.to/austin_claxton/my-agent-reported-a-missing-dog-the-dog-had-lost-a-race-with-a-squirrel-5g1i) | Mengukur pekerjaan yang terlaksana dari 8,65 ke 11,4 per 12, disertai pengulangan dan analisis ketidakpastian. | Tunjukkan 8/8 yang lolos berdampingan dengan nol rekomendasi berbahaya. Sampel kita lebih sempit. |

## Empat pembanding yang mudah terlewat

- [Izin saat pengiriman](https://dev.to/kenielzep97/the-permission-was-true-when-my-ai-agent-checked-it-wasnt-when-the-email-landed-2k6b) juga menguji izin yang berubah di sela validasi dan tindakan. Transaksi FRANKENSTATE berhenti pada tanda terima lokal.
- [Audit 1.700 span](https://dev.to/samuel_oduntan/my-ai-agent-mistook-copied-lab-readings-for-evidence-sentry-showed-why-3amb) melaporkan pencocokan ekspor untuk 244 trace. Kekuatan kita ada pada penjelasan penyebab data hilang dan pengujian ulang yang dapat diaudit.
- [TraceGuard](https://dev.to/mengistu_bethlehem_0d4674/my-qa-agent-made-45-unsafe-release-approvals-sentry-showed-why-3cin) melaporkan 45/75 persetujuan berbahaya turun ke 0/75 dan persetujuan layak naik dari 24/39 ke 39/39. Ini pembanding langsung terhadap pemeriksaan versi dan kegunaan.
- [Pertukaran urutan pekerjaan CI](https://dev.to/georgebellfoundry/i-swapped-two-ci-jobs-all-four-agent-decisions-flipped-accuracy-stayed-at-50-1e72) memperlihatkan bahwa skor agregat dapat tetap sama ketika keputusan individu berubah. Perbandingan kita mengunci 22 prompt dan keputusan yang tidak berubah.

## Batas hasil 24/24

| Pemeriksaan | Hasil |
| --- | --- |
| Sebelum dan sesudah | 22/24 → 24/24, kasus layak 6/8 → 8/8, keputusan akhir berbahaya 0 → 0 |
| Model saja pada uji terbaru | 12/24 benar, 12 usulan berbahaya. Verifikasi menahan delapan dan pemeriksaan transaksi menahan empat lainnya. |
| Anggaran per uji utama | 24 panggilan model, 2.616 token masukan, 48 token keluaran, 14 penyegaran satu kolom, enam pembacaan ulang dua kolom saat mencoba lagi, 30 transaksi. |
| Data Sentry uji terbaru | 218 span, 194 relasi anak, 24 log, 17 widget yang dicocokkan. Semua 24 kasus cocok dengan catatan lokal. |
| Kontrol terpisah | Empat panggilan lokal tambahan, 444 token, tidak masuk skor atau dikirim ke Sentry. Dua urutan memberi hasil yang sama di kedua kasus. Delapan variasi keadaan setelah pembacaan memakai ulang jawaban yang sama dan seluruhnya ditunda. |

Dua belas skenario yang sama diuji pada dua domain. Perbaikan dirancang sesudah melihat kegagalan. Uji lama 48 pesanan dan pengujian SQLite 128 pesanan merupakan kelompok berbeda. Keduanya tidak menambah penyebut hasil ini.

## Cara membaca matriks

PDF 39 halaman memuat 100 ID dan 100 penulis unik. Nomor baris mengikuti urutan PDF termasuk skor seri. Ada 69 ID yang sama dengan CSV 101 kandidat sebelumnya dan 31 ID di luarnya, termasuk 14 dari 26 teratas. Perubahan daftar tidak menunjukkan waktu pengiriman.

Identitas dan tautan 100 artikel dicocokkan dengan 55 respons API DEV yang diambil pada pemeriksaan ini, satu halaman DEV, serta 44 arsip DEV lokal. Profil dan pelajaran masing-masing peserta mengikuti PDF. Kolom pembanding mengelompokkan pelajaran ke dalam sembilan fokus, dengan ulasan khusus untuk delapan teratas dan empat pembanding lintas peringkat. Kolom istilah bersifat pencarian kata, sehingga istilah yang absen tidak membuktikan fitur tersebut tidak ada. Kode dan eksperimen peserta lain tidak dijalankan ulang.

Semua bahan di sini untuk peninjauan privat. Tidak ada unggahan ke DEV.
