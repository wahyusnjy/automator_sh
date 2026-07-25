# Self-Healing UI Automator (`automator_sh`)

Proyek ini adalah implementasi **AI-powered self-healing UI automation** untuk pengujian aplikasi Android menggunakan `uiautomator2` dan Large Language Models (LLM). Saat selector UI asli gagal (misalnya karena perubahan layout atau pembaruan aplikasi), sistem secara otomatis mendump XML layout aktif, mengirimkannya ke model AI, mengevaluasi query alternatif secara dinamis, dan memulihkan jalannya pengujian (*self-healing*).

Proyek ini mendukung dua backend AI:
1. **OpenRouter** (Cloud LLM - default menggunakan `google/gemini-2.0-flash`).
2. **Ollama** (Local LLM - default menggunakan `granite4.1:3b`).

---

## Struktur Proyek

```text
automator_sh/
├── llm_healer/
│   ├── ollama.py         # Automator self-healing menggunakan Ollama lokal
│   └── open_router.py     # Automator self-healing menggunakan OpenRouter cloud
├── tests/
│   ├── ollama/
│   │   └── test_login_twitter_ollama.py   # Pengujian login Twitter menggunakan Ollama
│   └── openrouter/
│       └── test_login_twitter.py          # Pengujian login Twitter menggunakan OpenRouter
├── .env                  # Berkas konfigurasi API key & model name (diabaikan oleh git)
├── .gitignore            # Konfigurasi berkas yang diabaikan Git
├── requirements.txt      # Dependensi pustaka Python
└── README.md             # Panduan instalasi dan penggunaan
```

---

## Prasyarat Utama

1. **Python 3.10+** terinstal di sistem Anda.
2. **Android Device / Emulator** yang terhubung dengan USB Debugging aktif.
3. Perintah `adb` dapat diakses dari terminal Anda. Verifikasi koneksi device dengan:
   ```bash
   adb devices
   ```

---

## Panduan Instalasi (Setup)

### 1. Klon Repositori & Buat Virtual Environment
Buka terminal di direktori proyek dan buat *virtual environment* Python:
```bash
python3 -m venv .venv
source .venv/bin/activate  # Untuk macOS/Linux
# Atau untuk Windows: .venv\Scripts\activate
```

### 2. Instal Dependensi
Instal pustaka Python yang diperlukan dari `requirements.txt`:
```bash
pip install -r requirements.txt
```

### 3. Konfigurasi Lingkungan (`.env`)
Buat berkas bernama `.env` di root direktori proyek Anda, kemudian sesuaikan isinya:

```env
# API Key OpenRouter (Diperlukan jika menjalankan versi OpenRouter)
OPENROUTER_API_KEY="sk-or-v1-xxxxxxxxxxxxxxxxxxxx"

# Nama Model Ollama Lokal (Diperlukan jika menjalankan versi Ollama)
DEFAULT_MODEL_NAME="granite4.1:3b"
```

---

## Cara Menjalankan Pengujian

Kedua test script dirancang agar dapat dijalankan secara langsung tanpa perlu melakukan ekspor variabel manual di terminal.

### Opsi A: Menggunakan OpenRouter (Gemini)
Pastikan berkas `.env` Anda sudah berisi `OPENROUTER_API_KEY`.
Jalankan pengujian menggunakan:
```bash
.venv/bin/python tests/openrouter/test_login_twitter.py
```

### Opsi B: Menggunakan Ollama Lokal (Granite)
1. Pastikan servis Ollama Anda aktif di lokal (`http://localhost:11434`).
2. Pastikan model Granite yang diatur pada `.env` telah diunduh:
   ```bash
   ollama pull granite4.1:3b
   ```
3. Jalankan pengujian menggunakan:
   ```bash
   .venv/bin/python tests/ollama/test_login_twitter_ollama.py
   ```

---

## Fitur Utama

### 1. Fallback Terurut (Sequential Query Fallbacks)
Jika selector asli gagal dicocokkan, AI Healer akan mengevaluasi beberapa alternatif selector yang dihasilkan oleh AI secara berurutan:
- Mencocokkan `resourceId` saja.
- Mencocokkan teks persis (`text`).
- Mencocokkan deskripsi persis (`description`).
- **Mencocokkan sebagian teks (`textContains`)** – sangat tangguh untuk menangani teks tombol dinamis atau tombol dengan ikon dekoratif seperti `<icon> Login with username <icon>`.
- Mencocokkan sebagian deskripsi (`descriptionContains`).

### 2. Log Berwarna & Informatif (Colored Terminal Logs)
Semua status eksekusi dicetak di terminal dengan visual warna ANSI yang rapi untuk mempermudah pelacakan alur:
- **Biru**: Menunjukkan pencarian selector asli (`[Aksi]`).
- **Merah**: Menunjukkan kegagalan pencocokan komponen awal (`[Gagal]`).
- **Magenta**: Menunjukkan proses pemrosesan oleh AI Healer (`[AI Healer]`).
- **Hijau**: Menunjukkan pencocokan sukses atau pemulihan berhasil (`[Sukses]`).
