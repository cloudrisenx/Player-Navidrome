#!/bin/bash
# Jalankan sebagai root. Daftar zona diambil dari zones.ini.
cd "$(dirname "$0")" || exit 1
zones=$(python3 -c "import config; print(*config.USER_CONFIGS)") || exit 1

echo "=== 1. Menulis konfigurasi MPD ==="
python3 generate_configs.py mpd || exit 1

for user in $zones; do
    echo "Sedang memproses zona: $user..."

    # 2. Buat folder database khusus agar tidak bentrok
    mkdir -p "/var/lib/mpd/$user/playlists"
    chown -R mpd:audio "/var/lib/mpd/$user"

    # 3. Buat Pipa Suara (FIFO) untuk Snapcast
    rm -f "/tmp/snapfifo_$user"
    mkfifo "/tmp/snapfifo_$user"
    chown mpd:audio "/tmp/snapfifo_$user"
    chmod 666 "/tmp/snapfifo_$user"

    # 4. Tulis Service Systemd agar auto-start saat Ubuntu restart
    cat <<EOF > "/etc/systemd/system/mpd-$user.service"
[Unit]
Description=Music Player Daemon khusus $user
After=network.target sound.target

[Service]
ExecStart=/usr/bin/mpd --no-daemon /etc/mpd_$user.conf
User=mpd
Group=audio
Restart=always

[Install]
WantedBy=multi-user.target
EOF

    # 5. Aktifkan dan jalankan!
    systemctl daemon-reload
    systemctl enable "mpd-$user"
    systemctl restart "mpd-$user"
done

echo "Selesai. Periksa status dengan: systemctl status 'mpd-*'"
