# Relight window: python window.py
import os, ctypes, threading, traceback, tkinter as tk, cv2, numpy as np
from concurrent.futures import Future, ThreadPoolExecutor
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageOps, ImageTk
import engine, update
from depth import depth_map, find_faces, upscale
from widgets import Button, Field, Slider, Wheel, frame_style, icon, loader, popup, smooth, BACK, SIDE, PANEL, LINE, DIM, GREY, TEXT, FONT, MEDIUM, BOLD
NAMES = {'dawn': 'Dawn', 'midday': 'Midday', 'golden_hour': 'Golden hour', 'sunset': 'Sunset', 'blue_hour': 'Blue hour', 'night': 'Night'}
LOOKS = {**NAMES, 'original': 'Original light'}      # the last one does not relight: only the image settings, the effects and the upscaler
TOOLS = {'light': ('Light', 'Drag the light across the photo.'), 'face': ('Face', 'Drag a box around a face, corner to corner.'),
          'eyes': ('Eyes', 'Drag each red dot onto an eye.'), 'eraser': ('Eraser', 'Paint over the text to remove, then release.')}
SLIDERS = {'Light': (('Strength', 'strength', 0, 2, 1), ('Side / front', 'front', .3, 3, 1), ('Shadow softness', 'softness', .3, 3, 1), ('Shadow darkness', 'darkness', 0, 1.6, 1), ('Fill strength', 'fill_light', 0, 2, 1), ('Auto shading', 'shade', 0, 1.5, 0)),
            'Background': (('Brightness', 'backdrop', 0, 2, 1), ('Blur', 'blur_amount', 0, 1, 0), ('Haze', 'haze', 0, 1, 0)),
            'Image': (('Exposure', 'exposure', -1, 1, 0), ('Cool / warm', 'warmth', -1, 1, 0), ('Saturation', 'saturation', 0, 2, 1)),
            'Effects': (('Contrast', 'contrast', 0, 3, 0), ('Grain', 'grain', 0, 3, 0), ('Vignette', 'vignette', 0, 2, 0), ('Glow', 'glow', 0, 3, 0), ('Faded blacks', 'fade', 0, 3, 0)),
            'Lens': (('Lens flare', 'flare', 0, 2, 0), ('Light streak', 'streak', 0, 2, 0), ('Light rays', 'rays', 0, 2, 0), ('Particles', 'dust', 0, 2, 0), ('Edge light', 'edge', 0, 2, 0), ('Size', 'size', .3, 3, 1)),
            'Separation': (('Character / background', 'threshold', .05, .95, .35),)}      # label, setting, minimum, maximum, start value

SECOND = (('Strength', 'strength2', 0, 2, 1), ('Side / front', 'front2', .3, 3, 1), ('Shadow softness', 'softness2', .3, 3, 1), ('Shadow darkness', 'darkness2', 0, 1.6, 1))      # the second light has its own
SHADOW = (('Strength', 'cast', 0, 1, 0), ('Size', 'cast_size', .3, 3, 1), ('Angle', 'cast_turn', -1.8, 1.8, 0), ('Softness', 'cast_blur', 0, 3, 1))      # panel of the cast shadow, one per light: the names end with 2 for the second
ALL = [q for l in (*SLIDERS.values(), SECOND) for q in l]+[(x, n+s, a, b, v) for s in ('', '2') for x, n, a, b, v in (*SHADOW, ('', 'cast_x', -1, 1, 0), ('', 'cast_y', -1, 1, 0))]

def read_image(path_in):
    with Image.open(path_in) as i: return np.array(ImageOps.exif_transpose(i).convert('RGB'))[..., ::-1].copy()

def write_image(base, im):
    for ext, opt in (('.png', []), ('.jpg', [cv2.IMWRITE_JPEG_QUALITY, 95])):
        ok, d = cv2.imencode(ext, im, opt)
        if not ok: raise OSError('the image could not be encoded')
        with open(base+ext, 'wb') as f: f.write(d.tobytes())

def contact_sheet(renders):
    """Six BGR images of the same size -> one labelled contact sheet."""
    h, w = next(iter(renders.values())).shape[:2]; g = 10; o = Image.new('RGB', (3*w+2*g, 2*h+g), 'white')
    c = Image.new('RGBA', o.size, (0, 0, 0, 0)); d = ImageDraw.Draw(c); k = w/720; f = ImageFont.truetype('segoeuib.ttf', max(12, round(36*k)))
    for i, (n, r) in enumerate(renders.items()):
        x, y = (i % 3)*(w+g), (i//3)*(h+g); o.paste(Image.fromarray(r[..., ::-1]), (x, y)); t = NAMES[n]; l = d.textlength(t, font=f)
        d.rounded_rectangle((x+24*k, y+h-84*k, x+64*k+l, y+h-24*k), 30*k, fill=(0, 0, 0, 165)); d.text((x+44*k, y+h-54*k), t, font=f, fill='white', anchor='lm')
    return np.array(Image.alpha_composite(o.convert('RGBA'), c).convert('RGB'))[..., ::-1]

def accept_drops(root, action):
    """Call action(path) when a file is dropped on the window."""
    u, s, P, U = ctypes.windll.user32, ctypes.windll.shell32, ctypes.c_void_p, ctypes.c_uint; received = []; T = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, P, U, ctypes.c_size_t, ctypes.c_ssize_t)
    u.CallWindowProcW.argtypes = (P, P, U, ctypes.c_size_t, ctypes.c_ssize_t); u.CallWindowProcW.restype = ctypes.c_ssize_t; u.SetWindowLongPtrW.argtypes = (P, ctypes.c_int, T); u.SetWindowLongPtrW.restype = P
    s.DragAcceptFiles.argtypes = (P, ctypes.c_int); s.DragQueryFileW.argtypes = (P, U, ctypes.c_wchar_p, U); s.DragFinish.argtypes = (P,)
    def message(h, m, w, l):
        if m != 0x233: return u.CallWindowProcW(old, h, m, w, l)
        b = ctypes.create_unicode_buffer(s.DragQueryFileW(w, 0, None, 0)+1); s.DragQueryFileW(w, 0, b, len(b)); s.DragFinish(w); received.append(b.value); return 0
    def poll():      # tkinter must not be called from inside message()
        if received: c = received[-1]; received.clear(); action(c)
        root.after(100, poll)
    root.update_idletasks(); h = int(root.wm_frame(), 16); root.drop_proc = T(message); old = u.SetWindowLongPtrW(h, -4, root.drop_proc); s.DragAcceptFiles(h, 1); poll()

def dark_title_bar(w): w.update_idletasks(); ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(w.wm_frame(), 16)), 20, ctypes.byref(ctypes.c_int(1)), 4)

def thumbnail_maker(im, depth, threshold, faces):
    """Function that draws a look on a small copy of the photo, framed on the faces."""
    s = engine.Scene(*engine.shrink(im, depth, 220), threshold, faces); face = np.mean(s.faces, 0); H, W = s.h.shape; R = 123/96; w = min(W, round(H*R)); h = min(H, round(w/R)); x, y = (int(min(max(c*T-t/2, 0), T-t)) for c, T, t in ((face[0], W, w), (face[1], H, h)))
    return lambda p, o: Image.fromarray(s.render(p, **o)[y:y+h, x:x+w, ::-1])

def clean_presets(l):
    """Presets read from the settings file: the damaged ones are left out, the values stay inside the sliders."""
    limits = {n: (a, b) for _, n, a, b, _ in ALL if n != 'threshold'}; out = []
    for q in l if isinstance(l, list) else []:
        try:
            if q['moment'] not in LOOKS or not q['name'].strip(): continue
            light, second, lens = (None if v is None else tuple(min(1, max(0, float(u))) for u in v) for v in (q.get('light'), q.get('second'), q.get('lens'))); assert all(v is None or len(v) == 2 for v in (light, second, lens))
            tints = {n: tuple(min(255, max(0, int(v))) for v in c) for n, c in q.get('tints', {}).items() if n in ('key', 'sky')}; assert all(len(c) == 3 for c in tints.values())
            lines = {s: tuple((bool(f), tuple((min(1.9, max(-1.9, float(x))), min(1.9, max(-1.9, float(y)))) for x, y in p[:400])) for f, p in q.get('lines', {}).get(s, [])[:80] if p) for s in ('', '2')}
            out.append(dict(name=q['name'].strip()[:24], moment=q['moment'], light=light, second=second, behind=q.get('behind') is True, lens=lens, lines=lines, tints=tints, values={n: min(limits[n][1], max(limits[n][0], float(v))) for n, v in q.get('values', {}).items() if n in limits}, styles={n: v for n, v in q.get('styles', {}).items() if v in engine.STYLES.get(n, ())}))
        except (AssertionError, AttributeError, KeyError, TypeError, ValueError): pass
    return out

QUICK = ((255, 147, 41), (255, 197, 143), (255, 255, 255), (150, 190, 255), (40, 190, 255), (150, 90, 255), (255, 50, 170), (255, 60, 50))      # candle, bulb, white, moon, cyan, violet, pink, red

class App:
    def __init__(self, root):
        self.r = root; self.pool, self.fine_pool = ThreadPoolExecutor(1), ThreadPoolExecutor(1); self.fine = self.fine_key = self.timer = None; self.request = 0; self.refining = False; self.lens = self.second = None; self.moving = 'lum'; self.im = self.rendered = self.scene = self.key = self.lum = self.draft_face = self.stroke = None
        self.shadow = None; self.lines = {'': (), '2': ()}; self.failing = False; self.version = 0; self.history = []; self.rendering = self.dirty = self.busy = False; self.image_box = (0, 0, 1, 1)
        self.z = z = root.winfo_fpixels('1i')/96; e = lambda v: round(v*z); q = lambda s, *f: dict(bg=s['bg'], fg=f[0] if f else TEXT, font=(FONT, 10), padx=0, bd=0)
        self.incoming = self.shown = self.mini = self.preset = None; self.step = 0; self.rings = {}; self.settings = update.load_settings(); self.presets = clean_presets(self.settings['presets'])
        root.iconbitmap(default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'relight.ico')); root.title(update.NAME); root.geometry(f'{min(e(1280), root.winfo_screenwidth()-40)}x{min(e(840), root.winfo_screenheight()-100)}'); root.minsize(min(e(1060), root.winfo_screenwidth()-40), min(e(746), root.winfo_screenheight()-100)); root.configure(bg=BACK); root.report_callback_exception = lambda t, e, tb: self.show_error(e)
        self.moment, self.look, self.tool, self.tab, self.show_original, self.show_presets = tk.StringVar(value='golden_hour'), tk.StringVar(value='golden_hour'), tk.StringVar(value='light'), tk.StringVar(value='Light'), tk.BooleanVar(), tk.BooleanVar(value=True)
        self.val = {n: tk.DoubleVar(value=v) for _, n, _, _, v in ALL}; self.styles = {n: tk.StringVar(value=l[0]) for n, l in engine.STYLES.items()}; self.cmd = []; self.tints = {}
        root.columnconfigure(2, weight=1); root.rowconfigure(1, weight=1)
        # top bar
        top = tk.Frame(root, bg=PANEL, padx=e(16), pady=e(11)); top.grid(row=0, column=0, columnspan=4, sticky='ew'); right = dict(side='right', padx=(e(4), 0))
        self.track(Button(top, 'Save', self.save, 'primary')).pack(**right); self.double = tk.BooleanVar(); self.track(Button(top, 'Upscale ×2', self.explain_upscale, 'toggle', self.double)).pack(**right); Button(top, 'Settings', self.open_settings, 'icon', icon='settings').pack(**right); self.track(Button(top, 'Contact sheet', self.save_contact_sheet)).pack(**right); self.track(Button(top, 'Before / after', self.draw, var=self.show_original)).pack(**right)
        self.open_buttons = [Button(top, 'Paste', self.paste), Button(top, 'Open', self.open_dialog)]; [b.pack(**right) for b in self.open_buttons]
        self.update_button = Button(top, 'Update available', self.open_settings, 'block'); self.panel = self.asking = None; self.cards = []; self.found = None; self.progress = 0; self.update_text = tk.StringVar(value='')
        self.file_name, self.dimensions, self.status = tk.StringVar(), tk.StringVar(), tk.StringVar()
        tk.Label(top, text='Relight', **{**q(top), 'font': (BOLD, 14)}).pack(side='left', padx=(0, e(12))); tk.Label(top, textvariable=self.file_name, **q(top)).pack(side='left'); tk.Label(top, textvariable=self.dimensions, **q(top, GREY)).pack(side='left', padx=(e(8), e(6))); tk.Label(top, textvariable=self.status, anchor='w', **q(top, GREY)).pack(side='left', fill='x', expand=True, padx=(e(8), 0))
        # tools
        g = tk.Frame(root, bg=PANEL, padx=e(7), pady=e(12)); g.grid(row=1, column=0, sticky='ns')
        for k, v in TOOLS.items(): self.track(Button(g, v[0], self.pick_tool, 'tool', self.tool, k, k)).pack(pady=(0, e(6)))
        Button(g, 'Presets', self.toggle_presets, 'tool', self.show_presets, icon='presets').pack(side='bottom')
        # moments and presets, with a wheel scroll when there are many
        self.side = tk.Frame(root, bg=SIDE, width=e(290)); self.side.grid(row=1, column=1, sticky='ns'); self.side.pack_propagate(False); bar = tk.Frame(self.side, bg=DIM)
        self.list = w = tk.Canvas(self.side, bg=SIDE, highlightthickness=0, yscrollcommand=lambda a, b: bar.place(relx=1, x=-e(5), rely=float(a), relheight=float(b)-float(a), width=e(3)) if float(b)-float(a) < 1 else bar.place_forget()); w.pack(fill='both', expand=True)
        g = tk.Frame(w, bg=SIDE, padx=e(16), pady=e(16)); w.create_window(0, 0, window=g, anchor='nw', width=e(290)); g.bind('<Configure>', lambda ev, g=g: self.list.configure(scrollregion=(0, 0, 1, g.winfo_reqheight())))
        root.bind('<MouseWheel>', lambda ev: str(ev.widget).startswith(str(self.side)) and self.list.yview() != (0, 1) and self.list.yview_scroll(-ev.delta//60, 'units')); w.configure(yscrollincrement=e(16))
        tk.Label(g, text='Moments', anchor='w', **{**q(g), 'font': (BOLD, 12)}).pack(fill='x', pady=(0, e(10))); h = tk.Frame(g, bg=SIDE); h.pack(fill='x')
        self.film = {n: self.track(Button(h, t, self.pick_look, 'thumb', self.look, n)) for n, t in LOOKS.items()}; self.lay_out(self.film.values())
        tk.Label(g, text='My presets', anchor='w', **{**q(g), 'font': (BOLD, 12)}).pack(fill='x', pady=(e(24), e(10))); self.shelf = tk.Frame(g, bg=SIDE); self.shelf.pack(fill='x'); self.tiles = {}; self.show_presets_list()
        # settings of the light
        p = tk.Frame(root, bg=PANEL, padx=e(20), pady=e(10), width=e(290)); p.grid(row=1, column=3, sticky='ns'); p.pack_propagate(False); self.pages = {}; self.heads = {}; self.swatches = {}; self.open_tab = None; self.coloring = tk.StringVar(); self.open_color = ''
        g = tk.Frame(p, bg=PANEL); g.pack(side='bottom', fill='x'); self.track(Button(g, 'Reset adjustments', self.reset, 'link')).pack(side='left'); self.track(Button(g, 'Undo fix', self.undo, 'link')).pack(side='right')
        for name, l in SLIDERS.items():
            self.heads[name] = Button(p, name, self.click_tab, 'section', self.tab, name); self.heads[name].pack(fill='x'); g = self.pages[name] = tk.Frame(p, bg=PANEL)
            if name == 'Light':
                k = tk.Frame(g, bg=PANEL); k.pack(fill='x', pady=(0, e(8))); k.columnconfigure((0, 1), weight=1, uniform='x')
                for i, (n, x) in enumerate(dict(key='Main color', sky='Fill color').items()): b = self.swatches[n] = self.track(Button(k, x, self.click_color, 'color', self.coloring, n)); b.grid(row=0, column=i, sticky='w')
                self.picker = self.build_picker(g, e); self.pen = tk.StringVar(value='Draw'); self.shapes = {s: tk.StringVar(value='None') for s in ('', '2')}; self.shadow_panels = {s: self.build_shadow(g, e, s) for s in self.shapes}; self.shadow_buttons = {}; g = self.sliders = tk.Frame(g, bg=PANEL); g.pack(fill='x', pady=(0, e(4))); self.two, self.behind = tk.BooleanVar(), tk.BooleanVar(); k = tk.Frame(g, bg=PANEL); k.pack(fill='x', pady=(0, e(6))); self.editing = tk.StringVar(value='lum')
                self.light_tabs = {n: self.track(Button(k, t, self.pick_light, 'flat', self.editing, n)) for n, t in dict(lum='Main light', second='Second light').items()}; [b.pack(side='left') for b in self.light_tabs.values()]; self.second_switch = self.track(Button(k, '', self.toggle_second, 'switch', self.two)); self.second_switch.configure(width=e(36)); self.second_switch.pack(side='right')
                self.light_pages = {n: tk.Frame(g, bg=PANEL) for n in ('lum', 'second')}; g = self.light_pages['second']; self.behind_switch = self.track(Button(g, 'Behind the character', self.toggle_behind, 'switch', self.behind)); self.behind_switch.pack(fill='x', pady=(0, e(4))); self.second_sliders = [self.track(Slider(g, x, self.val[n], a, b, v, self.request_render, self.styles.get(n), engine.STYLES.get(n, ()))) for x, n, a, b, v in SECOND]; self.second_sliders.append(self.shadow_button(g, '2')); [s.pack(fill='x', pady=(0, e(3))) for s in self.second_sliders]; g = self.light_pages['lum']; self.edit('lum')
            for x, n, a, b, v in l: self.track(Slider(g, x, self.val[n], a, b, v, self.request_render, self.styles.get(n), engine.STYLES.get(n, ()))).pack(fill='x', pady=(0, e(3 if name in ('Light', 'Lens') else 8)))
            if name == 'Light': self.shadow_button(g, '').pack(fill='x')
        self.follow = self.track(Button(self.pages['Lens'], 'Follow light', self.follow_light, 'link')); self.pick_tab(); self.show_colors()
        # photo
        self.canvas = c = tk.Canvas(root, bg=BACK, highlightthickness=1, highlightbackground=BACK, highlightcolor=LINE, takefocus=1, width=1, height=1); c.grid(row=1, column=2, sticky='nsew', padx=e(8), pady=e(8))
        self.start_buttons = Button(c, 'Choose a photo', self.open_dialog, 'primary'), Button(c, 'Paste, Ctrl+V', self.paste, 'block')
        c.bind('<Configure>', lambda e: (self.draw(), self.refine())); c.bind('<Button-1>', self.on_press); c.bind('<B1-Motion>', self.on_drag); c.bind('<ButtonRelease-1>', self.on_release)
        for t, d in dict(Left=(-.03, 0), Right=(.03, 0), Up=(0, -.03), Down=(0, .03)).items(): c.bind(f'<{t}>', lambda e, d=d: self.on_arrow(*d))
        root.bind('<Control-o>', lambda e: self.open_dialog()); root.bind('<Control-v>', lambda e: isinstance(e.widget, tk.Entry) or self.paste()); root.bind('<Control-s>', lambda e: self.ready() and self.save()); root.bind('<Control-z>', lambda e: isinstance(e.widget, tk.Entry) or self.ready() and (self.undo_line() if self.on_drawing() else self.undo()))
        self.refresh_state(); self.dropped = None; accept_drops(root, self.on_drop)
        dark_title_bar(root); frame_style(root, (35, 0x2c2c2c)); root.bind('<Configure>', lambda ev: self.place_cards()); root.bind('<Tab>', lambda ev: self.canvas.configure(highlightcolor=LINE)); root.bind('<FocusIn>', lambda ev: self.asking and self.asking.winfo_exists() and self.asking.focus_force())
        if self.settings['check_updates']: self.check_updates(quiet=True)

    # --- construction
    def track(self, w): self.cmd.append(w); return w
    def ready(self): return self.im is not None and not self.busy
    def refresh_state(self):
        for w in self.cmd: w.state([] if self.ready() else ['disabled'])
        for w in self.open_buttons: w.state(['disabled'] if self.busy else [])
        if self.shadow is not None and (self.moment.get() == 'original' or self.shadow == '2' and (not self.second or self.behind.get())): self.open_shadow(None)
        if self.behind.get(): [w.state(['disabled']) for w in self.second_sliders[1:]]      # from behind, only the strength counts
        if self.moment.get() == 'original': [w.state(['disabled']) for w in self.cmd if str(w).startswith(str(self.sliders))]      # they would change nothing
    def show_error(self, e):
        traceback.print_exception(e)
        if not self.failing: self.failing = True; self.r.after_idle(lambda: (self.ask('Something went wrong', str(e) or type(e).__name__), setattr(self, 'failing', False)))      # one at a time, and the work in progress can finish

    # --- background work: one job at a time, the window stays responsive
    def wait_for(self, task, done):
        if not task.done(): self.r.after(20, self.wait_for, task, done)
        else: done(task)
    def run_long(self, message, f, done):
        self.busy = True; self.refresh_state(); self.message = message; self.status.set(''); self.draw(); self.spin()
        def finish(t):
            self.busy = False; self.incoming = None; self.status.set(self.hint())
            try:
                if t.exception(): self.show_error(t.exception())
                else: done(t.result())
            finally: self.refine(); self.status.set(self.status.get() or self.hint()); self.refresh_state(); self.draw()
            if self.dropped: c, self.dropped = self.dropped, None; self.load(c)
        self.wait_for(self.pool.submit(f), finish)
    def spin(self):
        """Turn the loading ring, and show the photo being opened as soon as it is read."""
        if not self.busy: return
        if self.incoming is not self.shown: self.draw()
        self.step = (self.step+1) % 48; s = round(96*self.z)
        if self.step not in self.rings: self.rings[self.step] = ImageTk.PhotoImage(loader(self.step, s), master=self.r)
        self.canvas.itemconfigure('ring', image=self.rings[self.step]); self.canvas.itemconfigure('message', text=self.message); self.r.after(33, self.spin)
    def request_render(self):
        """Quick small image first, to follow the mouse; then a sharp one."""
        self.dirty = True; self.request += 1
        if self.im is None or self.rendering: return
        self.dirty, self.rendering = False, True; k = (self.version, *self.scene_setup()); im, depth, p, o = self.clean, self.depth, self.light_setup(), self.render_options()
        def f():
            if k != self.key: self.scene = engine.Scene(*engine.shrink(im, depth, 450), *k[1:]); self.key = k
            return self.scene.render(p, **o)
        def done(t):
            self.rendering = False
            if t.exception(): return self.show_error(t.exception())
            self.rendered = t.result(); self.draw(); self.show_hint()
            if self.dirty: self.request_render()
            else: self.refine()
        self.wait_for(self.pool.submit(f), done)
    def refine(self):
        """Once nothing moves any more, compute the preview again with exactly the pixels on screen."""
        if self.timer: self.r.after_cancel(self.timer)
        self.refining = self.im is not None; self.timer = self.r.after(150, self.start_refine) if self.refining else None
    def start_refine(self):
        self.timer = None; n = self.request; size = self.image_box[2:]
        if self.im is None or self.rendering or self.busy or self.rendered is None or self.rendered.shape[1::-1] == size: self.refining = False; return
        im, depth, k, p, o = self.clean, self.depth, (self.version, *self.scene_setup()), self.light_setup(), self.render_options()
        def f():
            if (k, size) != self.fine_key: self.fine = engine.Scene(*(cv2.resize(v, size, interpolation=cv2.INTER_AREA if size[0] < v.shape[1] else cv2.INTER_CUBIC) for v in (im, depth)), *k[1:]); self.fine_key = k, size
            return self.fine.render(p, **o)
        def done(t):
            if self.timer: return      # already asked again
            self.refining = False
            if t.exception(): return self.show_error(t.exception())
            if n != self.request or self.busy: return
            self.rendered = t.result(); self.draw()
            if size != self.image_box[2:]: self.refine()      # the window changed meanwhile
        self.wait_for(self.fine_pool.submit(f), done)
    def light_setup(self): return self.place_lights(self.moment.get(), self.tints, self.lum, self.second, self.behind.get())
    def place_lights(self, moment, tints, light, second, behind):
        p = engine.tint(engine.M[moment], **tints); p = p if light is None else engine.move_light(p, *light); return p if second is None else engine.second_light(p, *second, behind)
    def scene_setup(self): return self.val['threshold'].get(), self.faces, self.eyes      # no face: the engine guesses one
    def values(self): return {n: self.val[n].get() for n in self.val if n != 'threshold'}
    def render_options(self): return {**self.values(), 'styles': {n: v.get() for n, v in self.styles.items()}, 'source': self.lens, 'drawing': self.lines[''], 'drawing2': self.lines['2']}

    # --- settings and updates
    def in_background(self, f, done):
        """Its own thread: a slow connection must not hold the renders, nor the window when it closes."""
        t = Future()
        def run():
            try: t.set_result(f())
            except Exception as e: t.set_exception(e)
        threading.Thread(target=run, daemon=True).start(); self.wait_for(t, done)
    def dialog(self, over=False):
        """Card over the app, without the title bar of Windows; it follows the main window. It replaces the cards already open, or goes over them."""
        if not over: [w.destroy() for w in self.cards if w.winfo_exists()]
        e = lambda v: round(v*self.z); w = tk.Toplevel(self.r, bg=PANEL, padx=e(24), pady=e(20)); self.cards = [c for c in self.cards if c.winfo_exists()]+[w]; w.withdraw(); w.overrideredirect(True); w.transient(self.r); w.bind('<Escape>', lambda ev: w.destroy()); w.bind('<Configure>', lambda ev: self.place_cards())
        def show():
            if w.winfo_exists(): self.place_cards(); w.deiconify(); w.lift(); frame_style(w); (w.first or w).focus_force()
        def back(ev):      # without this the keyboard goes nowhere once the card is closed
            if ev.widget is w: self.r.after_idle(lambda: next((c.first or c for c in reversed(self.cards) if c.winfo_exists()), self.r.focus_lastfor() or self.r).focus_force())
        w.first = None; w.bind('<Destroy>', back); w.after_idle(show); return w, e, dict(bg=PANEL, fg=TEXT, font=(FONT, 10), anchor='w', padx=0)
    def place_cards(self):
        for w in self.cards:
            if w.winfo_exists(): w.geometry(f'+{self.r.winfo_rootx()+(self.r.winfo_width()-w.winfo_reqwidth())//2}+{self.r.winfo_rooty()+round(140*self.z)}')
    def ask(self, title, text, yes='OK', no=None):
        """Message that waits for an answer: True for yes, False for no, Escape or a closed window."""
        w, e, q = self.dialog(over=True); answer = []; before, self.asking = self.asking, w; f = lambda ev=None: (answer.append(True), w.destroy())
        tk.Label(w, text=title, wraplength=e(360), justify='left', **{**q, 'font': (BOLD, 13)}).pack(anchor='w'); tk.Label(w, text=text, wraplength=e(360), justify='left', **{**q, 'fg': GREY}).pack(anchor='w', pady=(e(6), e(18)))
        g = w.buttons = tk.Frame(w, bg=PANEL, width=e(300)); g.pack(fill='x'); tk.Frame(g, bg=PANEL, width=e(300)).pack(); Button(g, yes, f, 'primary').pack(side='right')
        if no: Button(g, no, w.destroy).pack(side='right', padx=(0, e(6)))
        w.bind('<Return>', lambda ev: ev.widget is w and f()); w.update_idletasks(); w.grab_set(); self.r.wait_window(w); self.asking = before
        try:
            if before and before.winfo_exists(): before.grab_set()
        except tk.TclError: pass      # the whole app was closed
        return bool(answer)
    def open_settings(self):
        if self.panel and self.panel.winfo_exists(): self.panel.destroy(); return      # the same button closes it
        w, e, q = self.dialog(); self.panel = w; w.columnconfigure(0, weight=1, minsize=e(250)); w.columnconfigure(1, minsize=e(112)); v = tk.BooleanVar(w, self.settings['check_updates'])
        def change(): self.settings['check_updates'] = v.get(); update.save_settings(self.settings)
        tk.Label(w, text='Settings', **{**q, 'font': (BOLD, 14)}).grid(row=0, column=0, sticky='w'); Button(w, 'Close', w.destroy, 'icon', icon='close').place(relx=1, x=e(11), y=-e(4), anchor='ne')
        w.choice = Button(w, 'Check for updates at startup', change, 'switch', v); w.choice.grid(row=1, column=0, columnspan=2, sticky='ew', pady=e(14)); tk.Frame(w, bg=LINE, height=1).grid(row=2, column=0, columnspan=2, sticky='ew')
        g = tk.Frame(w, bg=PANEL); g.grid(row=3, column=0, sticky='w', padx=(0, e(20)), pady=(e(18), e(4))); tk.Label(g, text=f'{update.NAME} {update.VERSION}', **{**q, 'font': (MEDIUM, 10)}).pack(anchor='w'); tk.Label(g, textvariable=self.update_text, wraplength=e(230), justify='left', **{**q, 'fg': GREY}).pack(anchor='w')
        self.update_action = Button(w, 'Check now', self.act_on_update, 'block'); self.update_action.grid(row=3, column=1, sticky='e', pady=(e(18), e(4))); self.show_update()
    def show_update(self, text=None, working=False):
        """Bring the button and the text in line with what is known."""
        if text is not None: self.update_text.set(text); self.updating = working
        if self.panel and self.panel.winfo_exists(): b = self.update_action; b.rename('Install update' if self.found else 'Check now'); b.state(['disabled'] if getattr(self, 'updating', False) else [])
    def act_on_update(self): self.install_update() if self.found else self.check_updates()
    def check_updates(self, quiet=False):
        self.show_update('Checking...', True)
        def done(t):
            if t.exception(): traceback.print_exception(t.exception()); return self.show_update('' if quiet else 'Could not check for updates. Is this PC online?')
            u = t.result()
            if u is None: return self.show_update('' if quiet else 'You have the latest version.')
            if not update.EXE: return self.show_update(f"Version {u['version']} is available on GitHub.")      # started from the source code: nothing to replace
            self.found = u; self.show_update(f"Version {u['version']} is available ({u['size']//10**6} MB)."); self.update_button.pack(side='right')
        self.in_background(update.find_update, done)
    def install_update(self):
        u = self.found; self.progress = 0; self.show_update('Downloading...', True)
        def tick():
            if self.updating: self.update_text.set(f'Downloading... {100*self.progress:.0f} %'); self.r.after(200, tick)
        def done(t):
            if t.exception(): traceback.print_exception(t.exception()); return self.show_update(f'The update failed, nothing was changed: {t.exception()}')
            self.found = None; self.update_button.pack_forget(); self.show_update(f"Version {u['version']} is installed. It will be used at the next start.", True)
            if self.ask('Restart now?', f"Version {u['version']} is installed. Unsaved changes will be lost.", 'Restart', 'Later'): update.restart(); self.r.destroy()
        self.in_background(lambda: update.install(u, lambda v: setattr(self, 'progress', v)), done); tick()

    # --- files
    def open_dialog(self):
        if self.busy: return
        c = filedialog.askopenfilename(parent=self.r, title='Open a photo', filetypes=[('Photos', '*.webp *.png *.jpg *.jpeg *.bmp')])
        if c: self.load(c)
    def on_drop(self, c):
        if self.asking: return
        if self.busy: self.dropped = c      # opened as soon as the current job is done
        else: self.load(c)
    def paste(self):
        """Open the image, or the image file, that was copied."""
        if self.busy: return
        try: c = ImageGrab.grabclipboard()
        except (OSError, ValueError, NotImplementedError): c = None      # not an image, or held by another program
        if isinstance(c, list): return self.load(c[0]) if c else None
        if c is None: self.ask('Nothing to paste', 'Copy an image or an image file first.'); return
        self.load(np.array(c.convert('RGB'))[..., ::-1].copy())
    def load(self, source, depth=None):
        """source: path of a photo, or a pasted BGR image."""
        pasted = isinstance(source, np.ndarray)
        def f():
            im = self.incoming = source if pasted else read_image(source); d = depth_map(im[..., ::-1]) if depth is None else depth
            q = find_faces(im); v = tuple(c for c, _ in q); s = engine.guess_threshold(d, v); mini = thumbnail_maker(im, d, s, v)
            return im, d, s, engine.guess_face(d, s), v, sum((o for _, o in q), ()), mini, {n: mini(engine.M[n], {}) for n in LOOKS}, {k['name']: mini(*self.preset_look(k)) for k in self.presets}
        def done(q):
            self.im, self.depth, s, self.guess, self.faces, self.eyes, self.mini, moments, presets = q; self.clean = self.im; self.path_in = None if pasted else os.path.abspath(source); self.version += 1; self.history = []; self.rendered = None
            if not self.preset: self.lum = self.lens = None; self.set_second(None)
            self.val['threshold'].set(s); self.show_original.set(False); n = 'Pasted image' if pasted else os.path.basename(source); self.r.title(f'{update.NAME} - {n}'); self.file_name.set(n if len(n) < 31 else n[:14]+'...'+n[-14:]); h, w = self.im.shape[:2]; self.dimensions.set(f'{w} × {h}'); self.request_render()
            for b, i in [(self.film[n], i) for n, i in moments.items()]+[(self.tiles[n], i) for n, i in presets.items() if n in self.tiles]: b.picture = i; b.draw()
        self.run_long('Reading the depth', f, done)
    def ask_name(self, suffix):
        folder, name = os.path.split(self.path_in or os.path.join(os.path.expanduser('~'), 'Pictures', 'pasted_image.png'))
        c = filedialog.asksaveasfilename(parent=self.r, title='Save as PNG and JPG', initialdir=folder, initialfile=f'{os.path.splitext(name)[0]}_{suffix}', confirmoverwrite=False)
        if not c: return None
        b, e = os.path.splitext(c); b = b if e.lower() in ('.png', '.jpg', '.jpeg') else c
        if self.path_in and any(os.path.normcase(os.path.abspath(b+x)) == os.path.normcase(self.path_in) for x in ('.png', '.jpg')):
            self.ask('Choose another name', 'This name would replace the original photo.'); return None
        existing = [os.path.basename(b+x) for x in ('.png', '.jpg') if os.path.exists(b+x)]
        return b if not existing or self.ask('Replace the existing files?' if len(existing) > 1 else 'Replace the existing file?', ' and '.join(existing), 'Replace', 'Cancel') else None
    def saved(self, b): self.status.set(f'Saved: {os.path.basename(b)}.png and .jpg')
    def save(self):
        double = self.double.get(); b = self.ask_name({'original': 'edited'}.get(self.moment.get(), self.moment.get())+('_x2' if double else ''))
        if not b: return
        im, depth, k, p, o = self.clean, self.depth, self.scene_setup(), self.light_setup(), self.render_options()
        def f():
            if not double: write_image(b, engine.Scene(im, depth, *k).render(p, **o)); return b
            r = engine.Scene(im, depth, *k).render(p, **{**o, 'grain': 0}); r = upscale(r, lambda v: setattr(self, 'message', f'Enlarging, {100*v:.0f} %'))
            if o['grain']: h, w = r.shape[:2]; r = (np.clip(engine.add_grain(r.astype(np.float32)/255, engine.film_noise(h, w, min(h, w)/1125), o['grain']), 0, 1)*255+.5).astype(np.uint8)      # after: the model would erase it
            self.message = 'Saving'; write_image(b, r); return b
        self.run_long('Saving at full size', f, self.saved)
    def save_contact_sheet(self):
        b = self.ask_name('contact_sheet')
        if not b: return
        im, depth, k, o = self.clean, self.depth, self.scene_setup(), self.render_options()
        def f():      # every moment keeps its own light position and colors
            s = engine.Scene(*engine.shrink(im, depth, 720), *k); write_image(b, contact_sheet({n: s.render(engine.M[n], **o) for n in NAMES})); return b
        self.run_long('Creating the contact sheet', f, self.saved)

    # --- display
    def draw(self):
        c = self.canvas; c.delete('all'); L, H = c.winfo_width(), c.winfo_height()
        if self.busy: return self.draw_busy(L, H)
        if self.im is None:
            z = self.z; i = Image.new('RGBA', (round(160*z),)*2); icon(ImageDraw.Draw(i), 'photo', 0, 0, 160*z/18, GREY); self.picture = ImageTk.PhotoImage(i.resize((round(40*z),)*2, Image.LANCZOS), master=self.r); c.create_image(L/2, H/2-82*z, image=self.picture)
            c.create_text(L/2, H/2-34*z, text='Drop or paste a photo here', fill=TEXT, font=(BOLD, 16)); c.create_text(L/2, H/2-6*z, text='PNG, JPG or WebP', fill=GREY, font=(FONT, 10))
            a, b = (w.winfo_reqwidth() for w in self.start_buttons); x = L/2-(a+b+10*z)/2; c.create_window(x, H/2+20*z, window=self.start_buttons[0], anchor='nw'); c.create_window(x+a+10*z, H/2+20*z, window=self.start_buttons[1], anchor='nw'); return
        i = self.im if self.show_original.get() or self.rendered is None else self.rendered; h, w = self.im.shape[:2]; q = min((L-28)/w, (H-28)/h)
        if q <= 0: return
        lw, lh = max(1, round(w*q)), max(1, round(h*q)); ox, oy = (L-lw)//2, (H-lh)//2; self.image_box = (ox, oy, lw, lh)
        self.picture = ImageTk.PhotoImage(Image.fromarray(cv2.resize(i, (lw, lh), interpolation=cv2.INTER_AREA if lw < i.shape[1] else cv2.INTER_CUBIC)[..., ::-1]), master=self.r); c.create_image(ox, oy, image=self.picture, anchor='nw')
        if self.show_original.get(): return
        disc = lambda x, y, a, b, **o: c.create_oval(ox+(x-a)*lw, oy+(y-b)*lh, ox+(x+a)*lw, oy+(y+b)*lh, **o); o = self.tool.get(); u = 1/lw, 1/lh
        c.configure(cursor='pencil' if self.on_drawing() else 'fleur' if self.on_shadow() else '')
        if o == 'light' and self.stroke and self.on_drawing(): c.create_line(*sum([(ox+x*lw, oy+y*lh) for x, y in self.stroke+self.stroke[-1:]], ()), fill='#1d1820', width=max(2, .04*min(lw, lh)*self.val['cast_size'+self.shadow].get()), capstyle='round', joinstyle='round')
        if o == 'light' and (self.light_off() or self.on_shadow()): return
        if o == 'light':
            x, y = self.light_position(); t = round(26*self.z)
            if self.on_lens():      # star: point of the lens effects; the light is only recalled by a small ring
                disc(x, y, 5*self.z*u[0], 5*self.z*u[1], outline='white', width=1); x, y = self.lens or (x, y); t = round(36*self.z); i = Image.new('RGBA', (4*t, 4*t)); d = ImageDraw.Draw(i); s = [(2*t+4*r*self.z*np.cos(k*np.pi/8), 2*t+4*r*self.z*np.sin(k*np.pi/8)) for k in range(17) for r in (15 if k % 4 == 0 else 5 if k % 2 else 8,)]
                for l, k in (('#000000a0', 5), ('white', 2)): d.line(s+s[1:2], fill=l, width=round(4*k*self.z), joint='curve')
                self.marker = ImageTk.PhotoImage(i.resize((t, t), Image.LANCZOS), master=self.r); c.create_image(ox+x*lw, oy+y*lh, image=self.marker); return
            self.marker = []
            for n, (x, y), t in (('sky', self.second, round(20*self.z)), ('key', (x, y), t))[self.second is None:]:      # the second light is smaller
                i = Image.new('RGBA', (4*t, 4*t)); d = ImageDraw.Draw(i); q = 4*t/26; [d.ellipse((13*q-r*q, 13*q-r*q, 13*q+r*q, 13*q+r*q), outline=l, fill=f, width=round(k*q)) for r, l, f, k in ((13, '#000000a0', None, 4), (12, 'white', None, 2), (6, None, self.color(n), 0))]
                self.marker.append(ImageTk.PhotoImage(i.resize((t, t), Image.LANCZOS), master=self.r)); c.create_image(ox+x*lw, oy+y*lh, image=self.marker[-1])
        elif o == 'face': [disc(*v, outline=l, width=k) for v in ([self.draft_face] if self.draft_face else self.faces or [self.guess]) for l, k in (('black', 4), ('white', 2))]
        elif o == 'eyes':
            for x, y in self.eye_points(): disc(x, y, 8*u[0], 8*u[1], outline='#ff4d4d', width=3)
        elif self.stroke:
            e = max(2, .025*min(lw, lh)); t = [(ox+x*lw, oy+y*lh) for x, y in self.stroke]; c.create_line(*sum(t+t[-1:], ()), fill='#ff4d4d', width=e, capstyle='round', joinstyle='round')
    def draw_busy(self, L, H):
        """The photo, darkened, under the loading ring."""
        c = self.canvas; self.shown = self.incoming; i = self.incoming if self.incoming is not None else self.im if self.rendered is None else self.rendered; z = self.z
        if i is not None:
            h, w = i.shape[:2]; q = min((L-28)/w, (H-28)/h)
            if q > 0: self.picture = ImageTk.PhotoImage(Image.fromarray((cv2.resize(i, (max(1, round(w*q)), max(1, round(h*q))), interpolation=cv2.INTER_AREA if q < 1 else cv2.INTER_CUBIC)*.36).astype(np.uint8)[..., ::-1]), master=self.r); c.create_image(L/2, H/2, image=self.picture)
        c.create_image(L/2, H/2-16*z, tags='ring', image=self.rings.get(self.step, '')); c.create_text(L/2, H/2+54*z, text=self.message, tags='message', fill=TEXT, font=(BOLD, 12))
    def on_lens(self):
        """Is the point on the photo the one of the lens effects? Only while their section is open and one of them is used."""
        return self.open_tab == 'Lens' and any(self.val[n].get() for n in ('flare', 'streak', 'rays'))
    def light_off(self): return self.moment.get() == 'original' and not self.on_lens()      # nothing to drag on the photo
    def hint(self): o = self.tool.get(); return '' if self.im is None else TOOLS[o][1] if o != 'light' else 'Drag the lens effect.' if self.on_lens() else 'The light is not changed.' if self.light_off() else 'Draw on the photo. A closed shape is filled.' if self.on_drawing() else 'Drag across the photo to move the shadow.' if self.on_shadow() else 'The small light is behind the character.' if self.second and self.behind.get() else 'Drag both lights. The small one has the fill color.' if self.second else TOOLS[o][1]
    def set_second(self, p, behind=False): self.second = p; self.two.set(p is not None); self.behind.set(behind and p is not None); self.edit('lum'); self.refresh_state()
    def edit(self, n):
        """Choose the light that the sliders and the arrow keys change."""
        self.moving = n; self.editing.set(n); [g.pack(fill='x') if k == n else g.pack_forget() for k, g in self.light_pages.items()]
    def pick_light(self):
        if self.editing.get() == 'second' and not self.second: self.two.set(True); self.toggle_second()
        else: self.edit(self.editing.get())
    def toggle_behind(self): self.refresh_state(); self.show_hint(); self.request_render()
    def toggle_second(self):
        x, y = self.light_position(); self.set_second((1-x if abs(x-.5) > .1 else .95, y) if self.two.get() else None); self.edit('second' if self.second else 'lum'); self.show_hint(); self.request_render(); self.draw()      # opposite the first one
    def follow_light(self): self.lens = None; self.request_render(); self.show_hint()
    def show_hint(self):
        """Text of the top bar, and the button that ties the lens effects to the light again."""
        self.status.set(self.hint())
        self.follow.pack(anchor='w') if self.lens else self.follow.pack_forget()
    def light_position(self): return self.lum or tuple(min(1, max(0, v)) for v in engine.M[self.moment.get()]['center'])
    def eye_points(self): return self.eyes or engine.guess_eyes(self.guess)
    def pick_moment(self):
        if self.preset: self.preset = None; self.reset_sliders()      # a preset also moved the sliders
        self.look.set(self.moment.get()); self.lum = None; self.set_second(None); self.tints = {}; self.show_colors(); self.refresh_state(); self.request_render()
    def pick_look(self):
        k = self.look.get()
        if k in LOOKS: self.moment.set(k); self.pick_moment()
        else: self.use_preset(next(q for q in self.presets if q['name'] == k[1:]))
    def show_colors(self):
        for n, b in self.swatches.items(): b.swatch = self.color(n); b.draw()
        if self.open_color: c = self.color(self.open_color); self.wheel.show(c); self.code.set('#%02x%02x%02x' % c)
    def color(self, n): c = engine.tint(engine.M[self.moment.get()], **self.tints)[n][1]; return tuple(round(255*float(v)/max(c)) for v in c)
    def pick_color(self, n):
        """Open the color wheel of the main (key) or fill (sky) light in place of the sliders; '' closes it."""
        self.coloring.set(n); self.open_color = n; self.show_colors(); self.shadow = None; self.show_panel()
    def show_panel(self):
        """Under the two colors: the color wheel, the panel of a cast shadow, or the sliders of the lights."""
        now = self.picker if self.open_color else self.sliders if self.shadow is None else self.shadow_panels[self.shadow]
        for g in (self.picker, self.sliders, *self.shadow_panels.values()): g.pack(fill='x') if g is now else g.pack_forget()
        self.show_hint(); self.draw()
    def click_color(self): self.pick_color('' if self.coloring.get() == self.open_color else self.coloring.get())
    def set_color(self, c):
        """c: RGB, or None for the color of the moment."""
        if not self.ready(): return
        self.tints.pop(self.open_color, None) if c is None else self.tints.update({self.open_color: c}); self.show_colors(); self.request_render()
    def type_color(self, *a):
        t = self.code.get().strip().lstrip('#')
        try: c = tuple(int(t[i:i+2], 16) for i in (0, 2, 4)) if len(t) == 6 else None
        except ValueError: c = None
        if c and c != self.color(self.open_color): self.set_color(c)
        else: self.show_colors()      # not a color: put the current one back
    def build_picker(self, parent, e):
        p = tk.Frame(parent, bg=PANEL); self.wheel = self.track(Wheel(p, self.set_color)); self.wheel.pack(pady=(0, e(8))); g = tk.Frame(p, bg=PANEL); g.pack(fill='x', pady=(0, e(10)))
        for i, c in enumerate(QUICK): g.columnconfigure(i, weight=1); b = self.track(Button(g, '', lambda c=c: self.set_color(c), 'dot')); b.swatch = c; b.grid(row=0, column=i)
        g = tk.Frame(p, bg=PANEL); g.pack(fill='x', pady=(0, e(8))); self.code = tk.StringVar(); box = Field(g, 8, 10, self.code); box.pack(side='left'); c = box.entry; c.bind('<Return>', self.type_color); c.bind('<FocusOut>', self.type_color, add='+')
        Button(g, 'Done', lambda: self.pick_color(''), 'block').pack(side='right'); self.track(Button(g, 'Original', lambda: self.set_color(None), 'flat')).pack(side='right', padx=(0, e(4))); return p
    # --- cast shadows; s: '' for the main light, '2' for the second one
    def shadow_button(self, parent, s): self.shadow_buttons[s] = b = self.track(Button(parent, 'Cast shadow', lambda: self.open_shadow(s), 'nav')); [v.trace_add('write', lambda *a: self.show_shape(s)) for v in (self.val['cast'+s], self.styles['cast'+s])]; self.show_shape(s); return b
    def build_shadow(self, parent, e, s):
        p = tk.Frame(parent, bg=PANEL); g = tk.Frame(p, bg=PANEL); g.pack(fill='x', pady=(0, e(6))); p.tiles = {}
        for i, n in enumerate(engine.STYLES['cast']): b = p.tiles[n] = self.track(Button(g, n, lambda: self.pick_shape(s), 'thumb', self.shapes[s], n)); b.configure(width=e(79), height=e(54)); b.grid(row=i//3, column=i % 3, padx=(0, e(6) if i % 3 < 2 else 0), pady=(0, e(6)))
        for x, n, a, b, v in SHADOW: self.track(Slider(p, x, self.val[n+s], a, b, v, self.request_render)).pack(fill='x', pady=(0, e(3)))
        Button(p, 'Done', lambda: self.open_shadow(None), 'block').pack(side='right'); p.usual, p.draw = tk.Frame(p, bg=PANEL), tk.Frame(p, bg=PANEL)      # the second one is for a drawing
        self.track(Button(p.usual, 'Center', lambda: self.move_shadow(0, 0), 'link')).pack(side='left', padx=(0, e(10))); self.track(Button(p.usual, 'Remove', lambda: (self.val['cast'+s].set(0), self.request_render()), 'link')).pack(side='left')
        for n in ('Draw', 'Move'): self.track(Button(p.draw, n, lambda: (self.show_hint(), self.draw()), 'flat', self.pen, n)).pack(side='left')
        self.track(Button(p.draw, 'Undo', self.undo_line, 'link')).pack(side='left', padx=(e(8), 0)); return p
    def open_shadow(self, s):
        self.shadow = s; self.show_panel()
        if s is None or not self.ready(): return
        for n, b in self.shadow_panels[s].tiles.items():
            if b.picture is None: m = cv2.resize(engine.stencil(n)[200:883, :] if n != 'Drawing' else engine.stencil((engine.smooth_line([(.045*t*np.cos(t)-.05, .03*t*np.sin(t)-.12) for t in np.linspace(1, 14, 90)]),))[512:1024, 384:1152], (158, 108), interpolation=cv2.INTER_AREA)[..., None]; b.picture = Image.fromarray(((1-m)*(222, 184, 138)+m*(62, 50, 46)).astype(np.uint8)); b.draw()
    def show_shape(self, s): n = self.styles['cast'+s].get() if self.val['cast'+s].get() else 'None'; self.shapes[s].set(n); b = self.shadow_buttons[s]; b.note = 'Off' if n == 'None' else n; b.draw(); p = self.shadow_panels[s]; a, b = (p.draw, p.usual) if n == 'Drawing' else (p.usual, p.draw); b.pack_forget(); a.pack(side='left')
    def pick_shape(self, s):
        n = self.shapes[s].get(); v = self.val['cast'+s]
        self.styles['cast'+s].set(n); v.set(v.get() or 1); self.pen.set('Draw'); self.request_render(); self.show_hint(); self.draw()
    def on_shadow(self): return self.shadow is not None and self.open_tab == 'Light' and self.tool.get() == 'light'      # the photo then moves the shadow
    def on_drawing(self): return self.on_shadow() and self.shapes[self.shadow].get() == 'Drawing' and self.pen.get() == 'Draw'
    def add_line(self, points):
        s = self.shadow; k = {n: self.val[f'cast_{n}{s}'].get() for n in ('x', 'y', 'size', 'turn')}
        self.lines[s] = (*self.lines[s], self.scene.drawn(self.light_setup(), points, **k, front=self.val['front'+s].get(), second=s == '2'))[-80:]; self.request_render()
    def undo_line(self): self.lines[self.shadow] = self.lines[self.shadow][:-1]; self.request_render()
    def shadow_place(self): return tuple(self.val[n+self.shadow].get() for n in ('cast_x', 'cast_y'))
    def move_shadow(self, x, y): [self.val[n+self.shadow].set(min(1, max(-1, v))) for n, v in (('cast_x', x), ('cast_y', y))]; self.request_render()
    def reset_sliders(self):
        for _, n, _, _, v in ALL:
            if n != 'threshold': self.val[n].set(v)
        self.lines = {'': (), '2': ()}
        for n, v in self.styles.items(): v.set(engine.STYLES[n][0])
        self.lens = None
    def reset(self): self.reset_sliders(); self.pick_look()
    def pick_tab(self):
        self.open_tab = self.tab.get()
        for n, g in self.pages.items(): g.pack(fill='x', after=self.heads[n], pady=(round(4*self.z), round(6*self.z))) if n == self.open_tab else g.pack_forget()
        self.show_hint()
        if hasattr(self, 'canvas'): self.draw()
    def click_tab(self):
        if self.tab.get() == self.open_tab: self.tab.set('')      # second click: close it
        self.pick_tab()
    def toggle_presets(self): self.side.grid() if self.show_presets.get() else self.side.grid_remove()

    # --- presets: a look (light, colors, sliders), without what belongs to one photo
    def lay_out(self, tiles):
        for i, b in enumerate(tiles): b.grid(row=i//2, column=i % 2, padx=(0, round(12*self.z)) if i % 2 == 0 else 0, pady=(0, round(12*self.z)))
    def show_presets_list(self):
        old = {n: b.picture for n, b in self.tiles.items()}
        for b in self.shelf.winfo_children(): b.destroy(); self.cmd.remove(b)
        self.tiles = {}
        for q in self.presets:
            n = q['name']; b = self.tiles[n] = self.track(Button(self.shelf, n, self.pick_look, 'thumb', self.look, '*'+n)); b.picture = old.get(n)
            b.bind('<FocusIn>', lambda ev, b=b: (b.draw(), self.list.yview_moveto((b.winfo_rooty()-self.shelf.master.winfo_rooty()-60*self.z)/self.shelf.master.winfo_height()) if not 0 <= b.winfo_rooty()-self.list.winfo_rooty() <= self.list.winfo_height()-b.winfo_height() else None))      # keyboard: keep it in view
            b.bind('<Button-3>', lambda ev, n=n: self.preset_menu(n, ev.x_root, ev.y_root)); b.bind('<F2>', lambda ev, n=n: self.name_preset(n)); b.bind('<Delete>', lambda ev, n=n: self.delete_preset(n))
        self.lay_out([*self.tiles.values(), self.track(Button(self.shelf, 'Save this look', self.name_preset, 'add'))])
        for b in self.shelf.winfo_children(): b.state([] if self.ready() else ['disabled'])
    def preset_look(self, q):
        return self.place_lights(q['moment'], q['tints'], q['light'], q['second'], q['behind']), {**q['values'], 'styles': q['styles'], 'source': q['lens'], 'drawing': q['lines'][''], 'drawing2': q['lines']['2']}
    def use_preset(self, q):
        self.reset_sliders(); self.preset = q['name']; self.moment.set(q['moment']); self.lum = q['light']; self.set_second(q['second'], q['behind']); self.lens = q['lens']; self.lines = dict(q['lines']); self.tints = dict(q['tints'])
        for n, v in q['values'].items(): self.val[n].set(v)
        for n, v in q['styles'].items(): self.styles[n].set(v)
        self.show_colors(); self.refresh_state(); self.request_render()
    def store_presets(self): self.settings['presets'] = self.presets; update.save_settings(self.settings); self.show_presets_list()
    def preset_menu(self, n, x, y):
        if not self.ready(): return
        self.menu = popup(self.r, x, y, [('Rename', lambda: self.name_preset(n)), ('Delete', lambda: self.delete_preset(n))])
    def delete_preset(self, n):
        if not self.ready() or not self.ask(f'Delete "{n}"?', 'This preset cannot be brought back.', 'Delete', 'Cancel'): return
        if self.preset == n: self.preset = None; self.look.set(self.moment.get())
        self.presets = [q for q in self.presets if q['name'] != n]; self.store_presets()
    def name_preset(self, old=None):
        """Small window to name the current look, or to rename a preset."""
        if not self.ready(): return
        w, e, q = self.dialog(); look = dict(name='', moment=self.moment.get(), light=self.lum, second=self.second, behind=self.behind.get(), lens=self.lens, lines=dict(self.lines), tints=dict(self.tints), values=self.values(), styles=self.render_options()['styles']) if not old else next(k for k in self.presets if k['name'] == old)
        i = self.mini(*self.preset_look(look)); k = e(172), e(134); w.preview = smooth(*k, PANEL, lambda o, d: (d.rounded_rectangle((0, 0, 4*k[0]-1, 4*k[1]-1), 4*e(9), fill='white'), o.paste(i.resize(o.size, Image.LANCZOS), mask=o.convert('L').point(lambda v: 255*(v > 128))))); tk.Label(w, image=w.preview, bd=0).grid(row=0, column=0, rowspan=4, padx=(0, e(20)))
        tk.Label(w, text='Rename this preset' if old else 'Save this look', **{**q, 'font': (BOLD, 13)}).grid(row=0, column=1, sticky='w'); box = Field(w, 26, 11); box.grid(row=1, column=1, sticky='ew', pady=e(8)); name = w.name = w.first = box.entry; name.insert(0, old or ''); name.select_range(0, 'end')
        note = w.note = tk.Label(w, text='Keeps the light, colors, sliders and effects.', **{**q, 'fg': GREY}); note.grid(row=2, column=1, sticky='w')
        def ok(*a):
            n = name.get().strip()[:24]
            if not n: note['text'] = 'Type a name first.'; return
            if n != old and any(k['name'] == n for k in self.presets) and not self.ask(f'Replace "{n}"?', 'A preset already has this name.', 'Replace', 'Cancel'): return
            new = {**look, 'name': n}; at = next((j for j, k in enumerate(self.presets) if k['name'] == (old or n)), len(self.presets)); l = list(self.presets); l[at:at+1] = [new]; self.presets = [k for k in l if k is new or k['name'] != n]
            w.destroy(); self.store_presets(); self.tiles[n].picture = i; self.tiles[n].draw()
            if not old or self.preset == old: self.preset = n; self.look.set('*'+n)
        g = tk.Frame(w, bg=PANEL); g.grid(row=3, column=1, sticky='w', pady=(e(12), 0)); Button(g, 'Rename' if old else 'Save preset', ok, 'primary').pack(side='left'); Button(g, 'Cancel', w.destroy).pack(side='left', padx=e(6)); name.bind('<Return>', ok); self.naming = w
    def explain_upscale(self): self.status.set('Saves at {1} × {0}. Takes longer.'.format(*(2*v for v in self.im.shape[:2])) if self.double.get() else self.hint())
    def pick_tool(self): self.show_original.set(False); self.show_hint(); self.draw()

    # --- mouse and keyboard
    def locate(self, ev): x, y, l, h = self.image_box; return min(1, max(0, (ev.x-x)/l)), min(1, max(0, (ev.y-y)/h))
    def remember(self): self.history = self.history[-19:]+[(self.clean, self.faces, self.eyes)]
    def on_press(self, ev):
        self.canvas.configure(highlightcolor=BACK)      # the frame around the photo only helps with the keyboard
        self.canvas.focus_set()
        if not self.ready() or self.show_original.get(): return
        self.start = p = self.locate(ev); o = self.tool.get()
        if o == 'light' and self.light_off(): return
        self.gesture = o
        if self.on_drawing(): self.gesture = 'draw'; self.stroke = []
        elif self.on_shadow(): self.grabbed = self.shadow_place()
        elif o == 'light' and self.second and not self.on_lens(): _, _, w, h = self.image_box; self.edit(min(('lum', 'second'), key=lambda n: np.hypot(*((a-b)*s for a, b, s in zip(p, self.second if n == 'second' else self.light_position(), (w, h))))))      # the nearest one
        if o == 'eyes': self.remember(); self.eye_mask = int(np.argmin([np.hypot(x-p[0], y-p[1]) for x, y in self.eye_points()]))
        elif o == 'eraser': self.stroke = []
        self.on_drag(ev)
    def on_drag(self, ev):
        if getattr(self, 'gesture', None) is None: return
        x, y = self.locate(ev); a, b = self.start
        if self.gesture == 'light':
            if self.on_shadow(): return self.move_shadow(self.grabbed[0]+x-a, self.grabbed[1]+y-b)      # by as much as the mouse: no jump
            if self.on_lens(): self.lens = (x, y); self.show_hint()
            else: setattr(self, self.moving, (x, y))
            self.request_render()
        elif self.gesture == 'face': self.draft_face = ((a+x)/2, (b+y)/2, max(abs(x-a)/2, .001), max(abs(y-b)/2, .001))
        elif self.gesture == 'eyes': q = list(self.eye_points()); q[self.eye_mask] = (x, y); self.eyes = tuple(q); self.faces = self.faces or (self.guess,)
        else: self.stroke.append((x, y))
        self.draw()
    def on_release(self, ev):
        o = getattr(self, 'gesture', None); self.gesture = None
        if o == 'draw' and self.stroke: l, self.stroke = self.stroke, None; self.add_line(l)
        elif o == 'face' and self.draft_face:
            if min(self.draft_face[2:]) > .01: self.remember(); self.set_face(self.draft_face)      # a plain click changes nothing
            self.draft_face = None
        elif o == 'eraser' and self.stroke:
            h, w = self.im.shape[:2]; z = np.zeros((h, w), np.uint8); e = max(2, round(.025*min(h, w))); t = np.int32([(x*(w-1), y*(h-1)) for x, y in self.stroke])
            cv2.polylines(z, [t], False, 255, e); [cv2.circle(z, tuple(map(int, q)), e//2, 255, -1) for q in t]
            self.stroke = None; self.remember(); self.clean = engine.erase(self.clean, z); self.version += 1
        if o in ('face', 'eyes', 'eraser'): self.request_render(); self.draw()
    def set_face(self, v):
        """Replace the face at this place, or add one."""
        inside = lambda p, q: ((p[0]-q[0])/q[2])**2+((p[1]-q[1])/q[3])**2 < 1; n = len(self.faces)
        i = min((i for i, q in enumerate(self.faces) if inside(v, q) or inside(q, v)), key=lambda i: np.hypot(self.faces[i][0]-v[0], self.faces[i][1]-v[1]), default=n)
        self.faces = self.faces[:i]+(v,)+self.faces[i+1:]; self.eyes = self.eyes[:2*i]+engine.guess_eyes(v)+self.eyes[2*i+2:]
    def on_arrow(self, dx, dy):
        """Move the lens effect, the cast shadow, or the light that was moved last."""
        if not self.ready() or self.tool.get() != 'light' or self.light_off(): return
        if self.on_shadow(): x, y = self.shadow_place(); return self.move_shadow(x+dx, y+dy)
        n = 'lens' if self.on_lens() else self.moving; x, y = getattr(self, n) or self.light_position(); setattr(self, n, (min(1, max(0, x+dx)), min(1, max(0, y+dy)))); self.request_render()
    def undo(self):
        if self.history: self.clean, self.faces, self.eyes = self.history.pop(); self.version += 1; self.request_render()

if __name__ == '__main__':
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)      # sharp text on scaled displays
    except (AttributeError, OSError): pass
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(update.NAME)      # our logo in the taskbar instead of the Python one
    r = tk.Tk(); r.withdraw(); App(r); r.deiconify(); r.mainloop()      # shown once complete
