# Acuan layout laporan

Layout diadaptasi dari laporan milik Ahmad Ibrahim: `Hands-On-4-IF4041_13523089.docx` dan hasil PDF-nya. Ini bukan klaim bahwa ada satu template resmi untuk seluruh laporan ITB. File acuan pribadi tidak disalin ke repository.

## Properti yang diperiksa pada file asli

- Kertas A4, margin atas/bawah/kiri/kanan 2,54 cm.
- Cover rata tengah, Times New Roman 14 pt, bold; subtitle bold italic.
- Font PDF acuan sebenarnya menggunakan Liberation Serif sebagai substitusi Times New Roman oleh LibreOffice. Font yang sama disertakan dengan lisensi SIL OFL agar bentuk huruf dan rendering dapat direproduksi.
- Logo ITB diambil dari aset gambar asli dalam DOCX, bukan digambar ulang atau dihasilkan AI.
- Posisi logo dalam koordinat PDF, titik dari kiri atas: `(217.5, 249.9508, 378.0, 410.4508)`. Ukuran 160,5 × 160,5 pt. Posisi dan ukuran tersebut sama pada PDF baru.
- Baseline judul: 84,5008 pt dari atas; subtitle 121,5008 dan 140,0008 pt.
- Baseline OLEH: 528,5007 pt; Ahmad Ibrahim 547,0007 pt; NIM 565,5007 pt. Carlo dan NIM ditambahkan di bawahnya, bukan menggeser logo atau institusi.
- Baseline nama mata kuliah 695,0007 pt; sekolah 713,5007 pt; institusi 732,0008 pt; tahun 750,5008 pt.
- Teks isi pada tabel laporan acuan: Times New Roman 12 pt; heading 14 pt bold. Laporan bus memakai font serif ekuivalen, teks isi 12 pt, heading 14 pt, dan tabel grid hitam-putih.

## Adaptasi untuk tugas ini

Judul dan nama mata kuliah disesuaikan; dua anggota dicantumkan. Kode mata kuliah tidak ditebak. Garis dekoratif, warna judul, dan cover tabel nama dari versi sebelumnya dihapus. Daftar isi dan lampiran dipertahankan karena diperlukan pada laporan tugas besar; nomor halaman tengah merupakan tambahan untuk navigasi, bukan properti cover acuan. Kode tetap monospaced agar source terbaca dan tidak terdistorsi.

## Perbaikan kerapian yang diterapkan

- Skala huruf disatukan: isi 12 pt, sel tabel dan catatan 11 pt, kode monospace 8,5 pt, nomor halaman 10 pt, judul 14 pt. Sebelumnya bercampur 7,5/9/10/11/12 pt.
- Teks isi rata kiri mengikuti dokumen acuan, bukan rata kanan-kiri yang membuat jarak antarkata melebar.
- Daftar isi memakai titik pengarah (dot leader).
- Nomor baris pada lampiran ikut diperhitungkan saat membungkus baris, sehingga tidak ada lagi 19 baris kode yang melewati margin kanan.
- Blok SHA-256 diikat menyatu dengan judulnya agar tidak ada halaman berisi satu baris saja.

## Verifikasi

Cover lama dan baru dibandingkan berdampingan. Logo diperiksa secara programatis memiliki rectangle identik; baseline teks cover mengikuti hasil ukur acuan. Deskripsi tetap satu halaman. Tabel hasil diambil dari output C yang tidak berubah. Source simulasi dan tes tidak diubah oleh revisi layout ini.
