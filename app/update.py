# Settings file, and updates from the GitHub releases
import hashlib, json, os, subprocess
VERSION = '1.2.0'
API = 'https://api.github.com/repos/Saadious/relight/releases/latest'
NAME, EXE = os.environ.get('RELIGHT_NAME', 'Relight'), os.environ.get('RELIGHT_EXE')      # given by the launcher; no EXE when started from the source code
SETTINGS = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), NAME, 'settings.json')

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
    """Newer release as dict(version, url, size, sha256), or None if this one is the latest."""
    d = json.loads(b''.join(fetch(API)))
    if number(d['tag_name']) <= number(VERSION): return None
    a = next(a for a in d['assets'] if a['name'] == 'Relight.exe'); kind, _, sha = (a.get('digest') or '').partition(':')
    if kind != 'sha256' or not sha: raise OSError('the update has no checksum')
    return dict(version=d['tag_name'].lstrip('v'), url=a['browser_download_url'], size=a['size'], sha256=sha)

def install(u, progress):
    """Download the new exe next to the current one, check it, then swap them. The old one stays in place if anything fails."""
    part = EXE+'.part'; h = hashlib.sha256(); n = 0
    try:
        with open(part, 'wb') as f:
            for b in fetch(u['url']): f.write(b); h.update(b); n += len(b); progress(min(1, n/u['size']))
        if h.hexdigest() != u['sha256']: raise OSError('the download is damaged, please try again')
        os.replace(part, EXE)
    finally:
        if os.path.exists(part): os.remove(part)

def restart(): subprocess.Popen([EXE], cwd=os.path.dirname(EXE))
