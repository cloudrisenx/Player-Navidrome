<div align="center">
  <img src="static/icon.svg" alt="Player Navidrome icon" width="96">
  <h1>Player Navidrome</h1>
  <p><strong>One Navidrome library, different music in every room.</strong></p>
  <p>A web app that plays music from a <a href="https://www.navidrome.org/">Navidrome</a> library in several rooms or areas ("zones"). Each zone has its own queue and speakers, and one Navidrome user controls it.</p>

  <p>
    <img src="https://img.shields.io/badge/audio-MPD%20%2B%20Snapcast-17a84b?style=flat-square" alt="Audio: MPD and Snapcast">
    <img src="https://img.shields.io/badge/runs%20on-Docker%20Compose-333?style=flat-square&logo=docker&logoColor=white" alt="Runs on Docker Compose">
    <a href="https://github.com/cloudrisenx/Player-Navidrome/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/cloudrisenx/Player-Navidrome/ci.yml?branch=main&style=flat-square&label=CI" alt="CI status"></a>
  </p>

  <p>
    <a href="#screenshots">Screenshots</a> ·
    <a href="#installation">Installation</a> ·
    <a href="#installation-without-docker">Without Docker</a> ·
    <a href="#security-notes">Security</a>
  </p>
</div>

<p align="center">
  <img src="docs/screenshots/desktop-library.png" alt="Song list on a computer in room mode, with the zone's playlists in the sidebar and the playing song in the player bar" width="100%">
</p>

## Why Player Navidrome

Navidrome streams music to the device that opens it. A lobby, a restaurant and a pool need something else: music that comes from the speakers in the room, chosen per room, and that does not depend on an open browser.

| | Device mode ("Device ini") | Room mode ("Ruangan") |
| --- | --- | --- |
| Sound comes out of | The phone or computer with the page open | The Snapcast speakers of the zone |
| Played by | The browser, straight from Navidrome | The zone's MPD process on the server |
| The browser is | The player | A remote control |
| After closing the page | The music stops | The loaded songs keep playing, up to 50 |

## Table of contents

- [Why Player Navidrome](#why-player-navidrome)
- [Features](#features)
- [Screenshots](#screenshots)
- [How it works](#how-it-works)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Development](#development)
- [Notes](#notes)
- [License](#license)
- [Acknowledgements](#acknowledgements)

## Features

**Listening**
- **Library:** song list, album list and search, read from Navidrome.
- **Queue:** shuffle, repeat and seek, with songs added after the current one. In room mode the queue is refilled when it is close to the end, as long as a page of the zone is open.
- **Playlists:** each user has their own, stored as JSON files. Add songs one by one or as a range from the list on screen.

**Rooms**
- **Zones:** 1 to 30, named in one file. Each has its own queue and speakers.
- **Other zones' playlists:** users can view and play them, but not change them.
- **Three ways to hear a zone:** Snapcast clients, the Snapweb page in a browser (**Join Audio**), or an MP3 stream.

**Announcements**
- **Audio file or text:** an admin uploads a recording, or types a text that is read aloud.
- **Music makes room:** music in all zones is paused, open browser tabs play the announcement, and the paused zones continue afterwards. See [Known limits](#known-limits).

**Accounts**
- **Navidrome logins:** the app has no user database of its own.

## Screenshots

The screenshots show the example zones of the fictional Grand Pines Hotel. The songs are generated tones with made-up names and covers.

<p align="center">
  <img src="docs/screenshots/desktop-albums.png" alt="Album covers in a grid" width="49%">
  <img src="docs/screenshots/desktop-queue.png" alt="Queue panel of the zone, open over the song list" width="49%">
</p>

<p align="center">
  <img src="docs/screenshots/desktop-playlists.png" alt="Four playlists of the Lobby zone" width="49%">
  <img src="docs/screenshots/desktop-announcement.png" alt="Window where an admin types a text announcement for all devices" width="49%">
</p>

<p align="center">
  <img src="docs/screenshots/phone-login.png" alt="Login page on a phone" width="32%">
  <img src="docs/screenshots/phone-menu.png" alt="Menu on a phone, with the zone's playlists" width="32%">
  <img src="docs/screenshots/phone-playlists.png" alt="Playlists on a phone while a song plays" width="32%">
</p>

## How it works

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

## Installation

You need:

- [Docker](https://docs.docker.com/get-docker/) with Compose. For Ubuntu 22.04 without Docker, see [Installation without Docker](#installation-without-docker).
- Music files that Navidrome can read.
- Internet access on the server for text-to-speech, and in the browser for the icons and fonts (unpkg.com, Google Fonts).

1. Get the code and make the two settings files:

   ```bash
   git clone https://github.com/cloudrisenx/Player-Navidrome.git
   cd Player-Navidrome
   cp .env.example .env
   cp zones.example.ini zones.ini
   ```

2. Set `SECRET_KEY` in `.env`. Generate a value with:

   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Edit `zones.ini`. The example has four zones: Lobby, Restaurant, Pool and Meeting Room.
4. Put music files in `music/`, then start the containers:

   ```bash
   docker compose up -d --build
   ```

5. Open <http://localhost:4533/> and create the Navidrome admin account.
6. In Navidrome, create one user per zone. The username must match the section name in `zones.ini`.
7. Open <http://localhost/music/> (with the slash at the end) and log in with one of these users.

### Installation without Docker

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

## Usage

The interface is in Indonesian. The names in bold are its labels.

| To… | Do this |
| --- | --- |
| **Play in the room** | Click **DEVICE INI** (This device) in the player bar so that it shows **RUANGAN** (Room), then pick a song. |
| **Listen in the browser to what a room plays** | In room mode, click **Join Audio** and choose the zone. |
| **Connect a speaker** | Run `snapclient -h <server> -p 1750` for the first zone, port 1751 for the second, and so on. |
| **Make a playlist** | Open **Library Saya** (My library), then **Buat Playlist Baru** (New playlist). |
| **Play another zone's playlist** | Open **Outlet Play** and choose the zone. |
| **Make an announcement** | Log in as a user listed in `ADMIN_USERS`, then choose **Upload Audio** or **Siaran TTS** (Text broadcast). |
| **Read the logs** | `docker compose logs -f player` |
| **Apply a change to `.env` or `zones.ini`** | `docker compose up -d --force-recreate` |

## Configuration

Settings in `.env`:

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `SECRET_KEY` | yes | none | Signs the login session. At least 32 characters; the app does not start without it. |
| `ADMIN_USERS` | no | `admin` | Navidrome usernames, separated by commas, who may broadcast announcements. |
| `BASE_PATH` | no | `/music` | Path of the app in the browser. One path segment. |
| `NAVIDROME_URL` | no | `http://navidrome:4533` | Navidrome address for the Flask app and MPD. Without Docker, use `http://127.0.0.1:4533`. |

`ZONES_FILE` can be set in the environment of the Python scripts to read a zone file other than `zones.ini`. Docker Compose does not pass it on.

### Zones and ports

`zones.ini` has one section per zone. The section name is the Navidrome username, `name` is the label in the interface:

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

The maximum is 30 zones, because the port ranges would overlap.

## Development

### Tests

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests
```

The tests use `zones.example.ini` and need no Navidrome or MPD. GitHub Actions runs them on every pull request.

### Project layout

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

## Notes

### Known limits

**Interface**
- On a phone held upright, song titles are cut off, and the queue button and the mode switch are below the edge of the screen. Turn the phone sideways to use them.
- The browser expects Navidrome on port 4533 of the same host name, with the same protocol as the page.

**Announcements**
- Announcements play in open browser tabs only, not on the Snapcast speakers. The speakers are paused during the announcement.
- Paused zones continue when the announcement ends in the browser tab of an admin. If no admin tab is open, they stay paused.
- Text-to-speech uses one fixed Indonesian voice.

**Zones and server**
- MPD gets at most 50 songs of the queue at a time. An open page loads the next ones, so without an open page a zone stops after those songs.
- A Navidrome user without a section in `zones.ini` controls the first zone.
- The Snapweb paths under `/snapweb/<zone>/` in Nginx select the zone from the `Referer` header. Browsers do not send this header for WebSocket connections, so these paths always reach the first zone. The **Join Audio** button opens the Snapweb port directly and is not affected.
- In the container, MPD and Snapserver are not restarted if they crash. Restart the container.

### Security notes

- Use the app on a trusted network. The MPD streams, the Snapweb pages (including Snapcast volume control) and uploaded announcement files can be opened without a login.
- There is no HTTPS and no limit on login attempts. Put a reverse proxy with both in front of it if the network is not trusted.
- The login session holds a Navidrome API token, not the password. The token is valid until the password changes. It is readable in the browser and also appears in the stream addresses that MPD stores and logs.
- The text of text-to-speech announcements is sent to Microsoft.
- Everything in the app container runs as root, except MPD.

## License

No license has been chosen yet.

## Acknowledgements

- [Navidrome](https://www.navidrome.org/) for the music library, and [MPD](https://www.musicpd.org/) for playback.
- [Snapcast](https://github.com/badaix/snapcast) and [Snapweb](https://github.com/badaix/snapweb) for synchronized speakers.
- [Flask](https://flask.palletsprojects.com/), [python-mpd2](https://github.com/Mic92/python-mpd2) and [edge-tts](https://github.com/rany2/edge-tts) in the web app.
- Icons: [Boxicons](https://boxicons.com/). Font: Inter.
