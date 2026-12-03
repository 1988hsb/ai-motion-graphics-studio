#!/data/data/com.termux/files/usr/bin/bash
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

if [ -f ".env" ]; then
  set -a
  source .env
  set +a
fi

export AI_MODE="${AI_MODE:-free}"
export RENDER_WIDTH="${RENDER_WIDTH:-1280}"
export RENDER_HEIGHT="${RENDER_HEIGHT:-720}"
export MAX_CONCURRENT_AI_ROLES="${MAX_CONCURRENT_AI_ROLES:-1}"
export FLASK_HOST="${FLASK_HOST:-127.0.0.1}"
export FLASK_PORT="${FLASK_PORT:-5000}"

mkdir -p storage/projects storage/videos storage/assets
PID_FILE="$APP_DIR/storage/studio.pid"
LOG_FILE="$APP_DIR/storage/server.log"

if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "Server sudah berjalan (PID: $(cat "$PID_FILE"))."
  echo "URL: http://$FLASK_HOST:$FLASK_PORT"
  exit 0
fi

if [ ! -f "backend/app.py" ]; then
  echo "Peringatan: backend/app.py belum ditemukan."
  exit 1
fi

echo "Menjalankan backend/app.py (AI_MODE=$AI_MODE, Resolusi=${RENDER_HEIGHT}p)..."
export PYTHONPATH=.
nohup python backend/app.py > "$LOG_FILE" 2>&1 &
echo $! > "$PID_FILE"

sleep 1
echo "Berjalan di http://$FLASK_HOST:$FLASK_PORT (PID: $(cat "$PID_FILE"))"
echo "Log: $LOG_FILE"
