# Rasantara — UI Vercel + Backend Information Retrieval

Website pencarian resep Nusantara dengan UI responsif dan mesin pencari asli **BM25, BM25-Field, QE, Dense, Hybrid RRF**. Dibuat untuk VS Code; frontend statis siap Vercel tanpa npm, backend memakai FastAPI.

## 1. Jalankan di VS Code (Windows)

Buka folder `RASANTARA_VERCEL` di VS Code. Buka terminal di folder tersebut:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe download_data.py
.\.venv\Scripts\python.exe -m uvicorn api:app --reload --port 8000
```

Biarkan terminal backend berjalan. Pada **terminal kedua**:

```powershell
cd frontend
py -3.11 -m http.server 5500
```

Buka **http://localhost:5500**. Browser menampilkan UI langsung; klik Cari untuk pencarian sungguhan lewat backend Python.

**Catatan:** `cd frontend` dijalankan dari folder utama project, bukan dari dalam folder `backend`. Jika terminal kedua masih berada di `backend`, jalankan `cd ..\frontend`.

Jalankan pertama kali akan mengunduh model MiniLM dan membuat embedding 8.198 dokumen (selanjutnya memakai cache).

## 2. Deploy frontend ke Vercel

1. Push folder project ini ke GitHub.
2. Vercel → Add New → Project → pilih repo GitHub.
3. **Root Directory: `frontend`**, Framework Preset: **Other** (static), Build Command: kosong, Output Directory: `.` (atau pengaturan default static jika tidak diminta).
4. Deploy. Tampilan akan muncul dengan status **Mode pratinjau UI** sampai backend online.
5. Deploy backend Python ke server yang mendukung proses persisten dan memori cukup (sekitar 2 GB RAM atau lebih disarankan untuk model dan indeks). Contoh: VPS/layanan hosting Python berbasis container.
6. Edit `frontend/config.js` menjadi `window.RASANTARA_API_URL = "https://backend-kamu.example";` lalu push ulang. Set `CORS_ORIGINS=https://domain-kamu.vercel.app` di server backend dan restart.

**Vercel frontend tidak menjalankan `retrieval.py` dengan sendirinya.** Model Python berat lebih nyaman dijalankan di server terpisah. Tanpa backend, website hanya menampilkan antarmuka, bukan hasil pencarian nyata. Jangan mengisi `config.js` dengan `localhost` untuk pengunjung website publik.

## 3. Evaluasi dan struktur

`backend/retrieval.py` adalah metode asli yang tidak diubah. `backend/evaluation.py` bisa dipakai lagi setelah dataset dan model tersedia:

```powershell
cd backend
.\.venv\Scripts\python.exe evaluation.py
```

Frontend memakai JavaScript biasa (tanpa React/npm), sehingga ringan, singkat, dan mudah dimodifikasi. Data korpus tidak ikut di-commit, diunduh melalui `backend/download_data.py`. CSV kamus, kueri dan label evaluasi disertakan dari pekerjaan sebelumnya.

## 4. API

- `GET /api/health`: status server, tidak memuat model berat.
- `POST /api/search`: `{ "query":"soto ayam", "method":"Hybrid", "mode":"Resep", "top_k":5 }`.
- `GET /docs`: dokumentasi interaktif FastAPI.

Sumber pada hasil mengarah ke Cookpad. UI melakukan render dengan `textContent` untuk menghindari HTML injection. Atur CORS hanya untuk domain frontend yang kamu pakai.

## 5. Hal penting

- UI tidak mengubah nilai eksperimen. Jika dipakai untuk pengumpulan FP, tetap tampilkan tabel evaluasi dari notebook yang sudah ditetapkan.
- File `backend/data/korpus.csv`, `backend/cache/`, dan `.venv/` diabaikan Git.
- Saat deployment, unduh dataset dengan izin sesuai lisensi sumbernya, bukan mengasumsikan bahwa konten publik boleh didistribusikan ulang.

## 6. Deploy backend (opsional, agar Vercel bisa dipakai publik)

Folder `backend/` sudah memiliki `Dockerfile`. Pada layanan hosting Docker/Python, gunakan **Root Directory `backend`** dengan port 8000. Set `CORS_ORIGINS=https://domain-kamu.vercel.app` dan, bila provider memakai variabel PORT, pastikan port tersebut dipakai aplikasi. Model/embedding membutuhkan resource signifikan; gunakan server yang mendukung memori cukup dan disk cache. Perlu menguji cold start dan ketentuan hosting yang dipilih.
