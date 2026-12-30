import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ['SECRET_KEY'] = 'test-only-key-' + 'x' * 32
os.environ['ADMIN_USERS'] = 'admin'
os.environ['ZONES_FILE'] = os.path.join(ROOT, 'zones.example.ini')

import app as player
import config


class AppTest(unittest.TestCase):
    def setUp(self):
        self.client = player.app.test_client()

    def login(self, username, ok=True):
        reply = mock.Mock()
        reply.json.return_value = {'subsonic-response': {'status': 'ok' if ok else 'failed'}}
        with mock.patch.object(player.requests, 'get', return_value=reply):
            return self.client.post('/login', data={'username': username, 'password': 'hunter2-secret'})

    def test_api_needs_login(self):
        self.assertEqual(self.client.get('/api/playlists').status_code, 401)
        self.login('lobby', ok=False)
        self.assertEqual(self.client.get('/api/playlists').status_code, 401)

    def test_username_cannot_be_a_path(self):
        self.login('../lobby')
        self.assertEqual(self.client.get('/api/playlists').status_code, 401)

    def test_session_does_not_hold_the_password(self):
        self.login('lobby')
        with self.client.session_transaction() as session:
            self.assertNotIn('hunter2-secret', json.dumps(dict(session)))

    def test_only_admins_can_broadcast(self):
        self.login('lobby')
        for route in ('upload', 'delete', 'clear', 'tts', 'trigger'):
            self.assertEqual(self.client.post(f'/api/{route}_interrupt', json={}).status_code, 403, route)
        self.login('admin')
        self.assertEqual(self.client.post('/api/trigger_interrupt', json={}).status_code, 400)

    def test_outlet_playlists_only_for_known_zones(self):
        self.login('lobby')
        self.assertEqual(self.client.get('/api/outlet/playlists?user=pool').status_code, 200)
        self.assertEqual(self.client.get('/api/outlet/playlists?user=../other/file').status_code, 404)
        self.assertEqual(self.client.get('/api/outlet/playlist/get?user=../other/file&name=x').status_code, 404)

    def test_song_id_stays_inside_the_stream_url(self):
        with player.app.test_request_context():
            player.session.update(username='lobby', token='t', salt='s')
            url = player.stream_url('1\nkill&u=other')
        self.assertIn('id=1%0Akill%26u%3Dother&u=lobby', url)

    def test_second_broadcast_keeps_zones_to_resume(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(player, 'INTERRUPT_FILE', os.path.join(folder, 'state.json')), \
                mock.patch.object(player, 'MPDClient') as client:
            client.return_value.status.return_value = {'state': 'play'}
            player.start_interrupt('a.mp3')
            client.return_value.status.return_value = {'state': 'pause'}
            player.start_interrupt('b.mp3')
            state = player.get_interrupt_state()
        self.assertEqual(state['filename'], 'b.mp3')
        self.assertEqual(state['resume_ports'], [6600, 6601, 6602, 6603])


class ZonesTest(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'zones.ini')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
            return config.load_zones(path)

    def test_ports_follow_the_order(self):
        zones = self.load('[one]\n[two]\nname = Room "2"\n')
        self.assertEqual(zones['one']['snap_stream'], 'One')
        self.assertEqual(zones['two'], {'mpd_port': 6601, 'stream_port': 8001, 'snap_stream_port': 1751,
                                        'snap_http_port': 1781, 'snap_stream': 'Room "2"'})

    def test_unsafe_or_missing_zones_are_rejected(self):
        for text in ('', "[a'; reboot]\n", '[../a]\n', '[Upper]\n', '[a]\nname = x&codec=y\n'):
            with self.subTest(text), self.assertRaises(RuntimeError):
                self.load(text)
        with self.assertRaises(RuntimeError):
            config.load_zones('does-not-exist.ini')


if __name__ == '__main__':
    unittest.main()
