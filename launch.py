#!/usr/bin/env python3
"""
SEO Bot Pro — Cross-Platform Launcher
Windows, macOS ve Linux'ta çalışır.

Yapılanlar:
  1. Python sürümünü kontrol eder (>=3.10)
  2. Sanal ortam (venv) yoksa oluşturur
  3. Eksik bağımlılıkları otomatik yükler
  4. GUI'yi başlatır
"""

import os
import sys
import subprocess
import platform

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REQUIREMENTS = os.path.join(BASE_DIR, "requirements.txt")

# Platform bilgisi
IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"

# venv yolları
VENV_DIR = os.path.join(BASE_DIR, ".venv")
if IS_WIN:
    VENV_PYTHON = os.path.join(VENV_DIR, "Scripts", "python.exe")
    VENV_PIP = os.path.join(VENV_DIR, "Scripts", "pip.exe")
else:
    VENV_PYTHON = os.path.join(VENV_DIR, "bin", "python")
    VENV_PIP = os.path.join(VENV_DIR, "bin", "pip")


def print_header():
    print()
    print("=" * 50)
    print("  ⚡ SEO Bot Pro — Launcher")
    print(f"  Platform: {platform.system()} {platform.machine()}")
    print(f"  Python:   {sys.version.split()[0]}")
    print("=" * 50)
    print()


def check_python_version():
    """Python 3.10+ olduğunu kontrol et."""
    if sys.version_info < (3, 10):
        print(f"❌ Python 3.10+ gerekli! Mevcut: {sys.version}")
        print("   https://python.org adresinden güncelleyin.")
        input("\nDevam etmek için Enter'a basın...")
        sys.exit(1)
    print(f"✅ Python {sys.version.split()[0]}")


def check_tkinter():
    """Tkinter yüklü mü kontrol et."""
    try:
        import tkinter
        print("✅ Tkinter mevcut")
    except ImportError:
        print("❌ Tkinter bulunamadı!")
        if IS_LINUX:
            print("   Ubuntu/Debian: sudo apt install python3-tk")
            print("   Fedora:        sudo dnf install python3-tkinter")
            print("   Arch:          sudo pacman -S tk")
        elif IS_MAC:
            print("   brew install python-tk@3.12")
        input("\nDevam etmek için Enter'a basın...")
        sys.exit(1)


def ensure_venv():
    """Sanal ortam yoksa oluştur."""
    if os.path.exists(VENV_PYTHON):
        print(f"✅ Sanal ortam mevcut (.venv)")
        return

    print("📦 Sanal ortam oluşturuluyor (.venv)...")
    try:
        subprocess.check_call([sys.executable, "-m", "venv", VENV_DIR])
        print("✅ Sanal ortam oluşturuldu")
    except subprocess.CalledProcessError as e:
        print(f"❌ venv oluşturulamadı: {e}")
        print("   Sistem Python'u ile devam ediliyor...")
        return


def install_dependencies():
    """Eksik bağımlılıkları yükle."""
    python = VENV_PYTHON if os.path.exists(VENV_PYTHON) else sys.executable

    if not os.path.exists(REQUIREMENTS):
        print("⚠️  requirements.txt bulunamadı, atlanıyor")
        return

    # Eksik paket var mı kontrol et
    required_packages = {
        "customtkinter": "customtkinter",
        "curl_cffi": "curl_cffi",
        "bs4": "beautifulsoup4",
        "twocaptcha": "2captcha-python",
    }

    missing = []
    for import_name, pip_name in required_packages.items():
        try:
            result = subprocess.run(
                [python, "-c", f"import {import_name}"],
                capture_output=True, text=True
            )
            if result.returncode != 0:
                missing.append(pip_name)
        except Exception:
            missing.append(pip_name)

    if not missing:
        print("✅ Tüm bağımlılıklar yüklü")
        return

    print(f"📦 Eksik paketler yükleniyor: {', '.join(missing)}")
    try:
        pip = VENV_PIP if os.path.exists(VENV_PIP) else [python, "-m", "pip"]
        if isinstance(pip, str):
            pip = [pip]

        # pip güncelle
        subprocess.run(
            [*pip, "install", "--upgrade", "pip"],
            capture_output=True
        )

        # Bağımlılıkları yükle
        subprocess.check_call([*pip, "install", "-r", REQUIREMENTS])
        print("✅ Bağımlılıklar yüklendi")
    except subprocess.CalledProcessError as e:
        print(f"❌ Yükleme hatası: {e}")
        print("   Manuel olarak deneyin:")
        print(f"   pip install -r {REQUIREMENTS}")
        input("\nDevam etmek için Enter'a basın...")
        sys.exit(1)


def launch_gui():
    """GUI'yi başlat."""
    python = VENV_PYTHON if os.path.exists(VENV_PYTHON) else sys.executable
    gui_script = os.path.join(BASE_DIR, "seo_bot_gui.py")

    if not os.path.exists(gui_script):
        print(f"❌ {gui_script} bulunamadı!")
        input("\nDevam etmek için Enter'a basın...")
        sys.exit(1)

    print()
    print("🚀 SEO Bot Pro başlatılıyor...")
    print("-" * 50)
    print()

    os.execv(python, [python, gui_script])


def main():
    print_header()
    check_python_version()
    check_tkinter()
    ensure_venv()
    install_dependencies()
    launch_gui()


if __name__ == "__main__":
    main()
