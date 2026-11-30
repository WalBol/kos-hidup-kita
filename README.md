# Malaysia District Living Cost

Peta kos sara hidup mengikut daerah di Malaysia, dibina daripada data terbuka
**Bank Negara Malaysia (BNM)**, **OpenDOSM** dan **PriceCatcher (KPDN)**.

The interface is **English by default**, with a one-click **BM/EN toggle**. All pages,
charts, basket labels and PDF reports switch language.

![Laman utama](docs/screenshots/home.png)

| Peta & perbandingan dua daerah | Unjuran 5 tahun + ujian belakang |
|---|---|
| ![Peta](docs/screenshots/peta.png) | ![Unjuran](docs/screenshots/unjuran.png) |

Antara muka mengikut **Malaysia Government Design System (MYDS)**.

## Apa yang ia jawab

- Berapa kos bakul 20 barangan asas di setiap daerah, bulan demi bulan?
- Berapa peratus pendapatan isi rumah median habis untuk makanan asas?
- Bagaimana dua daerah berbeza dari segi harga, pendapatan dan beban?
- Berapa harga bakul ini pada 2031, dan sejauh mana model boleh dipercayai?
- Berapa ansuran pinjaman pada kadar OPR sekarang, dan apa jadi jika OPR berubah?
- Bagaimana harga satu barangan berubah antara negeri dan sepanjang tahun?

## Halaman

| Laluan | Kandungan |
|---|---|
| `/` | Ringkasan nasional + peta + daerah termahal/termurah |
| `/peta` | Peta choropleth semua daerah + jadual boleh tapis + **perbandingan dua daerah** |
| `/kawasan/{negeri}/{daerah}` | Pecahan 20 barangan, trend 36 bulan, profil kawasan |
| `/kalkulator` | Bajet bulanan: makanan + petrol + perumahan vs pendapatan |
| `/unjuran` | **Unjuran harga 5 tahun** + julat 80% + ujian belakang 12 bulan |
| `/opr` | Sejarah OPR, simulator ansuran, komposisi hutang isi rumah |
| `/harga` | Explorer harga barangan mengikut negeri |
| `/tentang` | Metodologi, sumber, had data |
| `/kawasan/..pdf`, `/unjuran/pdf` | **Laporan PDF A4** (Chrome tanpa kepala) |
| `/api/*` | JSON: `summary`, `districts`, `district/..`, `opr`, `trends`, `item/{code}` |

## Struktur projek

```
etl/                 # Saluran data (Python)
  sources.py         #   URL sumber + cache
  districts.py       #   jadual padanan nama daerah
  basket.json        #   definisi bakul (barangan + kuantiti)
  build.py           #   muat turun, agregat, bina SQLite
app/                 # Aplikasi web (FastAPI + Jinja)
  main.py            #   laluan halaman + API
  queries.py         #   pertanyaan SQL + perbandingan
  forecast.py        #   model unjuran log-linear + ujian belakang
  report.py          #   laporan HTML/SVG untuk PDF
  pdf.py             #   penukaran HTML -> PDF (Chrome)
  simple_pdf.py      #   fallback PDF tanpa pelayar (fpdf2)
  bootstrap.py       #   nyahmampat DB semasa runtime
streamlit_app.py     # Antara muka Streamlit (Streamlit Community Cloud)
  templates/         #   antara muka Bahasa Melayu
  static/            #   CSS, JS peta, geojson
data/                # SQLite + cache mentah (tidak di-commit)
```

## Mula

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Bina pangkalan data (muat turun ~80 MB PriceCatcher untuk 36 bulan)
python -m etl.build

# Jalankan (FastAPI)
uvicorn app.main:app --reload --port 8010
```

Buka <http://127.0.0.1:8010>.

### Streamlit

Repo ini juga mempunyai antara muka Streamlit (`streamlit_app.py`) yang menggunakan
pangkalan data dan model unjuran yang sama.

```powershell
python -m etl.build              # sekali sahaja
streamlit run streamlit_app.py
```

Buka <http://127.0.0.1:8501>.

Semua halaman tersedia: ringkasan + peta, perbandingan dua daerah, profil daerah,
kalkulator, unjuran 5 tahun, OPR & hutang, harga barangan dan metodologi, dengan
toggle English/BM.

Jika `data/kos_hidup.db` tiada, aplikasi Streamlit menyahmampat
`data/kos_hidup.db.gz` secara automatik.

Untuk bina lebih pantas dengan 3 bulan sahaja:

```powershell
$env:KHK_MONTHS="3"; python -m etl.build
```

Jana semula sebahagian sahaja (tanpa muat turun semula):

```powershell
python -m etl.build --basket-only    # selepas mengubah etl/basket.json
python -m etl.build --profiles-only  # selepas mengubah logik profil daerah
```

Ujian asap semua laluan:

```powershell
python scripts/smoke.py
```

## Sumber data

- **BNM Data Catalogue** — OPR, SRR, kadar faedah, pinjaman isi rumah mengikut tujuan,
  pinjaman mengikut negeri: <https://data.bnm.gov.my>
- **OpenDOSM** — CPI, pendapatan & kemiskinan daerah, populasi, tenaga buruh:
  <https://open.dosm.gov.my>
- **PriceCatcher (KPDN)** — harga transaksi harian di premis:
  <https://data.gov.my/data-catalogue/pricecatcher>
- **Sempadan daerah** — geoBoundaries ADM2 (CC BY 4.0)

## Metodologi ringkas

1. Harga setiap barangan diagregat ke median mengikut `(bulan, barangan, negeri, daerah)`.
2. Harga daerah digunakan jika ≥ 3 premis melaporkan; jika tidak, median negeri (≥ 5),
   kemudian median kebangsaan. Peratus liputan disimpan dan dipaparkan.
3. Kos bakul = Σ (harga × kuantiti bulanan) menggunakan `etl/basket.json`.
4. Beban = kos bakul ÷ pendapatan isi rumah median daerah (HIES 2024; sandaran negeri
   jika tiada).
5. Kalkulator menskalakan makanan dengan `(isi rumah / 4) ^ 0.85`.
6. Unjuran: trend log-linear 36 bulan, `log(kos) = a + g × bulan`, dengan julat
   keyakinan 80% dan ujian belakang 12 bulan (MAPE).

## Reka bentuk

Antara muka mengikut [Malaysia Government Design System (MYDS)](https://design.digital.gov.my):
primary `#2563EB`, font Inter (body) dan Poppins (heading), jejari 8/12px, dan token
warna MYDS. Komponen menggunakan corak MYDS (phase banner, callout, tag, table, button).

## Bahasa

- Default: **English**.
- Toggle **BM/EN** di pengepala; pilihan disimpan dalam cookie `khk_lang`.
- Template disimpan dalam `app/templates/en/` dan `app/templates/ms/`.
- Laporan PDF mengikut bahasa semasa antara muka.
- Label bakul mempunyai `label` (BM) dan `label_en` dalam `etl/basket.json`.

## Hos

### Streamlit Community Cloud (percuma)

Repo ini sudah mempunyai `streamlit_app.py`, `.streamlit/config.toml` dan `packages.txt`
(Chromium untuk PDF penuh; jika tiada, PDF ringkas dijana dengan `fpdf2`).

1. Buka <https://share.streamlit.io> dan log masuk dengan GitHub.
2. **Create app → Deploy a public app from GitHub** (atau beri akses kepada repo peribadi).
3. Pilih repo `WalBol/kos-hidup-kita`, branch `master`, main file `streamlit_app.py`.
4. Deploy. Streamlit memasang `requirements.txt` dan `packages.txt`.

Nota: `data/kos_hidup.db.gz` (26 MB) disertakan dalam repo dan dinyahmampat semasa
permulaan aplikasi. Jika pemasangan `chromium` gagal, buang baris itu daripada
`packages.txt`; PDF akan menggunakan fallback `fpdf2`.

### Docker (FastAPI)

Imej mengandungi Chromium untuk penjanaan PDF, dan pangkalan data SQLite termampat
(`data/kos_hidup.db.gz`, ~26 MB) dinyahmampat semasa build.

```powershell
docker build -t kos-hidup-kita .
docker run --rm -p 8010:8000 kos-hidup-kita
```

Atau:

```powershell
docker compose up --build
```

### Render (percuma)

Repo mengandungi `render.yaml` (Docker, health check `/health`, region Singapore).

1. Push repo ke GitHub.
2. Render → **New → Blueprint** → pilih repo ini.
3. Render membaca `render.yaml` dan membina imej. PORT ditetapkan automatik.
4. URL awam diberikan selepas health check lulus.

Nota pelan percuma: perkhidmatan tidur selepas tiada trafik, dan 512 MB RAM. PDF
dijana satu demi satu (ada lock) untuk mengekalkan memori.

### Platform lain

Mana-mana hos yang menyokong Docker boleh guna `Dockerfile` yang sama (Fly.io,
Railway, Koyeb, VPS). Tetapkan `CHROME_PATH=/usr/bin/chromium` jika Chromium berada
di laluan lain, dan pastikan `PORT` disalurkan oleh platform.

## PDF

Laporan PDF dijana dengan Chrome/Edge tanpa kepala. Jika Chrome tidak dijumpai pada
laluan lalai, tetapkan `CHROME_PATH`:

```powershell
$env:CHROME_PATH="C:\Program Files\Google\Chrome\Application\chrome.exe"
```

Laporan disimpan dalam `data/exports/` dan digunakan semula selama 24 jam.

![Contoh laporan PDF](docs/screenshots/laporan.png)

## Had

- Bakul bukan kos hidup penuh: tiada sewa, utiliti, pengangkutan, pendidikan, kesihatan.
- Data pendapatan ialah snapshot HIES, bukan siri bulanan.
- PriceCatcher ialah data pengawasan harga, bukan ukuran inflasi.
- Nama daerah berbeza antara sumber; lihat `etl/districts.py` untuk padanan.
- OPR ialah tarikh keputusan, bukan kadar harian.

## Lesen

Kod: MIT. Data: CC BY 4.0 (DOSM/KPDN) dan terma penggunaan BNM.
Projek bebas; bukan laman rasmi kerajaan.
