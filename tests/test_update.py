# Updates against a small local server, nothing is downloaded from the internet: python tests/test_update.py
import hashlib, http.server, json, os, sys, tempfile, threading
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app')); import update as u
new = os.urandom(3_000_000); release = {}; out = tempfile.mkdtemp(prefix='relight é ')
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self): b = new if self.path == '/exe' else json.dumps(release).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); base = f'http://127.0.0.1:{s.server_port}'; u.API = base+'/api'
def publish(tag, sha=hashlib.sha256(new).hexdigest()): release.update(tag_name=tag, assets=[dict(name='Relight.exe', size=len(new), digest=sha and 'sha256:'+sha, browser_download_url=base+'/exe')])
def fails(f):
    try: f()
    except OSError: return True
publish('v'+u.VERSION); assert u.find_update() is None; publish('v0.9.9'); assert u.find_update() is None, 'never go back to an older version'
assert u.number('v1.10.0') > u.number('1.9.9'); publish('v99.0.0'); found = u.find_update(); assert found['version'] == '99.0.0'
u.EXE = os.path.join(out, 'Relight.exe'); open(u.EXE, 'wb').write(b'old'); seen = []
publish('v99.0.0', '0'*64); assert fails(lambda: u.install(u.find_update(), seen.append)) and open(u.EXE, 'rb').read() == b'old' and os.listdir(out) == ['Relight.exe'], 'a damaged download must change nothing'
publish('v99.0.0', None); assert fails(u.find_update), 'no checksum, no update'
u.install(found, seen.append); assert open(u.EXE, 'rb').read() == new and seen[-1] == 1 and os.listdir(out) == ['Relight.exe']
s.shutdown(); s.server_close(); assert fails(u.find_update), 'offline must be an ordinary error'
u.SETTINGS = os.path.join(out, 'a', 'settings.json'); assert u.load_settings()['check_updates']; u.save_settings({'check_updates': False}); assert not u.load_settings()['check_updates']
open(u.SETTINGS, 'w').write('{broken'); assert u.load_settings()['check_updates']; print('updates ok')
