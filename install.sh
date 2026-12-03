#!/data/data/com.termux/files/usr/bin/bash
set -e

echo "=== Instalasi & Persiapan AI Motion Graphics Studio (Termux) ==="

pkg update -y && pkg upgrade -y
pkg install -y python ffmpeg git curl sqlite libjpeg-turbo zlib

python -m pip install --upgrade pip setuptools wheel
pip install --no-cache-dir -r requirements.txt

mkdir -p backend/agents backend/api backend/services backend/templates \
         frontend config database templates \
         storage/projects storage/videos storage/assets

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  cp .env.example .env
  echo ".env dibuat dari .env.example (mode bawaan: free)."
fi

chmod +x start.sh stop.sh
echo "=== Selesai. Jalankan ./start.sh untuk memulai ==="
