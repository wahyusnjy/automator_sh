import os
import sys

# 1. Tambahkan root directory ke sys.path agar llm_healer dapat diimport langsung
# File ini ada di: <root>/tests/openrouter/test_login_twitter.py
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.abspath(os.path.join(current_dir, "..", ".."))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# 2. Baca .env file dan load ke os.environ jika ada
env_path = os.path.join(root_dir, ".env")
if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip().strip('"').strip("'")

import argparse
import logging
import time
import uiautomator2 as u2

from llm_healer.open_router import SelfHealAutomator

# Konfigurasi logging agar output langsung ke stdout dengan format yang rapi
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)


def main(username_arg: str, password_arg: str) -> None:
    # 1. Connect ke device
    device = u2.connect()
    target_package = "com.twitter.android"
    
    print(f"Memulai aplikasi: {target_package}")
    device.app_start(target_package, stop=True)
    
    # Tunggu sebentar agar aplikasi terload
    time.sleep(5)

    # 2. Buat automator, API key diambil dari env var OPENROUTER_API_KEY
    automator = SelfHealAutomator(
        uia2_device=device,
        target_package=target_package,
        model_name="xiaomi/mimo-v2.5",  # Menggunakan model Granite di OpenRouter
        site_url="https://example.com",
        app_name="twitter-login-test",
    )

    # --- Step 1: Klik tombol "Login dengan username" ---
    # Sengaja menggunakan selector salah untuk memicu self-healing
    print("\n--- Step 1: Klik Login dengan username ---")
    try :
        username = device(resourceId="com.twitter.android:/login_dummy", className="android.widget.Button")
        if username.exists(timeout=5):
            username.click()
            print("Step 1 (Klik Login dengan username): BERHASIL")
        else:
            raise Exception("Elemen username tidak ditemukan di layar!")
    except:
        ok = automator.smart_click(
            selector={"resourceId": "com.twitter.android:id/login"},
            task_description="Cari tombol login with username di bagian bawah layar untuk membuka form login",
        )
        print("Step 1 (Klik Login dengan username):", "BERHASIL" if ok else "GAGAL")
        if not ok:
            print("Gagal di Step 1, menghentikan script.")
            return
    

    # Tunggu halaman login terbuka
    time.sleep(5)

    # --- Step 2: Isi Username ---
    # Sengaja menggunakan selector salah untuk memicu self-healing
    print("\n--- Step 2: Isi Username ---")

    try :
        username = device(text="username_dummy", className="android.widget.EditText")
        if username.exists(timeout=5):
            username.set_text(username_arg)
            print("Step 2 (Isi Username): BERHASIL")
        else:
            raise Exception("Elemen username tidak ditemukan di layar!")
    except:
        ok = automator.smart_input(
            selector={"className": "android.widget.EditText"},
            text_to_input=username_arg,
            task_description="Find Field android.widget.EditText with parameter password is off ",
        )
        print("Step 2 (Isi Username):", "BERHASIL" if ok else "GAGAL")
    

     # --- Step 3: Button Continue ---
    # Sengaja menggunakan selector salah untuk memicu self-healing
    print("\n--- Step 3: Click Button Continue ---")

    try :
        btn_continue = device(resourceId="com.twitter.android:id/Continue_dummy", className="android.widget.Button")
        if btn_continue.exists(timeout=5):
            btn_continue.click()
            print("Step 3 (Click continue): BERHASIL")
        else:
            raise Exception("Elemen continue tidak ditemukan di layar!")
    except:
        ok = automator.smart_click(
            selector={"resourceId": "com.twitter.android:id/btn_continue"},
            task_description="Click button continue",
        )
        print("Step 3 (Click continue):", "BERHASIL" if ok else "GAGAL")

    time.sleep(3)

    # --- Step 4: Isi Password ---
    # Sengaja menggunakan selector salah untuk memicu self-healing
    print("\n--- Step 4: Isi Password ---")

    try :
        password = device(className="android.widget.EditText_dummy")
        if password.exists(timeout=5):
            password.set_text(password_arg)
            print("Step 4 (Isi Password): BERHASIL")
        else:
            raise Exception("Elemen password tidak ditemukan di layar!")
    except:
        ok = automator.smart_input(
            selector={"className": "android.widget.EditText", "password":"True"},
            text_to_input=password_arg,
            task_description="Cari Form EditText yang memiliki kata password ",
        )
        print("Step 4 (Isi Password):", "BERHASIL" if ok else "GAGAL")


    # --- Step 5: Klik tombol "Continue" ---
    # Sengaja menggunakan selector salah untuk memicu self-healing
    print("\n--- Step 5: Klik tombol Continue ---")
    try:
        btn_continue2 = device(resourceId="com.twitter.android:id/btn_continue_dummy2")
        if btn_continue2.exists(timeout=5):
            btn_continue2.click()
            print("Step 5 (Klik Continue): BERHASIL")
        else:
            raise Exception("Elemen continue tidak ditemukan di layar!")
    except:
        ok = automator.smart_click(
            selector={"resourceId": "com.twitter.android:id/btn_continue_dummy"},
            task_description="Klik tombol 'Continue' untuk memproses setelah mengisi data username dan password",
        )
        print("Step 5 (Klik Continue):", "BERHASIL" if ok else "GAGAL")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test Login Twitter with Self-Healing")
    parser.add_argument("--username", required=True, help="Username to login")
    parser.add_argument("--password", required=True, help="Password to login")
    args = parser.parse_args()
        
    main(args.username, args.password)