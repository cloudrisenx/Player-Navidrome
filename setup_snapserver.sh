#!/bin/bash
# Jalankan sebagai root. Daftar zona diambil dari zones.ini.
cd "$(dirname "$0")" || exit 1
zones=$(python3 -c "import config; print(*config.USER_CONFIGS)") || exit 1

echo "=== 1. Mengecek & Menginstall Snapserver ==="
apt-get update
apt-get install -y snapserver unzip wget

# --- PERBAIKAN: Pastikan User snapserver ada ---
if ! id "snapserver" &>/dev/null; then
    echo "User snapserver tidak ditemukan, membuat user baru..."
    useradd -r -M -s /usr/sbin/nologin snapserver
fi

echo "=== 2. Memastikan Snapweb (Web UI) Terpasang ==="
rm -rf /usr/share/snapserver/snapweb
mkdir -p /usr/share/snapserver/snapweb
snapweb_zip=$(mktemp)
wget -q -O "$snapweb_zip" https://github.com/badaix/snapweb/releases/latest/download/snapweb.zip
unzip -q -o "$snapweb_zip" -d /usr/share/snapserver/snapweb/
rm "$snapweb_zip"

# --- PERBAIKAN: Beri izin akses folder web ke user mpd agar bebas hambatan ---
chown -R mpd:audio /usr/share/snapserver

echo "=== 3. Membersihkan Master Snapserver Lama ==="
systemctl stop snapserver
systemctl disable snapserver
rm -f /etc/systemd/system/snapserver.service
rm -f /etc/snapserver.conf

python3 generate_configs.py snapserver || exit 1

for user in $zones; do
    echo "Menyiapkan Snapserver Mandiri: $user..."

    chown mpd:audio /etc/snapserver_$user.conf

    cat <<EOF | tee /etc/systemd/system/snapserver-$user.service > /dev/null
[Unit]
Description=Snapcast server khusus $user
After=network.target sound.target mpd-$user.service
Wants=mpd-$user.service

[Service]
ExecStart=/usr/bin/snapserver -c /etc/snapserver_$user.conf
User=mpd
Group=audio
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

    systemctl daemon-reload
    systemctl enable snapserver-$user
    systemctl restart snapserver-$user
done

echo "Selesai. Periksa status dengan: systemctl status 'snapserver-*'"
