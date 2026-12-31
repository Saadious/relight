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
    while a.busy or a.rendering or a.refining or a.dirty and a.im is not None:
        assert time.time()-t < s, 'too long'; r.update(); time.sleep(.01)
    r.update(); assert not errors, errors
def picture(name, r=r):
    r.update(); u, g = ctypes.windll.user32, ctypes.windll.gdi32; w, h = r.winfo_width(), r.winfo_height()
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject): f.restype = ctypes.c_void_p
    hw = wt.HWND(int(r.wm_frame(), 16)); dc = ctypes.c_void_p(u.GetDC(hw)); m = ctypes.c_void_p(g.CreateCompatibleDC(dc)); b = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, h)); g.SelectObject(m, b); u.PrintWindow(hw, m, 2)
    e = (ctypes.c_int32*10)(40, w, -h, 1 | 32 << 16); d = np.zeros((h, w, 4), np.uint8); g.GetDIBits(m, b, 0, h, d.ctypes.data_as(ctypes.c_void_p), e, 0); print(name, 'brightness', d[..., :3].mean().round(1)); Image.fromarray(d[..., 2::-1]).save(f'{out}/{name}.png')
def gesture(*pts):
    x, y, l, h = a.image_box; e = [types.SimpleNamespace(x=x+p*l, y=y+q*h) for p, q in pts]; a.on_press(e[0]); [a.on_drag(k) for k in e[1:]]; a.on_release(e[-1]); settle()
r.update(); picture('0_empty'); assert not a.ready() and not a.open_buttons[0].disabled
seen = []; draw_busy = a.draw_busy; a.draw_busy = lambda L, H: (draw_busy(L, H), seen.append(a.incoming is not None)); t = time.time(); a.load(src, None if real else cv2.imread(os.path.join(HERE, 'sample_depth.png'), -1)); settle(); print('opening %.1fs' % (time.time()-t)); picture('1_open'); assert seen[0] == False and seen[-1] and a.rings, 'the ring, then the photo under it'
assert a.rendered.shape[1::-1] == a.image_box[2:] and a.dimensions.get() == '1125 × 2000', 'the preview must have the pixels on screen'
r.geometry('1700x1300'); r.update(); a.refine(); settle(); assert a.rendered.shape[1::-1] == a.image_box[2:] and a.image_box[2] > 600, a.image_box; r.geometry('1200x780'); r.update(); a.refine(); settle()
if real: print('real depth ok'); r.destroy(); sys.exit()
def changes(f, what):
    v = a.rendered.copy(); f(); settle(); e = np.abs(v.astype(int)-a.rendered); print('%-12s changes the image by %.2f, at most %d' % (what, e.mean(), e.max())); assert e.max() >= 4, what
def adjust(n, v): return lambda: (a.val[n].set(v), a.request_render())
for n in window.NAMES:
    if n != 'golden_hour': changes(lambda: (a.moment.set(n), a.pick_moment()), n)
changes(lambda: gesture((.9, .3), (.2, .2), (.1, .15)), 'light'); picture('2_light')
a.moment.set('night'); a.pick_moment(); settle(); ref = a.rendered.copy()
for n, v in dict(strength=1.5, front=2.5, softness=2, darkness=1.6, fill_light=.3, shade=.8, backdrop=1.6, blur_amount=.6, haze=.4, exposure=.5, warmth=-.7, saturation=1.6, contrast=2, grain=3, vignette=2, glow=3, fade=2, flare=1, streak=1, rays=1, dust=1, edge=1).items(): changes(adjust(n, v), n)
for n, c in dict(key=(255, 40, 200), sky=(0, 200, 120)).items(): a.swatches[n].trigger(); r.update(); assert a.picker.winfo_ismapped() and not a.sliders.winfo_ismapped() and a.wheel.winfo_height() > 100; changes(lambda: a.set_color(c), 'color '+n); assert a.color(n) == c and a.code.get() == '#%02x%02x%02x' % c or n == 'sky'
picture('3_colors'); w = a.wheel; z = w.winfo_width(); click = lambda x, y: w.pick(types.SimpleNamespace(x=x, y=y))
changes(lambda: click(z-1, z/2), 'wheel'); assert a.tints['sky'] == (255, 0, 0) == a.color('sky'); click(z/2, z/2); assert min(a.tints['sky']) >= 252, 'the center is white'; click(z/2, 0); assert a.tints['sky'][1] == 255 and a.tints['sky'][2] == 0, 'yellow-green at the top'
a.code.set('zzz'); a.type_color(); assert a.code.get().startswith('#') and len(a.code.get()) == 7; a.code.set('00ffff'); a.type_color(); assert a.tints['sky'] == (0, 255, 255)
a.set_color(None); assert 'sky' not in a.tints and a.tints['key'] == (255, 40, 200), 'only this light goes back to its color'; a.swatches['sky'].trigger(); r.update(); assert not a.picker.winfo_ismapped() and a.sliders.winfo_ismapped(), 'a second click closes the wheel'
a.reset(); settle(); assert (a.rendered == ref).all(), 'reset must give the moment back'; changes(adjust('threshold', .3), 'threshold')
for n in window.SLIDERS:
    a.tab.set(n); a.pick_tab(); picture('tab_'+n); l = [s for s in a.pages[n].winfo_children()+(a.light_pages['lum'].winfo_children() if n == 'Light' else []) if isinstance(s, window.Slider)]
    assert len(l) == len(window.SLIDERS[n]) and all(str(round(100*s.var.get())) in [s.itemcget(q, 'text') for q in s.find_all() if s.type(q) == 'text'] for s in l), n+': every slider shows its value'
E = types.SimpleNamespace; c = next(w for w in a.pages['Image'].winfo_children() if w.label == 'Exposure'); a.tab.set('Image'); a.pick_tab(); r.update(); assert not c.focus_get() == c
changes(lambda: (c.grab(E(x=c.winfo_width()-8, y=32)), c.drag(E(x=9999, y=32))), 'mouse'); assert a.val['exposure'].get() == 1
c.grab(E(x=8, y=5)); assert a.val['exposure'].get() == 1, 'clicking the label must change nothing'
changes(lambda: c.set_value(0), 'slider at 0'); changes(lambda: a.film['midday'].trigger(), 'thumb'); assert a.moment.get() == 'midday'; a.film['night'].trigger(); settle()
c.state(['disabled']); c.set_value(1); assert a.val['exposure'].get() == 0; c.state([]); a.tab.set('Light'); a.pick_tab()
def until(f):
    t = time.time()
    while not f(): assert time.time()-t < 10 and not errors, errors; r.update(); time.sleep(.01)
until(lambda: checks and not a.updating); assert not a.update_text.get() and not a.update_button.winfo_ismapped()
a.open_settings(); a.panel.attributes('-alpha', 0); r.update(); a.panel.choice.trigger(); assert not up.load_settings()['check_updates']; a.update_action.trigger(); until(lambda: 'latest' in a.update_text.get()); picture('6_latest', a.panel)
up.EXE = 'x'; up.find_update = lambda: dict(version='9.9.9', size=180*10**6); a.update_action.trigger(); until(lambda: a.found); r.update(); assert a.update_button.winfo_ismapped() and a.update_action.label == 'Install update'; picture('6_update'); picture('6_settings', a.panel)
def broken(u, p): raise OSError('simulated')
up.install = broken; a.update_action.trigger(); until(lambda: 'nothing was changed' in a.update_text.get()); assert a.found, 'it must be possible to try again'
asked = []; real_ask = a.ask; a.ask = lambda *x: asked.append(x); up.install = lambda u, p: p(1); a.update_action.trigger(); until(lambda: asked); assert not a.found and not a.update_button.winfo_ismapped() and a.update_action.disabled; a.panel.destroy(); up.EXE = None; a.ask = real_ask
# messages and menus, really shown
def answer(f, act, shot=None):      # f waits for the answer: act on the message once it is there
    def g():
        w = a.asking
        if shot: picture(shot, w)
        assert r.grab_current() == w, 'the app must wait for the answer'; act(w)
    r.after(150, g); return f()
buttons = lambda w: {b.label: b for b in w.buttons.winfo_children() if isinstance(b, window.Button)}
q = lambda: a.ask('Delete "Neon"?', 'This preset cannot be brought back.', 'Delete', 'Cancel')
assert answer(q, lambda w: buttons(w)['Delete'].trigger(), '13_question') and not answer(q, lambda w: buttons(w)['Cancel'].trigger()) and not answer(q, lambda w: w.destroy()) and a.asking is None and r.grab_current() is None
answer(lambda: a.ask('Something went wrong', 'cannot read the file C:/a very long folder name/another long folder name/the photo of the evening.webp'), lambda w: buttons(w)['OK'].trigger(), '13_error')
s = next(w for w in a.pages['Lens'].winfo_children() if w.label == 'Lens flare'); a.tab.set('Lens'); a.pick_tab(); r.update(); s.grab(E(x=s.label_font.measure(s.label)+5, y=8)); m = s.menu; r.update(); assert m.winfo_exists() and r.grab_current() == m; picture('14_menu', m)
m.rows[2].trigger(); settle(); assert not m.winfo_exists() and s.style.get() == window.engine.STYLES['flare'][2] and a.val['flare'].get() == 1 and r.grab_current() is None; a.reset(); settle()
r.after(300, lambda: picture('7_loading')); a.run_long('Reading the depth', lambda: time.sleep(1), lambda q: None); settle()
# second light: opposite the first one, the nearest one is dragged
a.film['night'].trigger(); settle(); one = a.rendered.copy(); a.tab.set('Light'); a.pick_tab(); s = a.second_switch; assert not a.behind_switch.winfo_ismapped(); changes(a.light_tabs['second'].trigger, 'two lights'); r.update(); assert a.two.get() and a.behind_switch.winfo_ismapped() and a.second[0] < .2 and a.lum is None
changes(lambda: gesture((.05, .3), (.1, .6)), 'second one'); assert np.allclose(a.second, (.1, .6)) and a.lum is None; a.on_arrow(.1, 0); settle(); assert np.allclose(a.second, (.2, .6)); gesture((.95, .3), (.9, .2)); assert np.allclose(a.lum, (.9, .2)) and np.allclose(a.second, (.2, .6)); assert a.editing.get() == 'lum' and not a.behind_switch.winfo_ismapped(), 'the light that is dragged is the one the sliders change'; a.light_tabs['second'].trigger(); r.update()
for w, v in zip(a.second_sliders, (.3, 3, 3, 1.6)): changes(lambda: w.set_value(v), 'second '+w.label)
a.second_sliders[0].set_value(1); settle(); assert a.val['strength'].get() == 1; picture('15_two_lights'); changes(a.behind_switch.trigger, 'behind'); assert a.behind.get() and 'behind' in a.status.get() and [w.disabled for w in a.second_sliders] == [False]+4*[True]; picture('16_behind'); a.behind_switch.trigger(); settle(); assert not any(w.disabled for w in a.second_sliders); a.behind_switch.trigger()
s.trigger(); settle(); assert a.second is None and not a.behind.get() and a.editing.get() == 'lum'; a.reset(); settle(); assert not a.two.get() and (a.rendered == one).all(), 'switched off, nothing must remain'
# cast shadow: its own panel, one per light
a.film['golden_hour'].trigger(); settle(); a.tab.set('Light'); a.pick_tab(); r.update(); b = a.shadow_buttons['']; assert b.note == 'Off'; b.trigger(); r.update(); g = a.shadow_panels['']; assert g.winfo_ismapped() and not a.sliders.winfo_ismapped() and 'move the shadow' in a.status.get()
for n in window.engine.STYLES['cast'][:-1]: changes(g.tiles[n].trigger, 'shape '+n); assert b.note == n and a.val['cast'].get() == 1
lum = a.lum; changes(lambda: gesture((.5, .5), (.6, .5), (.7, .55)), 'move it'); assert np.allclose(a.shadow_place(), (.2, .05), atol=.01) and a.lum == lum, 'only the shadow moves'; gesture((.2, .2), (.2, .2)); assert np.allclose(a.shadow_place(), (.2, .05), atol=.01), 'a click must not make it jump'
for w, v in zip([w for w in g.winfo_children() if isinstance(w, window.Slider)], (.5, 2, .9, 3)): changes(lambda: w.set_value(v), 'shadow '+w.label); picture('17_shadow')
a.on_arrow(.1, 0); settle(); assert np.allclose(a.shadow_place(), (.3, .05), atol=.01); changes(lambda: a.move_shadow(0, 0), 'center'); a.tool.set('face'); a.pick_tool(); assert not a.on_shadow(); a.tool.set('light'); a.pick_tool(); [w for w in g.usual.winfo_children() if w.label == 'Remove'][0].trigger(); settle(); assert a.val['cast'].get() == 0 and b.note == 'Off'
# a shadow drawn by hand
plain = a.rendered.copy(); g.tiles['Drawing'].trigger(); settle(); assert (a.rendered == plain).all() and g.draw.winfo_ismapped() and not g.usual.winfo_ismapped() and 'Draw on' in a.status.get(), 'nothing is drawn yet'
t = np.linspace(0, 2*np.pi, 40); changes(lambda: gesture(*[(.6+.14*np.cos(k), .7+.08*np.sin(k)) for k in t]), 'drawing'); q = (plain.astype(int)-a.rendered).mean(2); H, W = q.shape; assert q[int(.7*H), int(.6*W)] > 8 and np.abs(q[int(.95*H):]).max() < 25 and a.lines[''][0][0], 'a closed shape is filled, where it was drawn'
one_line = a.rendered.copy(); changes(lambda: gesture((.4, .35), (.5, .36), (.7, .4)), 'line'); assert len(a.lines['']) == 2 and not a.lines[''][1][0] and a.shadow_place() == (0, 0); picture('18_drawing'); a.undo_line(); settle(); assert (a.rendered == one_line).all()
[w for w in g.draw.winfo_children() if w.label == 'Move'][0].trigger(); changes(lambda: gesture((.5, .5), (.6, .5)), 'move the drawing'); assert len(a.lines['']) == 1 and abs(a.shadow_place()[0]-.1) < .01
g.tiles['Drawing'].trigger(); gesture((.3, .8), (.4, .8), (.5, .8)); q = np.array(a.lines[''][-1][1]); assert .08 < np.ptp(q, 0).max() < .12, 'the size is 200 %: the line is kept half as large'; kept = a.lines['']; a.val['cast'].set(0); a.reset(); settle(); assert a.lines[''] == () and kept
a.tab.set('Light'); a.pick_tab(); a.open_shadow(None); a.swatches['key'].trigger(); r.update(); assert a.picker.winfo_ismapped() and not g.winfo_ismapped(); a.swatches['key'].trigger(); r.update(); assert a.sliders.winfo_ismapped()
a.light_tabs['second'].trigger(); a.shadow_buttons['2'].trigger(); a.shadow_panels['2'].tiles['Palm'].trigger(); settle(); changes(lambda: a.move_shadow(.2, .1), 'second one'); assert a.val['cast'].get() == 0 == a.val['cast_x'].get(); a.film['night'].trigger(); settle(); assert a.shadow is None and a.sliders.winfo_ismapped(), 'no second light, no panel'; a.reset(); settle(); assert a.val['cast_x2'].get() == 0 and a.shapes['2'].get() == 'None'
# presets
def name(old=None, text=None):
    a.name_preset(old); w = a.naming; w.attributes('-alpha', 0); w.name.delete(0, 'end'); w.name.insert(0, text or ''); r.update(); picture('8_preset', w); w.name.event_generate('<Return>'); r.update(); w.name.focus_force() if w.winfo_exists() else None; r.update(); return w
def confirm(w):      # the test window has no keyboard focus: use the button
    if w.winfo_exists(): [c for c in w.winfo_children()[-1].winfo_children()][0].trigger()
a.film['night'].trigger(); a.lum = (.2, .3); a.set_second((.7, .4), True); a.val['strength2'].set(.6); a.shapes[''].set('Leaves'); a.pick_shape(''); a.val['cast_x'].set(.3); a.lines['2'] = ((True, ((0., 0.), (.5, .1), (.2, .4))),); a.tints = {'key': (255, 50, 170)}; a.val['grain'].set(2); a.val['strength'].set(1.5); w = next(s for s in a.pages['Lens'].winfo_children() if s.label == 'Particles'); w.choose('Rain'); assert a.val['dust'].get() == 1, 'choosing a style must show it'; settle(); a.tab.set('Lens'); a.pick_tab(); assert not a.on_lens(); a.val['flare'].set(1); lum = a.lum; changes(lambda: gesture((.5, .5), (.8, .1)), 'lens point'); assert np.allclose(a.lens, (.8, .1)) and a.lum == lum and a.follow.winfo_manager() and 'lens effect' in a.status.get(), 'the lens point moves alone'; picture('11_lens')
a.on_arrow(-.03, 0); settle(); assert abs(a.lens[0]-.77) < 1e-6 and a.lum == lum; look = a.rendered.copy()
w = name(); confirm(w); assert w.winfo_exists() and not a.presets, 'a name is needed'; w.destroy()
confirm(name(text='Neon')); settle(); assert [q['name'] for q in a.presets] == ['Neon'] and a.look.get() == '*Neon' and a.tiles['Neon'].picture
a.film['midday'].trigger(); settle(); assert a.val['grain'].get() == 0 and a.val['strength'].get() == 1 and a.styles['dust'].get() == 'Dust' and a.lens is None and a.second is None and not a.follow.winfo_manager(), 'leaving a preset puts the sliders back'
a.tiles['Neon'].trigger(); settle(); assert a.styles['dust'].get() == 'Rain' and a.styles['cast'].get() == 'Leaves' and a.val['cast'].get() == 1 and a.val['cast_x'].get() == .3 and a.val['strength2'].get() == .6 and abs(a.lens[0]-.77) < 1e-6 and (a.rendered == look).all(), 'a preset must give the same image'; picture('9_presets')
confirm(name('Neon', 'Neon 2')); assert list(a.tiles) == ['Neon 2'] and a.look.get() == '*Neon 2'
saved = window.clean_presets(up.load_settings()['presets']); assert saved == window.clean_presets(a.presets) and saved[0]['light'] == (.2, .3) and saved[0]['second'] == (.7, .4) and saved[0]['behind'] is True and saved[0]['lines'] == a.lines and saved[0]['lens'] == a.lens, 'presets must survive a restart'
a.follow_light(); settle(); assert a.lens is None; a.tab.set('Light'); a.pick_tab(); changes(lambda: gesture((.3, .3), (.6, .2)), 'light again'); assert np.allclose(a.lum, (.6, .2)) and a.lens is None
assert window.clean_presets(['x', {}, {'name': 'a', 'moment': 'no'}, {'name': 'a', 'moment': 'night', 'light': [1]}, {'name': 'a', 'moment': 'night', 'values': {'grain': 'x'}}, None]) == [] == window.clean_presets(None)
assert window.clean_presets([{'name': 'a', 'moment': 'night', 'values': {'grain': 99, 'zzz': 1}, 'styles': {'dust': 'Rain', 'flare': 'no', 'zzz': 'x'}}])[0] == {'name': 'a', 'moment': 'night', 'light': None, 'second': None, 'behind': False, 'lens': None, 'lines': {'': (), '2': ()}, 'tints': {}, 'values': {'grain': 3}, 'styles': {'dust': 'Rain'}}, 'presets of 1.1.0 have no styles'
keep = a.presets; a.presets = [{**keep[0], 'name': f'P{i}'} for i in range(12)]; a.show_presets_list(); r.update(); a.list.yview_moveto(1); r.update(); assert a.list.yview()[0] > .2, 'many presets must scroll'; a.presets = keep; a.show_presets_list(); r.update()
a.ask = lambda *x: True; a.delete_preset('Neon 2'); assert not a.presets and a.look.get() == 'night'; a.reset(); settle()
a.show_presets.set(False); a.toggle_presets(); r.update(); assert not a.side.winfo_ismapped(); a.show_presets.set(True); a.toggle_presets(); r.update(); assert a.side.winfo_ismapped()
a.heads['Image'].trigger(); assert a.pages['Image'].winfo_manager(); a.heads['Image'].trigger(); assert not a.pages['Image'].winfo_manager(), 'a second click closes a section'; a.tab.set('Light'); a.pick_tab()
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
base = f'{out}/output é'; F = window.filedialog; F.asksaveasfilename = lambda **k: base+'.png'; warnings = []; a.ask = lambda *x: warnings.append(x)
for s in ('.png', '.jpg'):
    if os.path.exists(base+s): os.remove(base+s)
t = time.time(); a.save(); settle(); print('saving %.1fs' % (time.time()-t)); p, j = (window.read_image(base+s) for s in ('.png', '.jpg')); assert p.shape == j.shape == a.im.shape
small = cv2.resize(p, a.rendered.shape[1::-1], interpolation=cv2.INTER_AREA); e = np.abs(small.astype(int)-a.rendered).mean(); print('file against preview: %.1f out of 255' % e); assert e < 5
real_up = window.upscale; ups = []; window.upscale = lambda im, p: (ups.append(im.shape), p(.5), cv2.resize(im, None, fx=2, fy=2))[2]; names = []; F.asksaveasfilename = lambda **k: (names.append(k['initialfile']), f'{out}/big.png')[1]; assert not a.double.get(), 'the upscaler must be off at first'
a.double.set(True); a.explain_upscale(); picture('10_upscale'); a.val['grain'].set(1); a.save(); settle(); assert window.read_image(f'{out}/big.png').shape == (4000, 2250, 3) and ups == [a.im.shape] and names[0].endswith('_x2'); a.double.set(False); a.val['grain'].set(0); window.upscale = real_up; F.asksaveasfilename = lambda **k: base+'.png'
# original light: only the upscaler and the image settings
tool('light'); a.film['original'].trigger(); settle(); w = [s for s in a.cmd if str(s).startswith(str(a.sliders))]; assert len(w) == 16 and all(s.disabled for s in w) and 'not changed' in a.status.get(); lum = a.lum; gesture((.5, .5), (.8, .1)); a.on_arrow(.1, 0); settle(); assert a.lum == lum, 'there is no light to move'; picture('12_original')
given = []; window.upscale = lambda im, p: (given.append(im), cv2.resize(im, None, fx=2, fy=2))[1]; F.asksaveasfilename = lambda **k: (names.append(k['initialfile']), f'{out}/only_up.png')[1]; a.double.set(True); a.save(); settle(); assert (given[0] == a.im).all() and names[-1] == 'sample_edited_x2' and window.read_image(f'{out}/only_up.png').shape == (4000, 2250, 3), 'the upscaler must get the photo itself'
changes(adjust('exposure', .5), 'exposure alone'); assert window.clean_presets([{'name': 'a', 'moment': 'original'}]); a.double.set(False); window.upscale = real_up; F.asksaveasfilename = lambda **k: base+'.png'; a.film['night'].trigger(); settle(); a.val['exposure'].set(0); a.request_render(); settle(); assert not any(s.disabled for s in w)
m = os.path.getmtime(base+'.png'); a.save(); settle(); assert os.path.getmtime(base+'.png') == m, 'refusal to overwrite was ignored'
F.asksaveasfilename = lambda **k: src[:-5]+'.png'; a.path_in = src[:-5]+'.png'; assert a.ask_name('x') is None and warnings; a.path_in = src
F.asksaveasfilename = lambda **k: f'{out}/sheet'; a.ask = lambda *x: True; t = time.time(); a.save_contact_sheet(); settle(); print('contact sheet %.1fs' % (time.time()-t))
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
# paste: nothing, a file, an image
grab = window.ImageGrab.grabclipboard; info = []; a.ask = lambda *x: info.append(x); window.ImageGrab.grabclipboard = lambda: None; a.paste(); assert info and a.path_in == src
a.load = received.append; window.ImageGrab.grabclipboard = lambda: [src]; a.paste(); assert received[-1] == src; a.load = real_load
fake = window.depth_map; window.depth_map = lambda x: cv2.resize(cv2.imread(os.path.join(HERE, 'sample_depth.png'), -1), x.shape[1::-1]); window.ImageGrab.grabclipboard = lambda: Image.open(src).resize((450, 800)).convert('RGBA'); a.paste(); settle(); window.depth_map = fake; window.ImageGrab.grabclipboard = grab
assert a.im.shape == (800, 450, 3) and a.path_in is None and a.file_name.get() == 'Pasted image'; F.asksaveasfilename = lambda **k: (info.append(k), '')[1]; a.save(); assert info[-1]['initialfile'].startswith('pasted_image_'); print('paste ok')
a.show_error = lambda e: errors.append(repr(e)); a.load(__file__); t = time.time()
while a.busy and time.time()-t < 10: r.update(); time.sleep(.01)
assert errors and a.ready(), 'a bad file must show an error and keep the photo'; assert open(src, 'rb').read() == original; print('all good'); r.destroy()
