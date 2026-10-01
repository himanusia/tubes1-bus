# Simulasi bus car-rental — Law 5e, Soal 2.38

Anggota kelompok:
- Ahmad Ibrahim — 13523089
- Carlo Angkisan — 13523091

Program ini menjalankan simulasi event-diskrit satu bus pada sistem car-rental
Gambar 2.72. Waktu internal adalah **jam**. Implementasi memakai SIMLIB
textbook yang ada di `vendor/`; berkas vendor tidak diubah.

## Build dan menjalankan

```sh
make                 # membangun bus dan tests
make test            # uji black-box deterministik
./bus                # horizon default 80 jam, seed textbook
./bus --hours 2 --seed 7
./bus --hours 2 --seed 7 --trace bus-events.csv
make asan            # ASan + UBSan, horizon 4 jam
```

Pilihan command line:

- `--hours H` — horizon positif dalam jam; default `80`.
- `--seed OFFSET` — offset integer yang ditambahkan ke seed textbook untuk
  stream 1--6 (dengan wrap modulo periode generator). `--seed 0` adalah run
  default yang reproducible.
- `--trace PATH` — menyimpan event CSV. `--trace -` menulis CSV ke stdout
  sebelum laporan teks.

Trace memiliki kolom `time,event,location,person_id,origin,destination,
occupancy,queue1,queue2,queue3`. Trace hanya observasi dan tidak mengubah
urutan pengambilan random number.

## Model dan asumsi

- Kapasitas bus 20 orang, kecepatan 30 mil/jam. Bus kosong berada di lokasi 3
  dan berangkat pada `t=0`, dengan rute berlawanan arah jarum jam
  `3 -> 1 -> 2 -> 3`. Jarak antar-leg berturut-turut adalah 4.5, 1, dan
  4.5 mil, sehingga waktu jalan total satu putaran adalah `10/30` jam.
- Setiap lokasi memiliki antrian FIFO tak terbatas. Kedatangan lokasi 1, 2,
  dan 3 adalah proses eksponensial independen dengan laju 14, 10, dan 24 per
  jam; stream SIMLIB-nya masing-masing 1, 2, dan 3.
- Penumpang dari lokasi 1 dan 2 selalu menuju lokasi 3. Penumpang dari lokasi
  3 menuju lokasi 1 dengan probabilitas 0.583 dan lokasi 2 selainnya, memakai
  `lcgrand(6)` untuk pemilihan tujuan.
- Pada setiap stop, penumpang tujuan stop yang sudah berada di bus diturunkan
  lebih dahulu menurut urutan boarding FIFO. Setiap unload memerlukan
  `uniform(16,24)` detik dari stream 4. Setelah itu, penumpang antrian
  dinaikkan satu per satu secara FIFO dengan `uniform(15,25)` detik dari
  stream 5.
- Dwell minimum adalah 5 menit sejak bus tiba. Jika service selesai sebelum
  deadline dan antrian kosong, bus tetap menunggu agar kedatangan baru sebelum
  deadline dapat langsung mulai boarding. Jika tepat pada deadline ada
  unload/load aktif, service tersebut diselesaikan dan boarding yang sudah
  mengantri diteruskan sampai bus penuh atau antrian kosong; bus lalu berangkat.
  Jika tidak ada service aktif saat deadline, bus berangkat.
- Penumpang dikeluarkan dari antrian pada **awal** boarding. Karena itu
  penumpang yang sedang boarding disimpan sebagai bucket eksplisit dan belum
  menambah occupancy. Penumpang yang sedang unloading tetap ada di list bus
  dan tetap dihitung dalam occupancy sampai unload selesai.
- Delay antrian adalah waktu kedatangan sampai awal boarding, dan hanya
  penumpang yang sempat mulai boarding yang masuk sampel delay. System time
  adalah waktu kedatangan sampai unload selesai.

## Statistik dan censoring

Semua time-average diintegralkan sampai tepat `H`, termasuk interval terakhir
antara event terakhir dan horizon. Tidak ada warm-up dan tidak ada draining.

- Queue: average dan maximum jumlah orang untuk masing-masing lokasi.
- Occupancy: average dan maximum orang di bus.
- Delay: average dan maximum dalam jam untuk setiap origin.
- Dwell: average, maximum, dan minimum dalam jam untuk setiap lokasi; hanya
  dwell yang selesai sebelum atau pada `H` yang masuk sampel.
- Loop: departure lokasi 3 sampai departure lokasi 3 berikutnya, termasuk
  departure awal pada `t=0` sebagai awal interval; hanya interval lengkap yang
  disampel.
- System time: average, maximum, dan minimum dalam jam untuk setiap origin;
  hanya passenger yang unload-nya selesai yang disampel.

Laporan juga mencetak `arrivals`, `boarding_started`, `boarded` (boarding
selesai), `completed` (unload selesai), inventory akhir, dan right-censored.
Invariant akhir yang dicek adalah:

```text
arrived = completed + queue + onbus + boarding_in_service
```

`onbus` sudah mencakup unload-in-progress. Penumpang yang masih di antrian,
di bus, atau sedang boarding adalah right-censored untuk system time.

Event dengan timestamp sama mengikuti aturan FIFO dari SIMLIB
`list_file(INCREASING, LIST_EVENT)`. Deadline dwell dijadwalkan saat bus tiba,
sebelum event service stop tersebut; event arrival dan completion lain
mengikuti urutan saat event itu dimasukkan. Event dengan waktu `> H` tidak
diproses.

## API SIMLIB yang digunakan

- `init_simlib`, `event_schedule`, dan `timing` mengelola event list.
- `list_file` dan `list_remove` mengelola FIFO lokasi 1--3, list boarding bus,
  dan list rotasi internal.
- `expon` membangkitkan interarrival, `uniform` membangkitkan service time,
  dan `lcgrand`/`lcgrandgt`/`lcgrandst` mengelola stream textbook.
- `sampst` dipakai untuk delay, dwell, loop, dan system time; `timest`/`filest`
  dipakai untuk occupancy dan panjang antrian time-weighted.

`tests.c` menjalankan executable sebagai black-box dan memeriksa byte-for-byte
determinism, horizon/seed offset, konservasi, batas kapasitas, batas dwell,
dan batas bawah loop. Target `make asan` sengaja memakai
`ASAN_OPTIONS=detect_leaks=0` karena leak detector Apple runtime pada mesin ini
tidak didukung; kode tetap membebaskan list SIMLIB secara eksplisit.
