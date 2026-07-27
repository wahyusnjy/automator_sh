# Self-Healing UI Automator (`automator_sh`)

Proyek ini adalah implementasi **AI-powered self-healing UI automation** untuk pengujian aplikasi Android menggunakan `uiautomator2` dan Large Language Models (LLM). Saat selector UI asli gagal (misalnya karena perubahan layout atau pembaruan aplikasi), sistem secara otomatis mendump XML layout aktif, mengirimkannya ke model AI, mengevaluasi query alternatif secara dinamis, dan memulihkan jalannya pengujian (*self-healing*).

Proyek ini mendukung dua backend AI:
1. **OpenRouter** (Cloud LLM - default menggunakan `google/gemini-2.0-flash` atau `ibm-granite/granite-4.1-8b`).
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

Kedua test script **wajib** menerima argumen bernama `--username` dan `--password` ketika dijalankan.

### Opsi A: Menggunakan OpenRouter (Gemini / Granite Cloud)
Pastikan berkas `.env` Anda sudah berisi `OPENROUTER_API_KEY`.
Jalankan pengujian menggunakan format:
```bash
.venv/bin/python tests/openrouter/test_login_twitter.py --username="<username>" --password="<password>"
```
*Contoh:*
```bash
.venv/bin/python tests/openrouter/test_login_twitter.py --username="irwandiferry" --password="password123"
```

### Opsi B: Menggunakan Ollama Lokal (Granite Local)
1. Pastikan servis Ollama Anda aktif di lokal (`http://localhost:11434`).
2. Pastikan model Granite yang diatur pada `.env` telah diunduh:
   ```bash
   ollama pull granite4.1:3b
   ```
3. Jalankan pengujian menggunakan format:
   ```bash
   .venv/bin/python tests/ollama/test_login_twitter_ollama.py --username="<username>" --password="<password>"
   ```
*Contoh:*
```bash
.venv/bin/python tests/ollama/test_login_twitter_ollama.py --username="irwandiferry" --password="password123"
```

---

## Fitur Unggulan & Mekanisme Self-Healing

Proyek ini dilengkapi dengan berbagai optimasi tingkat lanjut untuk menjamin keakuratan pemulihan elemen UI:

### 1. Pencarian Relasional Berbasis XPath
Sistem mendukung penuh pendeteksian dan eksekusi selector **XPath** dari AI. Jika elemen target tidak memiliki ID yang unik, AI akan menyusun XPath berbasis relasi (misalnya: mencari `EditText` yang berada di dalam satu container pembungkus dengan `TextView` berlabel *"Password"*):
* Contoh XPath: `//android.widget.EditText[..//*[@text='Password']]`
* XPath dievaluasi secara dinamis menggunakan mesin XPath internal `uiautomator2` (`device.xpath`).

### 2. Pemeliharaan Struktur Hierarki XML (Recursive Cleaning)
Sistem pembersih XML (`_clean_xml_hierarchy`) menggunakan algoritma rekursif mendalam. Dibandingkan sistem datar (*flat list*), metode ini **mempertahankan indentasi spasi dan tag bersarang (*nested tags*)** pada layout penampung (seperti `LinearLayout` atau `RelativeLayout`). Hal ini krusial agar LLM dapat memahami posisi struktural (relasi parent-child) antar elemen UI Android.

### 3. Integrasi Failed Selector asli ke Prompt
Saat selector asli gagal, AI Healer mengirimkan parameter `ORIGINAL FAILED SELECTOR` beserta detail atributnya ke prompt LLM. Ini memberi petunjuk tambahan bagi LLM untuk menebak elemen pengganti yang paling mirip (misal memetakan ID lama `btn_login_dummy` ke ID baru `login_button`).

### 4. Proteksi Aksi Input (TextView Input Prevention)
Sistem mendeteksi jenis aksi (`click`, `read`, atau `input`). Jika aksi adalah `input`, prompt AI diinstruksikan secara ketat agar **mengabaikan elemen teks statis** seperti `android.widget.TextView` dan wajib mengarahkan penargetan ke elemen field input yang dapat diketik seperti `android.widget.EditText`.

### 5. Proteksi Jaringan & Kuota (Network Connection Safeguard)
Sistem memantau kemunculan dialog/popup operator seluler atau sistem jaringan seperti *"You may be out of mobile data"*. Jika popup ini terdeteksi pada layar sebelum atau selama eksekusi aksi, sistem akan **menghentikan paksa pengujian** dengan melempar `ConnectionError` berisi pesan *"Device tidak memiliki jaringan yang mumpuni"*. Ini mencegah pemborosan token AI ketika pengujian gagal karena masalah koneksi internet pada device.

### 6. Fallback Terurut (Sequential Query Fallbacks)
Jika pencarian relasional/gabungan awal gagal, sistem akan mengevaluasi opsi query alternatif secara bertahap demi keandalan maksimum:
* Opsi 1: Selector XPath terstruktur.
* Opsi 2: Gabungan seluruh parameter saran AI (`resourceId` + `text` + `className`).
* Opsi 3: `resourceId` saja.
* Opsi 4: Teks persis (`text`).
* Opsi 5: Sebagian teks (`textContains`).
* Opsi 6: Deskripsi persis atau sebagian (`description` / `descriptionContains`).

### 7. Log Berwarna di Terminal (ANSI Colors)
Semua alur pengujian dicetak di konsol dengan warna-warna terstruktur agar mudah dibaca:
* **Biru**: Menunjukkan pencarian selector asli (`[Aksi]`).
* **Merah**: Menunjukkan kegagalan awal atau kesalahan fatal (`[Gagal]` / `[Koneksi]`).
* **Magenta**: Menunjukkan aktivitas AI Healer (`[AI Healer]`).
* **Hijau**: Menunjukkan pencocokan sukses atau pemulihan berhasil (`[Sukses]`).
