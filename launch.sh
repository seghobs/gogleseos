#!/usr/bin/env bash
# SEO Bot Pro — Mac / Linux Launcher
# Kullanım: chmod +x launch.sh && ./launch.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Python 3 bul
if command -v python3 &>/dev/null; then
    PYTHON=python3
elif command -v python &>/dev/null; then
    PYTHON=python
else
    echo "❌ Python bulunamadı!"
    echo ""
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "  macOS:  brew install python"
    else
        echo "  Ubuntu: sudo apt install python3 python3-venv python3-tk"
        echo "  Fedora: sudo dnf install python3 python3-tkinter"
        echo "  Arch:   sudo pacman -S python tk"
    fi
    echo ""
    read -rp "Devam etmek için Enter'a basın..."
    exit 1
fi

echo ""
echo "🚀 SEO Bot Pro başlatılıyor..."
echo ""

exec "$PYTHON" launch.py
