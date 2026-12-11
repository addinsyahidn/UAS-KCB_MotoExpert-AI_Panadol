# Ringkasan Evaluasi: Sistem Pakar Diagnosis Awal Sepeda Motor

Dihasilkan dari `python evaluasi.py` pada basis pengetahuan `data/basis_pengetahuan.json` (36 aturan, 22 diagnosis). Basis pengetahuan dan logika inferensi **tidak diubah** selama evaluasi.

Setiap kelompok data di bawah dilaporkan terpisah karena artinya berbeda. **Angka antar kelompok tidak boleh dijumlahkan menjadi satu "akurasi".**

## 1. Data yang dipakai

| Kelompok | Berkas | n | Asal kunci jawaban |
|---|---|---|---|
| Kasus nyata | `data/kasus_nyata.json` | 13 | Diagnosis bengkel/mekanik dari respons Google Form |
| Kasus nyata tambahan (di luar metrik) | `data/kasus_nyata.json` (KU06) | 1 | Kasus lama yang dinyatakan terverifikasi oleh tim |
| Verifikasi aturan | `data/skenario_uji.json` | 16 | Disusun dari jalur aturan (skenario buatan) |
| Keterbatasan | `data/skenario_uji.json` | 10 | Penalaran servis umum (skenario buatan) |
| Kasus lama, asal tidak terverifikasi | `data/skenario_uji.json` | 11 | Dari `kasus_uji.json` lama |
| Model M99 (di luar cakupan) | `data/kasus_m99.json` | 3 | Diagnosis bengkel dari form |

Pemilahan 20 respons form: 13 valid dalam cakupan; 2 tidak valid (baris 4 dan 5: gejala/diagnosis mustahil untuk modelnya); 2 tanpa diagnosis bengkel (baris 6 dan 20); 3 model M99 (baris 11, 16, 18). Baris yang dikeluarkan tetap ada di CSV dan alasannya dicatat di `kasus_nyata.json`.

## 2. Hasil

### 2.1 Kasus nyata (n = 13)

| Metrik | Hasil |
|---|---|
| Minimal satu diagnosis bengkel terdeteksi | **7/13 (54%)** |
| Semua diagnosis bengkel terdeteksi | **5/13 (38%)** |
| Kasus dengan diagnosis berlebih (di luar kunci) | 0/13 |

Satu kasus setara 7,7 poin persen. KU06 (Aerox, kode error 12) cocok (D07), tetapi dilaporkan terpisah dan tidak masuk angka di atas.

**Per model**

| Model | n | Min. 1 cocok | Semua cocok |
|---|---|---|---|
| M01 Honda BeAT | 3 | 2/3 | 1/3 |
| M02 Honda Vario | 3 | 1/3 | 1/3 |
| M03 Honda Scoopy | 2 | 2/2 | 1/2 |
| M04 Yamaha NMAX | 2 | 1/2 | 1/2 |
| M05 Honda PCX | 1 | 0/1 | 0/1 |
| M06 Yamaha Aerox | 1 | 0/1 | 0/1 |
| M07 Yamaha Mio/Gear/Fazzio | 0 | – | – |
| M08 Honda Supra X/Revo | 1 | 1/1 | 1/1 |

**Per diagnosis** (n = berapa kali muncul sebagai kunci bengkel)

| Diagnosis | n | Terdeteksi |
|---|---|---|
| D04 Aki lemah/soak | 3 | 2/3 |
| D09 Busi/filter udara | 3 | 1/3 |
| D13 Minyak rem | 1 | 1/1 |
| D14 Kampas rem habis | 4 | 1/4 |
| D17 Kopling CVT kotor | 2 | 1/2 |
| D18 V-belt/roller aus | 4 | 1/4 |
| D19 Rantai kendur | 1 | 1/1 |

Kasus nyata hanya mencakup 7 dari 22 diagnosis (8 jika KU06 dihitung). Sel dengan n = 1 tidak dapat ditafsirkan sebagai tingkat keberhasilan.

**Kasus yang tidak semua diagnosisnya terdeteksi**

| Kasus | Model | Gejala | Kunci | Keluaran | Penyebab |
|---|---|---|---|---|---|
| KN02 | M02 | G06 G11 G12 | D04 | – | D04 butuh F01 dan G23; responden hanya melaporkan starter lemah (G06) tanpa G01/G23 |
| KN03 | M01 | G01 G02 G12 G17 G23 G27 G30 | D04 D14 D18 | D04 | D14 butuh G19 (bunyi gesekan); D18 butuh G26 (bunyi/selip CVT). Kunci memuat diagnosis yang gejalanya tidak dilaporkan |
| KN12 | M04 | G11 | D09 D17 | – | Gejala tunggal; D09 butuh G12+G14, D17 butuh G25 (tidak ada gejala CVT yang dilaporkan) |
| KN13 | M06 | G17 | D14 | – | Gejala tunggal; D14 butuh G17+G19 |
| KN14 | M03 | G25 G26 | D17 D18 | D17 | D18 butuh G27 (>20.000 km) |
| KN15 | M05 | G17 | D14 | – | Gejala tunggal; D14 butuh G17+G19 |
| KN19 | M01 | G26 | D18 | – | D18 butuh G27; jarak tempuh 10.000 km |
| KN21 | M02 | G01 G14 | D09 | – | D09 butuh F02 (G11+G12 atau G07+G08) |

Penyebab dominan: (1) aturan membutuhkan **pasangan gejala**, sementara responden sering hanya melaporkan satu (KN02, KN12, KN13, KN15, KN21); (2) **D18 mensyaratkan G27 (>20.000 km)** (KN14, KN19); (3) kunci bengkel memuat diagnosis yang gejala pendukungnya tidak diisi responden (KN03, KN12).

### 2.2 Verifikasi implementasi aturan (skenario buatan, n = 16)

**Verifikasi implementasi aturan: 16 dari 16 lolos** (keluaran sama persis dengan diagnosis yang diharapkan, tanpa diagnosis tambahan).

Skenario ini disusun langsung dari jalur aturan, jadi hasilnya hanya menunjukkan bahwa aturan D01, D02, D03, D05, D06, D07, D08, D10, D11, D12, D15, D16, D17, D20, D21, dan D22 **terimplementasi sesuai rancangan**. Ini **bukan** ukuran akurasi diagnosis. Model yang dipakai: M01 (1), M03 (1), M04 (1), M05 (3), M06 (4), M07 (4), M08 (2). Dengan ini setiap diagnosis sudah diuji setidaknya sekali: 7 oleh kasus nyata, dan sisanya hanya oleh verifikasi aturan.

### 2.3 Skenario keterbatasan (buatan, n = 10)

Kunci skenario ini berasal dari penalaran servis umum, bukan dari keluaran aplikasi dan bukan kutipan manual. Skenario ini memang diharapkan sebagian gagal.

| Kelemahan yang diuji | n | Min. 1 cocok | Semua cocok | Diagnosis berlebih |
|---|---|---|---|---|
| Gejala tunggal | 3 | 0/3 | 0/3 | 0/3 |
| Overheat tanpa indikator suhu (G30) | 2 | 0/2 | 0/2 | 0/2 |
| V-belt aus di bawah 20.000 km | 2 | 1/2 | 0/2 | 0/2 |
| Model M99 | 1 | 1/1 | 1/1 | 0/1 |
| Campuran lintas kategori | 2 | 2/2 | 2/2 | 1/2 |

Temuan:
- Ketiga kelemahan yang diduga **terkonfirmasi**: gejala tunggal, overheat tanpa G30, dan V-belt di bawah 20.000 km tidak menghasilkan diagnosis yang diharapkan (0 dari 7 semua cocok).
- Pada 5 skenario yang gagal, **dugaan parsial** aplikasi (kecocokan 50–67%) sudah menyebut diagnosis yang diharapkan (KT-01, KT-03, KT-04, KT-05, KT-07). Dugaan parsial tidak dihitung sebagai benar, tetapi ini relevan untuk saran pengembangan.
- Gejala lintas kategori dapat ditangani: tiga masalah sekaligus (KT-09) terdeteksi semua. Namun KT-10 menunjukkan **diagnosis berlebih**: aki lemah yang membuat smart key tidak merespons juga memicu D02 (baterai remote).
- Motor M99 dengan gejala umum (KT-08) tetap terdiagnosis, karena mesin inferensi tidak menolak model yang tidak dikenal.

### 2.4 Kasus lama dari `kasus_uji.json` (asal tidak terverifikasi, n = 11)

11/11 sama persis dengan kunci. Asal kasus-kasus ini tidak jelas dan gejalanya tampak disusun mengikuti aturan, jadi **angka ini tidak boleh dipakai sebagai akurasi**. Kasus lama ini dicantumkan hanya untuk kelengkapan.

### 2.5 Model M99 (di luar cakupan, n = 3)

| Kasus | Gejala | Kunci | Keluaran | Keterangan |
|---|---|---|---|---|
| M99-11 | G17 G19 | D14 | D14 | Cocok |
| M99-16 | G06 G14 G17 G19 G31 | D21 | D14 | Overheat tidak terdeteksi karena tanpa G30; D14 muncul dari gejala rem |
| M99-18 | G23 G31 G32 | D04 D22 | – | D22 butuh G30; D04 butuh F01 |

## 3. Keterbatasan (siap tempel)

> Evaluasi sistem ini memiliki beberapa keterbatasan. Pertama, sampel kasus nyata sangat kecil: dari 20 respons Google Form, hanya 13 kasus yang valid dan berada dalam cakupan 8 model, sehingga satu kasus menggeser hasil sekitar 7–8 poin persen. Asal pengisi form juga tidak dapat diverifikasi, sebagian respons masuk dalam waktu berdekatan, dan diagnosis bengkel diisi berdasarkan ingatan responden, sehingga ada risiko bias ingatan maupun gejala yang tidak dilaporkan lengkap. Kedua, kasus nyata hanya mencakup 7 dari 22 diagnosis (D04, D09, D13, D14, D17, D18, D19). Diagnosis lainnya hanya diuji melalui skenario buatan yang memverifikasi bahwa aturan terimplementasi sesuai rancangan (16 dari 16 lolos), bukan mengukur ketepatan diagnosis di lapangan. Model Yamaha Mio M3/Gear 125/Fazzio tidak memiliki kasus nyata yang valid, sedangkan PCX 160, Aerox 155, dan Supra X 125 masing-masing hanya memiliki satu kasus. Ketiga, beberapa model menggabungkan varian dalam satu entri (misalnya Vario 125/150/160 dan Mio M3/Gear 125/Fazzio), padahal fitur seperti radiator, smart key, atau ABS belum tentu ada di semua varian, sementara pertanyaan gejala disaring berdasarkan fitur tersebut. Keempat, sistem berbasis aturan ini memiliki kelemahan struktural yang terkonfirmasi pada kasus nyata maupun skenario uji: sebagian besar diagnosis membutuhkan pasangan gejala sehingga laporan satu gejala tidak menghasilkan diagnosis, diagnosis V-belt aus mensyaratkan jarak tempuh di atas 20.000 km, dan overheat hanya dapat didiagnosis jika lampu indikator suhu dilaporkan menyala. Kelima, cakupan sistem terbatas pada 22 diagnosis dan 32 gejala, tanpa data sensor, dan hasilnya hanya berupa diagnosis awal yang tidak menggantikan pemeriksaan mekanik. Hasil ini juga tidak dapat dibandingkan langsung dengan penelitian sejenis (misalnya penelitian dari ITG yang melaporkan akurasi 95% pada 26 data uji, serta penelitian dari Nusa Mandiri dan Unpam), karena jumlah data, cakupan diagnosis, dan cara pengujiannya berbeda.

## 4. Saran pengembangan

Saran berikut **belum diterapkan**. Jika aturan diubah, evaluasi ulang harus memakai kasus baru, bukan 13 kasus yang sama, agar hasilnya tidak sirkular.

1. **Bobot atau tingkat keyakinan untuk gejala tunggal.** Ganti logika "semua syarat harus terpenuhi" dengan certainty factor atau skor kecocokan, sehingga satu gejala yang khas (mis. G19 bunyi gesekan besi untuk kampas rem, G16 asap putih berbau oli) tetap menghasilkan dugaan dengan keyakinan lebih rendah. Mekanisme dugaan parsial yang sudah ada bisa menjadi dasarnya: pada 5 skenario keterbatasan dan pada KN19, dugaan parsial sudah menyebut jawaban yang benar.
2. **Pertanyaan lanjutan setelah gejala tunggal.** Jika hanya satu syarat terpenuhi, sistem menanyakan gejala pasangannya (pola backward chaining yang sudah ada di `MesinInferensi`) sebelum menyimpulkan.
3. **Ambang jarak tempuh V-belt.** Jadikan G27 penambah keyakinan, bukan syarat wajib D18, atau turunkan ambangnya dengan alasan yang terdokumentasi. Angka 20.000–24.000 km di basis pengetahuan belum punya rujukan halaman manual.
4. **Jalur overheat tanpa indikator suhu.** Tambahkan jalur F07 dari G31 atau G32 (mis. G31+G32 → F07), sehingga mesin panas dengan coolant kurang tetap terdeteksi walaupun lampu indikator tidak dilaporkan.
5. **Penanganan diagnosis berlebih.** Jika gejala aki lemah (F01 + G23) terpenuhi, D02 (baterai remote smart key) sebaiknya diberi prioritas lebih rendah atau disertai catatan, karena aki lemah juga dapat membuat sistem smart key tidak merespons. Hubungan ini masih penalaran umum dan belum terverifikasi.
6. **Validasi fitur model di mesin inferensi.** Saat ini `forward_chaining` menerima gejala yang tidak berlaku untuk modelnya (mis. G30 pada BeAT di KN03). Penyaringan sebaiknya juga dilakukan di mesin inferensi, tidak hanya di daftar pertanyaan UI.
7. **Pengumpulan data lanjutan.** Tambah kasus nyata untuk M05, M06, M07, M08 dan diagnosis yang belum tercakup, idealnya dicatat langsung oleh mekanik saat servis agar gejala dan diagnosis lengkap.

## 5. Catatan untuk tim (perlu diputuskan, belum diubah)

- `metadata.mekanisme_inferensi` menyebut Forward dan Backward Chaining. **Keduanya memang terimplementasi** (`MesinInferensi.backward_chaining`, menu CLI nomor 2, endpoint `/api/backward`), jadi klaim ini benar.
- `metadata.sumber_pengetahuan` menyebut Buku Pedoman Reparasi / Service Manual dan "validasi pengetahuan praktis mekanik bengkel". Berkas manual tidak dipegang dan tidak ada wawancara mekanik. **Usul: hapus atau ubah redaksinya kecuali ada bukti.**
- `referensi_manual` per diagnosis (nama bab) dan angka teknis (busi 8.000 km, V-belt 20.000–24.000 km, tegangan aki 12,0 V, dsb.) belum punya rujukan halaman. Di laporan, tulis **"belum terverifikasi"**.
- `data/kasus_uji.json` masih melabeli KU01–KU10 sebagai `"kasus_nyata"`, dan label ini ikut tampil di halaman evaluasi web dan `--evaluasi` CLI, yang memakai kecocokan himpunan persis. Berkas ini sengaja tidak diubah agar aplikasi tetap berjalan. Sebaiknya angka dari halaman itu **tidak** dikutip sebagai akurasi.
- `supabase/schema.sql` memberi policy tulis publik pada tabel `model_motor` (siapa pun yang memegang anon key bisa mengubah atau menghapus). Ini wajar untuk demo, tetapi perlu disadari.
