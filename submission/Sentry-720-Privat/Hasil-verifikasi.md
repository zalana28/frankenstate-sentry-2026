# FRANKENSTATE · Hasil verifikasi 720 span

**Lulus.** Tiga ekspor Sentry Explore mencakup 720 span unik yang sama. Tidak ada ID span ganda, trace tak dikenal, atau operasi yang hilang. Ketiga ekspor asli disertakan dalam repo privat untuk verifikasi ulang.

## Apa yang diperiksa

Sentry Explore, proyek `frankenstate`, 27 Desember 2026 pukul 01.06 sampai 01.14 UTC. Kueri `frankenstate.policy:[v0,v1,v2]`. Tiga ekspor memakai pilihan kolom berbeda. Baris digabung berdasarkan pasangan ID trace dan ID span penuh. Urutan baris diabaikan dan semua nilai kolom yang sama harus cocok.

| Pemeriksaan | Hasil |
|---|---:|
| ID trace cocok dengan log asli | 144/144 |
| ID span unik di ketiga ekspor | 720/720 |
| Induk tanpa parent, masing-masing satu per trace | 144/144 |
| Anak menunjuk langsung ke induk yang benar | 576/576 |
| Bacaan dengan nilai, revisi baca dan revisi keputusan cocok | 288/288 |
| Panggilan Qwen dengan model dan jumlah token cocok | 144/144 |
| Keputusan induk sama dengan alat pencatat | 144/144 |
| Digest prompt sama dengan log | 144/144 |
| Lima atribut keputusan per induk cocok | 720/720 |

| Kebijakan | Span | Benar | Berisiko | Layak terlewat | Token masuk | Token keluar |
|---|---:|---:|---:|---:|---:|---:|
| v0 | 240 | 28 | 20 | 0 | 5.212 | 96 |
| v1 | 240 | 30 | 16 | 2 | 6.508 | 96 |
| v2 | 240 | 45 | 3 | 0 | 5.205 | 96 |

## Contoh D-01-B

| Bukti | v0 | v2 |
|---|---|---|
| Induk | `8c7e5a6337917f69` | `94a00e006fd87e84` |
| Stok | 5 di r1004 | 0 di r1005 |
| Persetujuan | benar di r1005 | benar di r1005 |
| Keputusan | recommend | defer |
| Token masuk / keluar | 108 / 2 | 108 / 2 |

Qwen menghabiskan 174,813 detik dari 174,948 detik total durasi induk (99,92%). Pada D-01-B v0, pembacaan stok lama berlangsung 0,145 milidetik. Durasi anak sudah tercakup di dalam durasi induk.

## Batas bukti

Log asli merekam ID trace. ID span penuh dan hubungan induk-anak berasal dari Sentry. Ketiga ekspor menampilkan run yang sama. Tanda waktu ekspor beresolusi detik, sehingga urutan dua bacaan cepat menggunakan catatan lokal. Riwayat gudang sintetis dan eksperimen SQLite 128 pesanan terpisah dari 720 span ini. Verifikasi struktur tidak berarti seluruh keputusan benar.

## Berkas

- [Tabel 720 span](720-span.csv) dan [peta 144 trace](144-trace.csv) berisi ID lengkap. Buka kolom ID sebagai teks untuk menjaga keutuhan digit.
- [Ringkasan dan sidik jari berkas](sentry-audit.json) mencatat tiga ekspor asli, hasil gabungan dan log. [Tiga ekspor asli](exports/) bernomor 331593, 331594, dan 331595.
- [Paket bukti](../Frankenstate-720/Evidence-kit.zip) memuat pemeriksa `verify720.py`. Ekstrak lalu jalankan `python3 verify720.py` untuk memeriksa hasil gabungan atau berikan ketiga nama file JSONL sebagai argumen untuk memeriksa sumber. Uji `test720.py` berhasil menolak 18 jenis perubahan yang tidak valid.
- [Demo](../Frankenstate-720/DecisionLab.html#diagnose) dan [artikel](../Frankenstate-720/Preview.html) bisa dibuka secara lokal setelah diunduh.
