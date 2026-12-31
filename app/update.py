# Settings file, and updates from the GitHub releases
import glob, hashlib, json, os, shutil, subprocess, zipfile
VERSION = '1.2.1'
API = 'https://api.github.com/repos/Saadious/relight/releases/latest'
NAME, EXE = os.environ.get('RELIGHT_NAME', 'Relight'), os.environ.get('RELIGHT_EXE')      # given by the launcher; no EXE when started from the source code
SETTINGS = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), NAME, 'settings.json')

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # holds python, app, and app-1.2.3 for each light update
try:
    with open(os.path.join(HERE, 'base.txt')) as f: BASE = f.read().strip()      # which Python, libraries, models and launcher: a light update only fits the same ones
except OSError: BASE = None

def load_settings():
    s = {'check_updates': True, 'presets': []}
    try:
        with open(SETTINGS, encoding='utf8') as f: s.update(json.load(f))
    except (OSError, ValueError, TypeError): pass      # none yet, or damaged: start values
    return s

def save_settings(s):
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS+'.new', 'w', encoding='utf8') as f: json.dump(s, f, indent=1)
    os.replace(SETTINGS+'.new', SETTINGS)      # a crash while writing must not lose the presets

def number(v): return tuple(int(x) for x in v.lstrip('v').split('.'))

def fetch(url):
    """Content of a page, in blocks. With the curl of Windows: Python refuses GitHub on PCs that still hold expired certificates."""
    curl = os.path.join(os.environ['SystemRoot'], 'System32', 'curl.exe')
    with subprocess.Popen([curl, '-sSfL', '--connect-timeout', '10', '--speed-limit', '1', '--speed-time', '30', '-A', 'Relight', url], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as p:
        while b := p.stdout.read(1 << 20): yield b
        error = p.stderr.read().decode(errors='replace').strip()
    if p.returncode: raise OSError(error or f'curl error {p.returncode}')

def find_update():
    """Newer release as dict(version, url, size, sha256, light), or None if this one is the latest. light: only the code of the app, a few hundred kB."""
    d = json.loads(b''.join(fetch(API)))
    if number(d['tag_name']) <= number(VERSION): return None
    files = {a['name']: a for a in d['assets']}; light = files.get(f'update-{BASE}.zip'); a = light or files['Relight.exe']; kind, _, sha = (a.get('digest') or '').partition(':')
    if kind != 'sha256' or not sha: raise OSError('the update has no checksum')
    return dict(version=d['tag_name'].lstrip('v'), url=a['browser_download_url'], size=a['size'], sha256=sha, light=bool(light))

def install(u, progress):
    """Download the new exe next to the current one, or the new code, check it, then swap them. The old one stays in place if anything fails."""
    part = os.path.join(HERE, 'update.part') if u['light'] else EXE+'.part'; h = hashlib.sha256(); n = 0
    try:
        with open(part, 'wb') as f:
            for b in fetch(u['url']): f.write(b); h.update(b); n += len(b); progress(min(1, n/u['size']))
        if h.hexdigest() != u['sha256']: raise OSError('the download is damaged, please try again')
        if u['light']: unpack(part, u['version'])
        else: os.replace(part, EXE)
    finally:
        if os.path.exists(part): os.remove(part)

def unpack(z, version):
    """Code of a light update -> its own folder, then current.txt tells the launcher to start it."""
    name = 'app-'+version; d = os.path.join(HERE, name); now = os.path.dirname(os.path.abspath(__file__))
    for old in glob.glob(os.path.join(glob.escape(HERE), 'app-*')):
        if old != now: shutil.rmtree(old, ignore_errors=True)
    with zipfile.ZipFile(z) as f: f.extractall(d)
    with open(os.path.join(HERE, 'current.new'), 'w') as f: f.write(name)
    os.replace(os.path.join(HERE, 'current.new'), os.path.join(HERE, 'current.txt'))

def restart(): subprocess.Popen([EXE], cwd=os.path.dirname(EXE))
