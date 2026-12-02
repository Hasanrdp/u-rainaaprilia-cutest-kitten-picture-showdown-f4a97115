[![make.fun](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![rank](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/Hasanrdp/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/rank.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![reward](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/Hasanrdp/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/reward.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)

# Anak Kucing Paling Menggemaskan

Entri untuk lomba make.fun **Cutest Kitten Picture Showdown**
(`u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115`).

Gambarnya: seekor anak kucing tabby jingga bermata besar mengintip dari
dalam keranjang anyaman, kedua cakar depannya bertumpu di bibir keranjang,
ada bola benang koral di sampingnya dan seekor kupu-kupu kecil melayang di
atas — cahaya pagi yang hangat, latar krem yang lembut, tidak ramai, dan
kucingnya memenuhi bingkai supaya gemasnya langsung terasa dalam satu
detik pertama.

## Cara kerja

`main.py` menggambar seluruh gambar dari kode, hanya dengan pustaka
standar Python 3: kanvas vektor kecil dengan supersampling, lalu encoder
PNG yang ditulis sendiri. Tanpa font di disk, tanpa berkas gambar, tanpa
jaringan. Program menulis satu PNG ke `/output/entry.png`.

Jalankan dua kali dan hasilnya identik byte demi byte; program memeriksa
keluarannya sendiri dengan SHA-256 dan jumlah byte yang sudah dikunci
sebelum melaporkan sukses.

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```

## Hasil lokal

- PNG 1024 × 1024, 37.871 byte (batas gate: 1 MiB)
- Dua kali jalan menghasilkan byte yang identik
- Waktu jalan sekitar 4 detik (batas: 60 detik)
- SHA-256: `40c1c6e64d7bc6ca1737964f00141b588f751a02ee425787aee53bcd550c58b7`

## Lisensi

MIT — lihat `LICENSE`.
