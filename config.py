"""Konfigurasi: .env untuk rahasia dan alamat, zones.ini untuk daftar zona."""
import configparser
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Diperiksa di app.py: tidak ada nilai bawaan.
SECRET_KEY = os.environ.get('SECRET_KEY', '')

NAVIDROME_URL = os.environ.get('NAVIDROME_URL', 'http://navidrome:4533').rstrip('/')

# Alamat aplikasi di Nginx: http://host/music/
BASE_PATH = '/' + os.environ.get('BASE_PATH', '/music').strip('/')
if not re.fullmatch(r'/[A-Za-z0-9_-]+', BASE_PATH):
    raise RuntimeError("BASE_PATH must be one path segment, for example /music.")

# Username Navidrome yang boleh menyiarkan pengumuman.
ADMIN_USERS = {u.strip().lower() for u in os.environ.get('ADMIN_USERS', 'admin').split(',') if u.strip()}

ZONES_FILE = os.environ.get('ZONES_FILE', os.path.join(BASE_DIR, 'zones.ini'))


def load_zones(path):
    """Baca zones.ini. Urutan bagian menentukan port tiap zona."""
    parser = configparser.ConfigParser(interpolation=None)
    if not parser.read(path, encoding='utf-8'):
        raise RuntimeError(f"{path} not found. Copy zones.example.ini to zones.ini and edit it.")
    names = parser.sections()
    # Lebih dari 30 zona membuat port 1750+n bertabrakan dengan 1780+n.
    if not 1 <= len(names) <= 30:
        raise RuntimeError(f"{path} must define between 1 and 30 zones.")
    zones = {}
    for idx, username in enumerate(names):
        label = parser[username].get('name', username.capitalize())
        # Nilai ini masuk ke path file, perintah shell, dan URL sumber Snapserver.
        if not re.fullmatch(r'[a-z0-9_-]+', username):
            raise RuntimeError(f"Zone [{username}]: use only a-z, 0-9, '_' and '-'.")
        if not re.fullmatch(r'[^&#%\n]+', label):
            raise RuntimeError(f"Zone [{username}]: name must be one line without '&', '#' or '%'.")
        zones[username] = {
            'mpd_port': 6600 + idx,
            'stream_port': 8000 + idx,
            'snap_stream_port': 1750 + idx,
            'snap_http_port': 1780 + idx,
            'snap_stream': label,
        }
    return zones


# Format: 'username': {port..., 'snap_stream': nama tampilan}
USER_CONFIGS = load_zones(ZONES_FILE)
DEFAULT_ZONE = next(iter(USER_CONFIGS))
