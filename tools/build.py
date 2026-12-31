# Builds the version to share, nothing to install for others: python tools/build.py  ->  dist/Relight.exe
# and dist/update-<base>.zip, the light update: only the code, for those who have the same Python, libraries, models and launcher. Put both in the release.
# python tools/build.py test  ->  dist/Relight Test.exe, installed apart from the real one
import glob, hashlib, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PY = sys.base_prefix; SITE = os.path.join(sys.prefix, 'Lib', 'site-packages'); WIN = os.environ['SystemRoot']; SYS = os.path.join(WIN, 'System32')
assert sys.version_info[:2] == (3, 10) and sys.prefix != PY, 'run this with the Python 3.10 of the virtual environment'
TMP = os.path.join(ROOT, 'dist', 'build'); D = os.path.join(TMP, 'Relight'); P = os.path.join(D, 'python'); NAME = 'Relight Test' if 'test' in sys.argv[1:] else 'Relight'; without = lambda *n: shutil.ignore_patterns('__pycache__', *n)
if os.path.exists(TMP): shutil.rmtree(TMP)
os.makedirs(P)
for f in ('python.exe', 'pythonw.exe', 'python3.dll', 'python310.dll', 'LICENSE.txt'): shutil.copy(os.path.join(PY, f), P)
for f in ('msvcp140.dll', 'msvcp140_1.dll', 'vcruntime140.dll', 'vcruntime140_1.dll'): shutil.copy(os.path.join(SYS, f), P)      # missing on a fresh Windows
shutil.copytree(os.path.join(PY, 'DLLs'), os.path.join(P, 'DLLs'), ignore=without('_test*', '*.pdb')); shutil.copytree(os.path.join(PY, 'tcl'), os.path.join(P, 'tcl'), ignore=without('demos', '*.lib'))
shutil.copytree(os.path.join(PY, 'Lib'), os.path.join(P, 'Lib'), ignore=without('site-packages', 'test', 'tests', 'idlelib', 'ensurepip', 'lib2to3', 'turtledemo'))
for n in sorted(os.listdir(SITE)):
    if os.path.isdir(os.path.join(SITE, n)) and n.split('-')[0] in ('numpy', 'numpy.libs', 'PIL', 'pillow', 'pillow.libs', 'cv2', 'opencv_python_headless', 'onnxruntime', 'onnxruntime_directml'):
        shutil.copytree(os.path.join(SITE, n), os.path.join(P, 'Lib', 'site-packages', n), ignore=without('tests', '*.lib', '*.pyi', 'opencv_videoio_ffmpeg*', 'direct_url.json', *(('transformers', 'quantization', 'tools', 'datasets', 'backend') if n == 'onnxruntime' else ())))
with open(os.path.join(P, 'python310._pth'), 'w') as f: f.write('Lib\nDLLs\nLib\\site-packages\n..\\app\n')      # ignore any other Python on the PC
A = os.path.join(D, 'app'); os.makedirs(os.path.join(A, 'model')); shutil.copytree(os.path.join(ROOT, 'app', 'fonts'), os.path.join(A, 'fonts'))
for f in ('window.py', 'widgets.py', 'engine.py', 'depth.py', 'update.py', 'relight.ico', 'model/model.onnx', 'model/faces.onnx', 'model/faces_LICENSE.txt', 'model/upscale.onnx', 'model/upscale_LICENSE.txt'): shutil.copy(os.path.join(ROOT, 'app', f), os.path.join(A, f))
apache = [os.path.join(r, f) for r, _, l in os.walk(SITE) for f in l if f.upper() == 'LICENSE.APACHE']; shutil.copy(apache[0], os.path.join(A, 'model', 'LICENSE.txt'))      # license of the depth model
base = hashlib.sha256()
for f in sorted(glob.glob(os.path.join(glob.escape(P), '**'), recursive=True)+glob.glob(os.path.join(glob.escape(A), 'model', '*'))+[os.path.join(ROOT, 'tools', 'launcher.cs')]):
    if os.path.isfile(f):
        with open(f, 'rb') as g: base.update((os.path.relpath(f, TMP)+hashlib.sha256(g.read()).hexdigest()).encode())
base = base.hexdigest()[:12]
with open(os.path.join(D, 'base.txt'), 'w') as f: f.write(base)
L = os.path.join(TMP, 'light'); shutil.copytree(A, L, ignore=without('model')); [os.remove(f) for f in glob.glob(os.path.join(ROOT, 'dist', 'update-*.zip'))]; light = shutil.make_archive(os.path.join(ROOT, 'dist', 'update-'+base), 'zip', L)
z = shutil.make_archive(D, 'zip', TMP, 'Relight'); S = os.path.join(TMP, 'launcher.cs'); exe = os.path.join(ROOT, 'dist', NAME+'.exe')
with open(z, 'rb') as f: version = hashlib.sha256(f.read()).hexdigest()[:12]
with open(os.path.join(ROOT, 'app', 'update.py'), encoding='utf8') as f: number = re.search(r"^VERSION = '([\d.]+)'", f.read(), re.M)[1]
with open(os.path.join(ROOT, 'tools', 'launcher.cs'), encoding='utf8') as f, open(S, 'w', encoding='utf-8-sig') as g: g.write(f.read().replace('@VERSION@', version).replace('@NUMBER@', number).replace('@NAME@', NAME))
CSC = os.path.join(WIN, 'Microsoft.NET', 'Framework64', 'v4.0.30319', 'csc.exe')      # compiler shipped with Windows
subprocess.run([CSC, '/nologo', '/target:winexe', '/platform:x64', '/optimize', '/win32icon:'+os.path.join(ROOT, 'app', 'relight.ico'), '/resource:'+z+',relight.zip', *('/resource:'+os.path.join(ROOT, 'app', 'fonts', f'BricolageGrotesque-{n}.ttf')+','+n for n in ('Regular', 'SemiBold')), '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', '/out:'+exe, S], check=True)
shutil.rmtree(TMP); print(exe, version, os.path.getsize(exe)//10**6, 'MB'); print(light, os.path.getsize(light)//1000, 'kB')
