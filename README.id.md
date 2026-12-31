# MOO2 Save Editor

Editor save game untuk **Master of Orion II: Battle at Antares** (1996), dibuat dengan Python dan
Tkinter. Tidak ada yang perlu dipasang selain Python.

[Read in English](README.md)

![Tab Peta](docs/map-tab.png)

![Tab Sistem](docs/system-tab.png)

![Tab Rancangan](docs/design-tab.png)

## Yang bisa diedit

| Tab | Isi |
| --- | --- |
| Peta | Semua sistem dengan warna dan ukurannya, serta worm hole; tengkorak menandai monster, Guardian di Orion, atau kapal Antaran; tunjuk sebuah sistem untuk melihat namanya dan monster di sana, klik untuk mengeditnya |
| Pemain | Uang, freighter, progres riset, tarif pajak, sifat ras |
| Teknologi | Menambah teknologi |
| Leader | Experience, skill, perekrutan |
| Koloni | Penduduk dan pekerjaannya, bangunan (termasuk Capitol, Dimensional Portal, dan Soil Enrichment) |
| Planet | Tipe, ukuran, iklim, mineral, gravitasi, kekayaan khusus |
| Sistem | Nama, posisi, ukuran dan warna bintang, kekayaan khusus, Lost hero, worm hole, nebula, pengunjung; tambah planet (isinya diacak dengan peluang seperti di game), hapus, dan pindah planet |
| Rancangan | Rancangan kapal, lengkap dengan hitungan ruang dan biaya, serta saran rancangan sesuai teknologi |
| Kapal | Kru, shield, armor, computer, mesin, senjata dan modifikasinya, perangkat khusus, kerusakan |

Beberapa koloni, planet, atau kapal bisa diedit sekaligus.

## Kebutuhan

- Python dengan Tkinter. Penginstal standar dari [python.org](https://www.python.org/downloads/)
  sudah menyertakannya. Editor ini dibuat dan diuji dengan Python 3.14 di Windows 10; versi yang
  lebih lama dan sistem lain belum dicoba. Centang **Add python.exe to PATH** di penginstal, karena
  file `.bat` membutuhkannya.
- File save Master of Orion II versi **1.40b23** (versi GOG). Save dari versi lain belum diuji.

## Cara memakai

1. Unduh atau clone repositori ini.
2. Di Windows, klik dua kali `MOO2 Save Editor.bat`. Atau jalankan:

   ```
   python moo2_editor.py
   ```

3. Klik **Buka...** lalu pilih file `SAVE*.GAM` di folder game.
4. Edit, lalu klik **Simpan**. Semua perubahan ditampilkan dulu sebelum file ditulis.
5. Muat save itu di game.

Bahasa bisa diganti di kanan atas, dan pilihannya diingat. Jangan membuka save yang sama di game dan
di editor pada saat bersamaan.

## Keamanan

- Setiap kali menyimpan, salinan `.bak` dibuat dulu di sebelah file aslinya. Untuk membatalkan
  semuanya, hapus file hasil edit lalu kembalikan nama salinan itu.
- Hanya byte yang artinya sudah diketahui yang diubah. Kalau ada bagian lain yang ikut berubah, file
  tidak ditulis.
- Kalau game sudah menulis file itu lagi sejak dibuka, editor bertanya dulu sebelum menimpanya.

### Sudah diuji di game

Hasil edit ini sudah dimuat dan dimainkan di versi 1.40b23:

- data pemain (termasuk tarif pajak), teknologi, dan leader
- koloni dan bangunan, termasuk Artemis System Net dan Warp Interdictor
- planet, termasuk kekayaan khususnya, serta tambah, hapus, dan pindah planet
- data sistem, termasuk Lost hero dan Splinter colony
- kapal, kru sampai Ultra-Elite, modifikasi senjata, dan rancangan kapal

Artemis System Net dan Warp Interdictor hanya bisa diubah untuk pemain pertama di daftar. Leader dengan
lebih dari 5 skill belum diuji; leader bawaan game tidak pernah punya lebih dari itu.

Biaya rancangan yang dihitung bisa sedikit berbeda dari layar rancangan di game. Satu kapal
Battleship tertulis 1542 BC di editor dan 1556 BC di game.

## Terjemahan

Teks di kode berbahasa Indonesia, dan terjemahannya berupa katalog gettext biasa di folder `locale`.
Alat gettext tidak perlu dipasang karena sudah digantikan oleh `translations.py`.

Untuk menambah bahasa, misalnya Jerman:

1. Jalankan `python translations.py new de`.
2. Isi `locale/de/LC_MESSAGES/editor.po` dengan [Poedit](https://poedit.net/) atau editor teks.
   - Terjemahkan `Bahasa Indonesia` menjadi nama bahasa *Anda* (`Deutsch`). Itulah nama yang tampil
     di daftar bahasa.
   - Biarkan nama di dalam kurung kurawal, misalnya `{name}`, apa adanya.
3. Jalankan `python translations.py` untuk menyusunnya, lalu buka ulang editor.

Jalankan `python translations.py` lagi setiap kali teks di kode berubah. Template dan semua katalog
diperbarui, dan terjemahan yang sudah ada tetap dipakai. Nama dari game, misalnya bangunan dan
teknologi, tidak diterjemahkan.

## Pengembangan

```
python -m unittest
```

| File | Kegunaan |
| --- | --- |
| `moo2_save.py` | Membaca, memeriksa, dan menulis format save |
| `ship_rules.py`, `design_advisor.py` | Ruang dan biaya kapal, saran rancangan |
| `planet_rules.py` | Isi acak planet baru |
| `moo2_editor.py`, `planet_tabs.py`, `map_tab.py`, `world_tabs.py`, `widgets.py` | Jendela program |
| `i18n.py`, `translations.py`, `locale/` | Bahasa |
| `test_data/` | File save untuk tes |

## Sumber

Format save dipelajari dengan membandingkan file save, dibantu oleh:

- [OpenOrion2](https://github.com/nextghost/openorion2)
- [OpenMOO2](https://github.com/mimi1vx/openmoo2)
- [moo2mod.com](https://moo2mod.com/), dokumentasi patch tidak resmi 1.50

Ini proyek penggemar yang tidak resmi. Proyek ini tidak berhubungan dengan pemilik Master of Orion,
dan tidak memuat file game selain file save untuk tes.

## Lisensi

Hak cipta (C) 2026 para pembuat MOO2 Save Editor

Program ini adalah perangkat lunak bebas. Anda boleh menyebarkan dan/atau mengubahnya menurut
ketentuan GNU General Public License dari Free Software Foundation, versi 2 atau (sesuai pilihan
Anda) versi yang lebih baru (`GPL-2.0-or-later`).

Program ini disebarkan dengan harapan berguna, tetapi tanpa jaminan apa pun. Teks lengkapnya, dalam
bahasa Inggris, ada di [LICENSE](LICENSE).
