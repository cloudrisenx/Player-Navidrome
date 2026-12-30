#!/bin/bash
APP_DIR="/var/www/navidrome/web"

cd "$APP_DIR" || exit 1
source venv/bin/activate || exit 1
set -a
source .env || exit 1
set +a

# Batalkan sebelum mematikan proses lama jika .env atau zones.ini belum benar
python -c "import app" || exit 1

echo "Restarting Player Navidrome..."

# 1. Hanya matikan port 7777
sudo fuser -k 7777/tcp || true
sleep 1

# 2. Jalankan Gunicorn
gunicorn --workers 4 --threads 2 --bind 127.0.0.1:7777 --daemon app:app

# 3. Refresh Nginx
sudo nginx -t && sudo systemctl restart nginx
