# Drives the window, invisible and behind the others: python tests/test_window.py [depth]   (with "depth": really computes the depth map)
import os, sys, tempfile, time, ctypes, types, tkinter as tk, numpy as np, cv2
from ctypes import wintypes as wt
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app')); import window
up = window.update; up.SETTINGS = os.path.join(tempfile.mkdtemp(prefix='relight_'), 'settings.json'); checks = []; up.find_update = lambda: checks.append(1)      # neither the real settings nor the internet
out = tempfile.mkdtemp(prefix='relight_'); real = 'depth' in sys.argv; src = os.path.join(HERE, 'sample.webp'); original = open(src, 'rb').read(); print('screenshots in', out)
r = tk.Tk(); r.overrideredirect(True); a = window.App(r); r.attributes('-alpha', 0); r.geometry('1200x780+0+0'); r.lower(); errors = []; a.show_error = lambda e: errors.append(repr(e)); r.report_callback_exception = lambda t, e, tb: errors.append(repr(e))
def settle(s=50):
    t = time.time(); r.update()
    while a.busy or a.rendering or a.dirty and a.im is not None:
        assert time.time()-t < s, 'too long'; r.update(); time.sleep(.01)
    r.update(); assert not errors, errors
def picture(name, r=r):
    r.update(); u, g = ctypes.windll.user32, ctypes.windll.gdi32; w, h = r.winfo_width(), r.winfo_height()
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = ctypes.c_void_p
    hw = wt.HWND(int(r.wm_frame(), 16)); dc = ctypes.c_void_p(u.GetDC(hw)); m = ctypes.c_void_p(g.CreateCompatibleDC(dc)); b = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, h)); g.SelectObject(m, b); u.PrintWindow(hw, m, 2)
    e = (ctypes.c_int32*10)(40, w, -h, 1 | 32 << 16); d = np.zeros((h, w, 4), np.uint8); g.GetDIBits(m, b, 0, h, d.ctypes.data_as(ctypes.c_void_p), e, 0); print(name, 'brightness', d[..., :3].mean().round(1)); Image.fromarray(d[..., 2::-1]).save(f'{out}/{name}.png')
def gesture(*pts):
    x, y, l, h = a.image_box; e = [types.SimpleNamespace(x=x+p*l, y=y+q*h) for p, q in pts]; a.on_press(e[0]); [a.on_drag(k) for k in e[1:]]; a.on_release(e[-1]); settle()
r.update(); picture('0_empty'); assert not a.ready() and not a.open_button.disabled
t = time.time(); a.load(src, None if real else cv2.imread(os.path.join(HERE, 'sample_depth.png'), -1)); settle(); print('opening %.1fs' % (time.time()-t)); picture('1_open')
if real: print('real depth ok'); r.destroy(); sys.exit()
def changes(f, what):
    v = a.rendered.copy(); f(); settle(); e = np.abs(v.astype(int)-a.rendered); print('%-12s changes the image by %.2f, at most %d' % (what, e.mean(), e.max())); assert e.max() >= 4, what
def adjust(n, v): return lambda: (a.val[n].set(v), a.request_render())
for n in window.NAMES:
    if n != 'golden_hour': changes(lambda: (a.moment.set(n), a.pick_moment()), n)
changes(lambda: gesture((.9, .3), (.2, .2), (.1, .15)), 'light'); picture('2_light')
a.moment.set('night'); a.pick_moment(); settle(); ref = a.rendered.copy()
for n, v in dict(strength=1.5, front=2.5, softness=2, darkness=1.6, fill_light=.3, backdrop=1.6, blur_amount=.6, haze=.4, exposure=.5, warmth=-.7, saturation=1.6, contrast=2, grain=3, vignette=2, glow=3, fade=2).items(): changes(adjust(n, v), n)
for n, c in dict(key=(255, 40, 200), sky=(0, 200, 120)).items(): window.colorchooser.askcolor = lambda *x, c=c, **k: (c, ''); changes(lambda: a.pick_color(n), 'color '+n); assert a.color(n) == c or n == 'sky'
picture('3_colors'); window.colorchooser.askcolor = lambda *x, **k: (None, None); a.pick_color('key'); assert a.tints['key'] == (255, 40, 200), 'cancel must keep the color'
a.reset(); settle(); assert (a.rendered == ref).all(), 'reset must give the moment back'; changes(adjust('threshold', .3), 'threshold')
for n in window.SLIDERS: a.tab.set(n); a.pick_tab(); picture('tab_'+n)
E = types.SimpleNamespace; c = next(w for w in a.pages['Image'].winfo_children() if w.label == 'Exposure'); a.tab.set('Image'); a.pick_tab(); r.update(); assert not c.focus_get() == c
changes(lambda: (c.grab(E(x=c.winfo_width()-8, y=32)), c.drag(E(x=9999, y=32))), 'mouse'); assert a.val['exposure'].get() == 1
c.grab(E(x=8, y=5)); assert a.val['exposure'].get() == 1, 'clicking the label must change nothing'
changes(lambda: c.set_value(0), 'slider at 0'); changes(lambda: a.film['midday'].trigger(), 'thumb'); assert a.moment.get() == 'midday'; a.film['night'].trigger(); settle()
c.state(['disabled']); c.set_value(1); assert a.val['exposure'].get() == 0; c.state([]); a.tab.set('Light'); a.pick_tab()
def until(f):
    t = time.time()
    while not f(): assert time.time()-t < 10 and not errors, errors; r.update(); time.sleep(.01)
until(lambda: checks and not a.updating); assert not a.update_text.get() and not a.update_button.winfo_ismapped()
a.open_settings(); a.panel.attributes('-alpha', 0); r.update(); a.panel.choice.invoke(); assert up.load_settings() == {'check_updates': False}; a.update_action.trigger(); until(lambda: 'latest' in a.update_text.get())
up.EXE = 'x'; up.find_update = lambda: dict(version='9.9.9', size=180*10**6); a.update_action.trigger(); until(lambda: a.found); r.update(); assert a.update_button.winfo_ismapped() and a.update_action.label == 'Download and install'; picture('6_update'); picture('6_settings', a.panel)
def broken(u, p): raise OSError('simulated')
up.install = broken; a.update_action.trigger(); until(lambda: 'nothing was changed' in a.update_text.get()); assert a.found, 'it must be possible to try again'
asked = []; window.messagebox.askyesno = lambda *x, **k: asked.append(x); up.install = lambda u, p: p(1); a.update_action.trigger(); until(lambda: asked); assert not a.found and not a.update_button.winfo_ismapped() and a.update_action.disabled; a.panel.destroy(); up.EXE = None
def tool(o): a.tool.set(o); a.pick_tool()
tool('face'); picture('3_face'); vv = a.faces, a.eyes; assert len(a.faces) == 1 and len(a.eyes) == 2; changes(lambda: gesture((.38, .27), (.6, .4), (.78, .52)), 'face'); assert len(a.faces) == 1 and a.faces != vv[0], 'a box on a face must replace it'
gesture((.5, .5)); assert len(a.history) == 1, 'a plain click must change nothing'
tool('eyes'); changes(lambda: gesture((.48, .33), (.60, .39)), 'eyes'); picture('4_eyes')
tool('eraser'); gesture(*[(.016, y) for y in np.linspace(0, .085, 12)]); d = np.abs(a.clean.astype(int)-a.im).sum(2) > 0; print('eraser: %d pixels changed, all at the edge: %s' % (d.sum(), not d[:, 60:].any())); assert d.any() and not d[:, 60:].any()
for _ in range(3): a.undo()
settle(); assert a.clean is a.im and (a.faces, a.eyes) == vv and not a.history
tool('face'); gesture((.05, .05), (.2, .2)); assert len(a.faces) == 2 and len(a.eyes) == 4, 'a box elsewhere must add a face'; a.undo(); settle()
a.faces, a.eyes = (), (); gesture((.05, .05), (.2, .2)); assert len(a.faces) == 1, 'a box must replace the guessed face'; a.undo(); a.faces, a.eyes = vv; a.request_render(); settle()
a.show_original.set(True); a.draw(); picture('5_before'); a.show_original.set(False)
base = f'{out}/output é'; F = window.filedialog; F.asksaveasfilename = lambda **k: base+'.png'; window.messagebox.askyesno = lambda *x, **k: False; warnings = []; window.messagebox.showwarning = lambda *x, **k: warnings.append(x)
for s in ('.png', '.jpg'):
    if os.path.exists(base+s): os.remove(base+s)
t = time.time(); a.save(); settle(); print('saving %.1fs' % (time.time()-t)); p, j = (window.read_image(base+s) for s in ('.png', '.jpg')); assert p.shape == j.shape == a.im.shape
small = cv2.resize(p, a.rendered.shape[1::-1], interpolation=cv2.INTER_AREA); e = np.abs(small.astype(int)-a.rendered).mean(); print('file against preview: %.1f out of 255' % e); assert e < 5
m = os.path.getmtime(base+'.png'); a.save(); settle(); assert os.path.getmtime(base+'.png') == m, 'refusal to overwrite was ignored'
F.asksaveasfilename = lambda **k: src[:-5]+'.png'; a.path_in = src[:-5]+'.png'; assert a.ask_name('x') is None and warnings; a.path_in = src
F.asksaveasfilename = lambda **k: f'{out}/sheet'; window.messagebox.askyesno = lambda *x, **k: True; t = time.time(); a.save_contact_sheet(); settle(); print('contact sheet %.1fs' % (time.time()-t))
def on_drop(c):      # send the same message as Windows
    d = np.array([20, 0, 0, 0, 1], np.uint32).tobytes()+(os.path.abspath(c)+'\0\0').encode('utf-16le'); k, u = ctypes.windll.kernel32, ctypes.windll.user32
    k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p; k.GlobalAlloc.argtypes = (ctypes.c_uint, ctypes.c_size_t); k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = (ctypes.c_void_p,); u.PostMessageW.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p)
    h = k.GlobalAlloc(66, len(d)); ctypes.memmove(k.GlobalLock(h), d, len(d)); k.GlobalUnlock(h); assert u.PostMessageW(int(r.wm_frame(), 16), 0x233, h, None)
received = []; real_load = a.load; a.load = received.append; a.busy = True; on_drop(src); t = time.time()
while not a.dropped and time.time()-t < 5: r.update(); time.sleep(.01)
assert a.dropped == src and not received, 'a photo dropped during a job must wait'; a.busy = False; a.run_long('', lambda: 0, lambda q: 0); settle(); assert received == [src] and a.dropped is None
on_drop(f'{out}/output é.png'); t = time.time()
while len(received) < 2 and time.time()-t < 5: r.update(); time.sleep(.01)
assert received[1:] == [os.path.abspath(f'{out}/output é.png')], received; a.load = real_load; print('drag and drop ok')
a.show_error = lambda e: errors.append(repr(e)); a.load(__file__); t = time.time()
while a.busy and time.time()-t < 10: r.update(); time.sleep(.01)
assert errors and a.ready(), 'a bad file must show an error and keep the photo'; assert open(src, 'rb').read() == original; print('all good'); r.destroy()
