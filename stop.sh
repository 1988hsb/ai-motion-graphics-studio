#!/data/data/com.termux/files/usr/bin/bash

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$APP_DIR/storage/studio.pid"

if [ ! -f "$PID_FILE" ]; then
  echo "Tidak ada proses aktif (storage/studio.pid tidak ada)."
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  sleep 1
  if kill -0 "$PID" 2>/dev/null; then
    kill -9 "$PID" 2>/dev/null || true
  fi
  echo "Proses PID $PID berhasil dihentikan."
else
  echo "Proses PID $PID sudah tidak berjalan."
fi

rm -f "$PID_FILE"
