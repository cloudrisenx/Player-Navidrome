#!/bin/bash
# Jalankan sebagai root. Mengganti site default Nginx; daftar zona diambil dari zones.ini.
cd "$(dirname "$0")" || exit 1

# BASE_PATH dari .env
set -a
source .env || exit 1
set +a

NGINX_CONF="/etc/nginx/sites-available/default"
BACKUP_CONF="$NGINX_CONF.backup.$(date +%F_%H-%M-%S)"

echo "=== 1. Mem-backup konfigurasi Nginx saat ini ==="
cp "$NGINX_CONF" "$BACKUP_CONF" || exit 1
echo "Backup tersimpan di: $BACKUP_CONF"

echo "=== 2. Membuat file konfigurasi Nginx baru ==="
python3 generate_configs.py nginx || exit 1

echo "=== 3. Mengecek dan me-reload Nginx ==="
if nginx -t; then
    systemctl reload nginx
    echo "Selesai. Nginx diperbarui."
else
    echo "ERROR: melakukan rollback..."
    cp "$BACKUP_CONF" "$NGINX_CONF"
    systemctl reload nginx
    exit 1
fi
