#!/usr/bin/env bash
set -euo pipefail

TITLE="${1:-Video Otomatis 720p}"
PROMPT="${2:-Penjelasan singkat dan jelas seputar topik motion graphics}"

if ! curl -sf http://127.0.0.1:5000/api/ai/status >/dev/null 2>&1; then
  ./start.sh
  sleep 2
fi

RESP=$(curl -sf -X POST http://127.0.0.1:5000/api/projects \
  -H "Content-Type: application/json" \
  -d "{\"title\":\"${TITLE}\",\"prompt\":\"${PROMPT}\",\"options\":{\"voice_cloning_consent\":false,\"skip_heavy_features\":true}}")

PROJ_ID=$(echo "$RESP" | python -c "import sys, json; print(json.load(sys.stdin).get('project', {}).get('project_id', ''))")
if [ -z "$PROJ_ID" ]; then
  echo "Gagal membuat proyek otomatis."
  exit 1
fi

echo "Proyek berjalan otomatis: $PROJ_ID"

for _ in $(seq 1 45); do
  STATE_JSON=$(curl -sf "http://127.0.0.1:5000/api/projects/${PROJ_ID}")
  STATUS=$(echo "$STATE_JSON" | python -c "import sys, json; print(json.load(sys.stdin).get('project', {}).get('status', ''))")
  echo "Status saat ini: $STATUS"
  if [ "$STATUS" = "completed" ] || [ "$STATUS" = "paused_on_error" ]; then
    break
  fi
  sleep 2
done

curl -sf -X POST http://127.0.0.1:5000/api/cache/clear >/dev/null || true
VIDEO_PATH="storage/videos/${PROJ_ID}/output_720p.mp4"
if [ -f "$VIDEO_PATH" ]; then
  echo "Selesai otomatis. File 720p siap: $VIDEO_PATH"
else
  echo "Proses selesai dengan status: $STATUS (cek antarmuka web di http://127.0.0.1:5000 untuk detail/resume)."
fi
