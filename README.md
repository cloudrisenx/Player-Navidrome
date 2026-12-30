# Player Navidrome

Player Navidrome is a web app that plays music from a [Navidrome](https://www.navidrome.org/) library in several rooms or areas ("zones"). Each zone has its own queue, its own MPD process and its own Snapcast server, and is controlled by one Navidrome user. The number and names of the zones are configurable.

![Player with the library, the queue and room mode](docs/screenshots/player.png)

The user interface is in Indonesian.

## Features

- Two playback modes:
  - **Device** ("Device ini"): the browser streams the song from Navidrome and plays it itself.
  - **Room** ("Ruangan"): the browser is a remote control. The server plays the queue through the MPD process of the zone.
- Library list, album list and search, read from Navidrome.
- Queue with shuffle, repeat and seek. In room mode the queue is refilled when it is close to the end.
- Playlists per user, stored as JSON files. Users can view and play the playlists of other zones, but not change them.
- Announcements: an admin uploads an audio file or types a text. Music in all zones is paused, open browser tabs play the announcement, and the paused zones continue afterwards.
- Every zone can be heard through Snapcast clients, through the Snapweb page, or as an MP3 stream.
- Login uses the Navidrome accounts. The app has no user database of its own.

## Architecture

```mermaid
flowchart LR
    browser[Browser]
    speakers[Snapcast clients]
    subgraph server[App container or Linux server]
        nginx["Nginx :80"]
        flask["Flask + Gunicorn :7777"]
        files[("JSON files:<br/>playlists, queues,<br/>announcement state")]
        subgraph zone["One set per zone (n = 0, 1, 2, ...)"]
            mpd["MPD :6600+n"]
            snap["Snapserver :1750+n<br/>Snapweb :1780+n"]
        end
    end
    navidrome["Navidrome :4533"]
    edge["Microsoft Edge TTS"]

    browser -->|"/music/"| nginx --> flask
    flask --> files
    flask -->|control| mpd
    flask -->|login, library| navidrome
    flask -->|announcement text| edge
    browser -->|"device mode audio, covers"| navidrome
    mpd -->|song stream| navidrome
    mpd -->|FIFO| snap
    snap --> speakers
    browser -->|"Join Audio"| snap
```

| File | Purpose |
| --- | --- |
| `app.py` | Flask app: login, Navidrome proxy, playlists, queue, MPD control, announcements |
| `config.py` | Reads the environment and `zones.ini` |
| `generate_configs.py` | Writes the MPD, Snapserver and Nginx configuration for all zones |
| `entrypoint.sh` | Container start: generate the configuration, start the services, start Gunicorn |
| `setup_mpd_users.sh`, `setup_snapserver.sh`, `setup_nginx.sh`, `run.sh` | Installation without Docker |
| `static/`, `templates/` | User interface |
| `compres.py` | Optional: re-encodes `music/` to 128 kbps MP3 in `music_compressed/` |
| `cekdupe.py` | Optional: finds MP3 files with the same artist and title below the current folder and asks which to delete |

## Requirements

- Docker with Docker Compose, or Ubuntu 22.04 with systemd for the installation without Docker
- Music files that Navidrome can read
- Internet access on the server for text-to-speech, and in the browser for the icon and web font files (unpkg.com, Google Fonts)

## Quick start

```bash
git clone <repository URL> player-navidrome
cd player-navidrome
cp .env.example .env
cp zones.example.ini zones.ini
```

1. Set `SECRET_KEY` in `.env`. Generate a value with:

   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

2. Edit `zones.ini`. The example describes the fictional Grand Pines Hotel.
3. Put music files in `music/`.
4. Start the containers:

   ```bash
   docker compose up -d --build
   ```

5. Open <http://localhost:4533/> and create the Navidrome admin account.
6. In Navidrome, create one user per zone. The username must match the section name in `zones.ini`.
7. Open <http://localhost/music/> (with the slash at the end) and log in with one of these users.

Logs: `docker compose logs -f player`. After a change to `.env` or `zones.ini`, run `docker compose up -d --force-recreate`.

## Configuration

Settings in `.env`:

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `SECRET_KEY` | yes | none | Signs the login session. At least 32 characters; the app does not start without it. |
| `ADMIN_USERS` | no | `admin` | Navidrome usernames, separated by commas, who may broadcast announcements. |
| `BASE_PATH` | no | `/music` | Path of the app in the browser. One path segment. |
| `NAVIDROME_URL` | no | `http://navidrome:4533` | Navidrome address for the Flask app and MPD. Without Docker, use `http://127.0.0.1:4533`. |

`ZONES_FILE` can be set in the environment of the Python scripts to read a zone file other than `zones.ini`. Docker Compose does not pass it on.

### Zones

`zones.ini` has one section per zone. The section name is the Navidrome username, `name` is the label in the user interface:

```ini
[lobby]
name = Lobby
```

The ports follow the order of the sections, starting at 0:

| Port | Use | Reachable from the network |
| --- | --- | --- |
| 80 | Nginx, user interface | yes |
| 4533 | Navidrome | yes |
| 6600 + n | MPD control | no, localhost only |
| 7777 | Gunicorn | no, localhost only |
| 8000 + n | MPD web stream (MP3) | yes |
| 1750 + n | Snapcast clients | yes |
| 1780 + n | Snapweb page and Snapcast control | yes |

To add a zone:

1. Add a section at the **end** of `zones.ini`. Removing or reordering sections moves the ports of the zones after it.
2. Create a Navidrome user with the same name.
3. Docker: with more than 13 zones, extend the three port ranges in `docker-compose.yml`. Then run `docker compose up -d --force-recreate`.
4. Without Docker: run the three setup scripts and `run.sh` again.

The maximum is 30 zones, because the port ranges would overlap. To connect a speaker, start a Snapcast client with the port of the zone, for example `snapclient -h <server> -p 1750` for the first zone.

## Installation without Docker

The scripts expect the project in `/var/www/navidrome/web`, the music in `/var/www/navidrome/music`, and a running Navidrome. `setup_nginx.sh` replaces the default Nginx site; it saves a backup first.

```bash
sudo apt-get install mpd nginx python3-venv ffmpeg
cd /var/www/navidrome/web
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env              # set SECRET_KEY and NAVIDROME_URL
cp zones.example.ini zones.ini    # edit the zones

sudo bash setup_mpd_users.sh
sudo bash setup_snapserver.sh
sudo bash setup_nginx.sh
bash run.sh
```

`run.sh` starts Gunicorn in the background. It does not start again by itself after a reboot.

## Development and tests

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
```

The tests use `zones.example.ini` and need no Navidrome or MPD. GitHub Actions runs them on every pull request.

## Known limits

- Announcements play in open browser tabs only, not on the Snapcast speakers. The speakers are paused during the announcement.
- Paused zones continue when the announcement ends in the browser tab of an admin. If no admin tab is open, they stay paused.
- Text-to-speech uses one fixed Indonesian voice.
- A Navidrome user without a section in `zones.ini` controls the first zone.
- The browser expects Navidrome on port 4533 of the same host name, with the same protocol as the page.
- The Snapweb paths under `/snapweb/<zone>/` in Nginx select the zone from the `Referer` header. Browsers do not send this header for WebSocket connections, so these paths always reach the first zone. The "Join Audio" button opens the Snapweb port directly and is not affected.
- In the container, MPD and Snapserver are not restarted if they crash. Restart the container.

## Security notes

- Use the app on a trusted network. The MPD streams, the Snapweb pages (including Snapcast volume control) and uploaded announcement files can be opened without a login.
- There is no HTTPS and no limit on login attempts. Put a reverse proxy with both in front of it if the network is not trusted.
- The login session holds a Navidrome API token, not the password. The token is valid until the password changes. It is readable in the browser and also appears in the stream addresses that MPD stores and logs.
- The text of text-to-speech announcements is sent to Microsoft.
- Everything in the app container runs as root, except MPD.

## License

No license has been chosen yet.
