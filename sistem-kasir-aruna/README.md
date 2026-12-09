# Sistem Kasir Aruna — Penjualan & Stok Beras (Vue 3 + FastAPI)

Aplikasi full-stack **Sistem Kasir Aruna** untuk melayani pemesanan berbagai jenis beras, validasi ketersediaan stok secara otomatis, pengelolaan stok beras, dan pencatatan history transaksi (baik yang berhasil maupun gagal).

## Struktur Folder

```text
sistem-kasir-aruna/
├── backend/
│   ├── main.py              # FastAPI: CRUD Beras, Proses Transaksi (Berhasil/Gagal), History, CORS
│   ├── seed_beras.json      # 14 jenis beras awal (termasuk stok aman, menipis, dan habis)
│   ├── seed_history.json    # Contoh data awal riwayat transaksi (Berhasil & Gagal)
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── main.js
│       ├── App.vue          # Menu Kasir, Halaman Berhasil/Gagal, Menu Kelola Stok, Menu History
│       └── style.css        # Tema Kasir Aruna + Responsif (Desktop / Tablet / Mobile)
├── .gitignore
└── README.md
```

## Fitur Utama

1. **Menu Kasir Pesanan (`#/kasir`)**
   - Katalog 14 jenis beras (Premium, Medium, Organik, Khusus & Impor, Ketan, Grosir) lengkap dengan pencarian, filter kategori, dan pengurutan A–Z / Z–A.
   - Keranjang pesanan multi-item, input nama pelanggan, dan pilihan metode pembayaran (`Tunai`, `QRIS`, `Transfer Bank`).
2. **Halaman Transaksi Berhasil (`#/transaksi-berhasil`)**
   - Jika seluruh stok beras yang dipesan tersedia & mencukupi, stok otomatis berkurang di backend dan pengguna langsung diarahkan ke halaman struk transaksi berhasil (dilengkapi tombol **Cetak Struk**).
3. **Halaman Transaksi Gagal (`#/transaksi-gagal`)**
   - Jika salah satu atau beberapa beras stoknya **habis (`0`)** atau **tidak mencukupi**, transaksi ditolak secara atomik (tidak ada stok yang dikurangi), tetap dicatat ke History, dan pengguna diarahkan ke halaman gagal yang menampilkan **alasan kegagalan secara spesifik**.
4. **Menu Kelola Stok (`#/stok`)**
   - 4 tile ringkasan statistik, tambah jenis beras baru, edit info/harga/stok, tombol cepat **+ Stok (Restock / Stock Opname)**, hapus produk, badge status stok (`Aman` > 10, `Menipis` 1–10, `Habis` = 0), serta bar ringkasan stok per kategori berbasis CSS.
5. **Menu History (`#/history`)**
   - Riwayat seluruh transaksi (terbaru di atas) dengan filter status (`Semua`, `Berhasil`, `Gagal`), pencarian, ringkasan omzet (hanya dari transaksi berhasil), alasan gagal pada transaksi gagal, serta tombol **Lihat Detail**.

## Cara Menjalankan Proyek

Buka **dua terminal terpisah** (Python 3.10+ dan Node.js 18+).

### 1. Jalankan Backend (FastAPI)

```powershell
cd backend
python -m venv .venv

# Windows PowerShell (jika terblokir execution policy):
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

- API aktif di: `http://127.0.0.1:8000`
- Dokumentasi OpenAPI (Swagger UI): `http://127.0.0.1:8000/docs`

### 2. Jalankan Frontend (Vue 3 + Vite)

```powershell
cd frontend
npm install
npm run dev
```

- Aplikasi aktif di: `http://localhost:5173`

## Daftar Endpoint API

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/` | Cek status aktif server API Kasir Aruna |
| `GET` | `/api/beras` | Mengambil seluruh katalog & stok beras |
| `GET` | `/api/beras/{beras_id}` | Mengambil detail satu jenis beras |
| `POST` | `/api/beras` | Menambahkan jenis beras baru |
| `PUT` | `/api/beras/{beras_id}` | Mengubah informasi, harga, atau stok beras |
| `PATCH` | `/api/beras/{beras_id}/stok` | Restock cepat (`tambah`) atau stock opname (`set`) |
| `DELETE` | `/api/beras/{beras_id}` | Menghapus jenis beras |
| `POST` | `/api/transaksi` | Memproses pesanan (validasi stok otomatis → `BERHASIL` atau `GAGAL` + alasan) |
| `GET` | `/api/transaksi` | Mengambil semua riwayat transaksi (bisa filter `?status=BERHASIL` / `GAGAL`) |
| `GET` | `/api/transaksi/{transaksi_id}` | Mengambil detail satu transaksi berdasarkan ID |
