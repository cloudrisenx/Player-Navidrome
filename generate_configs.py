"""Buat konfigurasi MPD, Snapserver, dan Nginx dari zones.ini.

Tanpa argumen: semuanya, plus /run_services.sh (dipakai di Docker).
Dengan argumen mpd, snapserver, atau nginx: hanya bagian itu (dipakai setup_*.sh).
"""
import os
import sys
from urllib.parse import quote

import config

def build_mpd_config(username, mpd_port, http_port):
    return f"""music_directory    "/var/www/navidrome/music"
playlist_directory "/var/lib/mpd/{username}/playlists"
db_file            "/var/lib/mpd/{username}/tag_cache"
log_file           "/var/log/mpd/mpd_{username}.log"
pid_file           "/run/mpd/pid_{username}"
state_file         "/var/lib/mpd/{username}/state"
sticker_file       "/var/lib/mpd/{username}/sticker.sql"

# --- OPTIMASI BUFFER ANTI MACET ---
audio_buffer_size  "4096" 
buffer_before_play "10%"
metadata_to_use    "none"

input_cache {{
    size "16 MB"
}}

user               "mpd"
bind_to_address    "localhost"
port               "{mpd_port}"

input {{
    plugin "curl"
    timeout "120"
}}

audio_output {{
    type    "fifo"
    name    "Snapcast {username}"
    path    "/tmp/snapfifo_{username}"
    format  "48000:16:2"
    always_on "yes"
}}

audio_output {{
    type            "httpd"
    name            "Web Stream {username}"
    encoder         "lame"
    port            "{http_port}"
    bind_to_address "0.0.0.0"
    bitrate         "192"
    format          "44100:16:2"
}}
"""

def build_snapserver_config(username, stream_port, http_port, snap_stream_name):
    # datadir terpisah: tanpa ini semua Snapserver menulis server.json yang sama
    return f"""[server]
datadir = /var/lib/mpd/{username}

[stream]
port = {stream_port}
source = pipe:///tmp/snapfifo_{username}?name={quote(snap_stream_name)}&sampleformat=48000:16:2

[http]
enabled = true
bind_to_address = 0.0.0.0
port = {http_port}
doc_root = /usr/share/snapserver/snapweb

[tcp]
enabled = false
"""

def build_nginx_config():
    ports = {u: c['snap_http_port'] for u, c in config.USER_CONFIGS.items()}

    # Gabungkan referer map
    referer_str = "\n".join(f'    "~*/snapweb/{u}/" {p};' for u, p in ports.items())
    
    # Gabungkan routes
    routes_str = "\n".join(f"""    # --- SNAPWEB UI: {u} ---
    location /snapweb/{u}/ {{
        proxy_pass http://127.0.0.1:{p}/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }}""" for u, p in ports.items())

    return f"""# MAP Referer Browser ke Port HTTP Snapserver yang tepat
map $http_referer $snap_port {{
    default 1780;
{referer_str}
}}

server {{
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # --- 1. PLAYER NAVIDROME (Port 7777) ---
    location {config.BASE_PATH}/ {{
        proxy_pass http://127.0.0.1:7777;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Prefix {config.BASE_PATH};
        proxy_set_header SCRIPT_NAME {config.BASE_PATH};
        client_max_body_size 50M;
    }}

    # --- 2. PORTAL (ROOT) ---
    location / {{
        try_files $uri $uri/ =404;
    }}

    # --- GLOBAL WEBSOCKET & STREAM SNAPWEB ---
    location /jsonrpc {{
        proxy_pass http://127.0.0.1:$snap_port/jsonrpc;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }}
    location /stream {{
        proxy_pass http://127.0.0.1:$snap_port/stream;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }}

{routes_str}
}}
"""

def write_file(path, content):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"✅ Config dibuat: {path}")

def write_mpd():
    for username, u in config.USER_CONFIGS.items():
        write_file(f"/etc/mpd_{username}.conf", build_mpd_config(username, u['mpd_port'], u['stream_port']))

def write_snapserver():
    for username, u in config.USER_CONFIGS.items():
        write_file(f"/etc/snapserver_{username}.conf",
                   build_snapserver_config(username, u['snap_stream_port'], u['snap_http_port'], u['snap_stream']))

def write_nginx():
    write_file("/etc/nginx/sites-available/default", build_nginx_config())

def write_startup_script():
    commands = [
        "#!/bin/bash",
        "echo '=== Memulai Inisialisasi Layanan Background ==='",
        "mkdir -p /run/mpd",
        "chown -R mpd:audio /run/mpd",
        "mkdir -p /var/log/mpd",
        "chown -R mpd:audio /var/log/mpd",
    ]
    for username in config.USER_CONFIGS:
        commands.extend([
            f"echo 'Menjalankan MPD & Snapserver untuk zona: {username}...'",
            f"mkdir -p /var/lib/mpd/{username}/playlists",
            f"chown -R mpd:audio /var/lib/mpd/{username}",
            f"rm -f /tmp/snapfifo_{username}",
            f"mkfifo /tmp/snapfifo_{username}",
            f"chown mpd:audio /tmp/snapfifo_{username}",
            f"chmod 666 /tmp/snapfifo_{username}",
            f"/usr/bin/mpd --no-daemon /etc/mpd_{username}.conf &",
            f"/usr/bin/snapserver -c /etc/snapserver_{username}.conf &",
        ])
    commands.extend([
        "echo 'Menjalankan Nginx...'",
        "nginx -g 'daemon on;'",
        "echo '=== Seluruh layanan background sudah berjalan! ==='",
    ])
    write_file("/run_services.sh", "\n".join(commands) + "\n")

if __name__ == "__main__":
    parts = {'mpd': write_mpd, 'snapserver': write_snapserver, 'nginx': write_nginx}
    if len(sys.argv) == 1:
        for write in parts.values():
            write()
        write_startup_script()
    elif len(sys.argv) == 2 and sys.argv[1] in parts:
        parts[sys.argv[1]]()
    else:
        sys.exit("Usage: generate_configs.py [mpd|snapserver|nginx]")
