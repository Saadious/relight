# Relight window: python window.py
import os, ctypes, threading, traceback, tkinter as tk, cv2, numpy as np
from concurrent.futures import Future, ThreadPoolExecutor
from tkinter import colorchooser, filedialog, messagebox
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk
import engine, update
from depth import depth_map, find_faces
from widgets import Button, Slider, BACK, PANEL, LINE, DIM, GREY, TEXT
NAMES = {'dawn': 'Dawn', 'midday': 'Midday', 'golden_hour': 'Golden hour', 'sunset': 'Sunset', 'blue_hour': 'Blue hour', 'night': 'Night'}
TOOLS = {'light': ('Light', 'Drag the light across the photo.'), 'face': ('Face', 'Drag a box around a face, corner to corner.'),
          'eyes': ('Eyes', 'Drag each red dot onto an eye.'), 'eraser': ('Eraser', 'Paint over the text to remove, then release.')}
SLIDERS = {'Light': (('Strength', 'strength', 0, 2, 1), ('Side / Front', 'front', .3, 3, 1), ('Shadow softness', 'softness', .3, 3, 1), ('Shadow darkness', 'darkness', 0, 1.6, 1), ('Fill strength', 'fill_light', 0, 2, 1)),
            'Background': (('Brightness', 'backdrop', 0, 2, 1), ('Blur', 'blur_amount', 0, 1, 0), ('Haze', 'haze', 0, 1, 0)),
            'Image': (('Exposure', 'exposure', -1, 1, 0), ('Cool / Warm', 'warmth', -1, 1, 0), ('Saturation', 'saturation', 0, 2, 1)),
            'Effects': (('Contrast', 'contrast', 0, 3, 0), ('Grain', 'grain', 0, 3, 0), ('Vignette', 'vignette', 0, 2, 0), ('Glow', 'glow', 0, 3, 0), ('Faded blacks', 'fade', 0, 3, 0)),
            'Fix': (('Background separation', 'threshold', .05, .95, .35),)}      # label, setting, minimum, maximum, start value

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

def thumbnails(im, depth, threshold, faces):
    """The six moments as small images framed on the faces."""
    s = engine.Scene(*engine.shrink(im, depth, 220), threshold, faces); face = np.mean(s.faces, 0); H, W = s.h.shape; w = min(W, round(H*1.04)); h = min(H, round(w/1.04)); x, y = (int(min(max(c*T-t/2, 0), T-t)) for c, T, t in ((face[0], W, w), (face[1], H, h)))
    return {n: Image.fromarray(s.render(engine.M[n])[y:y+h, x:x+w, ::-1]) for n in NAMES}

class App:
    def __init__(self, root):
        self.r = root; self.pool = ThreadPoolExecutor(1); self.im = self.rendered = self.scene = self.key = self.lum = self.draft_face = self.stroke = None
        self.version = 0; self.history = []; self.rendering = self.dirty = self.busy = False; self.image_box = (0, 0, 1, 1)
        self.z = z = root.winfo_fpixels('1i')/96; e = lambda v: round(v*z); q = lambda s, *f: dict(bg=s['bg'], fg=f[0] if f else TEXT, font=('Segoe UI', 10))
        root.iconbitmap(default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'relight.ico')); root.title(update.NAME); root.geometry(f'{min(e(1200), root.winfo_screenwidth()-40)}x{min(e(780), root.winfo_screenheight()-100)}'); root.minsize(e(1000), e(600)); root.configure(bg=BACK); root.report_callback_exception = lambda t, e, tb: self.show_error(e)
        self.moment, self.tool, self.tab, self.show_original = tk.StringVar(value='golden_hour'), tk.StringVar(value='light'), tk.StringVar(value='Light'), tk.BooleanVar()
        self.val = {n: tk.DoubleVar(value=v) for l in SLIDERS.values() for _, n, _, _, v in l}; self.cmd = []; self.tints = {}
        root.columnconfigure(0, weight=1); root.rowconfigure(1, weight=1)
        top = tk.Frame(root, bg=PANEL, padx=e(14), pady=e(9)); top.grid(row=0, column=0, columnspan=2, sticky='ew')
        self.track(Button(top, 'Save', self.save, 'primary')).pack(side='right', padx=(e(6), 0)); self.track(Button(top, 'Contact sheet', self.save_contact_sheet)).pack(side='right')
        self.open_button = Button(top, 'Open', self.open_dialog); self.open_button.pack(side='right'); self.track(Button(top, 'Before / After', self.draw, var=self.show_original)).pack(side='right')
        Button(top, 'Settings', self.open_settings).pack(side='right'); self.update_button = Button(top, 'Update available', self.open_settings, 'block'); self.panel = None; self.found = None; self.progress = 0; self.settings = update.load_settings(); self.update_text = tk.StringVar(value='')
        self.file_name, self.status = tk.StringVar(), tk.StringVar(value='Open a character photo, or drop one here.')
        tk.Label(top, text='Relight', **{**q(top), 'font': ('Segoe UI Semibold', 10)}).pack(side='left', padx=(0, e(12))); tk.Label(top, textvariable=self.file_name, **q(top)).pack(side='left'); tk.Label(top, textvariable=self.status, anchor='w', **q(top, GREY)).pack(side='left', fill='x', expand=True, padx=(e(8), 0))
        p = tk.Frame(root, bg=PANEL, padx=e(20), pady=e(16), width=e(288)); p.grid(row=1, column=1, rowspan=2, sticky='ns'); p.pack_propagate(False)
        g = tk.Frame(p, bg=BACK, padx=e(3), pady=e(3)); g.pack(fill='x'); g.columnconfigure((0, 1, 2, 3), weight=1, uniform='x')
        for i, (k, v) in enumerate(TOOLS.items()): self.track(Button(g, v[0], self.pick_tool, 'tool', self.tool, k, k)).grid(row=0, column=i, sticky='ew')
        g = tk.Frame(p, bg=PANEL); g.pack(fill='x', pady=(e(16), 0)); g.columnconfigure((0, 1, 2, 3), weight=1); self.pages = {}; self.swatches = {}
        for i, n in enumerate(SLIDERS): Button(g, n, self.pick_tab, 'tab', self.tab, n).grid(row=0, column=i, sticky='w')
        tk.Frame(p, bg=LINE, height=1).pack(fill='x', pady=(0, e(16))); self.page = tk.Frame(p, bg=PANEL); self.page.pack(fill='x')
        for name, l in SLIDERS.items():
            g = self.pages[name] = tk.Frame(self.page, bg=PANEL)
            if name == 'Light':
                k = tk.Frame(g, bg=PANEL); k.pack(fill='x', pady=(0, e(12))); k.columnconfigure((0, 1), weight=1, uniform='x')
                for i, (n, x) in enumerate(dict(key='Light color', sky='Fill color').items()): b = self.swatches[n] = self.track(Button(k, x, lambda n=n: self.pick_color(n), 'color')); b.grid(row=0, column=i, sticky='w')
            for x, n, a, b, v in l: self.track(Slider(g, x, self.val[n], a, b, v, self.request_render)).pack(fill='x', pady=(0, e(11)))
            if name == 'Fix': self.track(Button(g, 'Undo fix', self.undo, 'block')).pack(anchor='w', pady=(e(4), 0))
        self.track(Button(p, 'Reset adjustments', self.reset, 'block')).pack(side='bottom', fill='x'); self.pick_tab(); self.show_colors()
        g = tk.Frame(root, bg=BACK); g.grid(row=2, column=0, pady=(0, e(12))); self.film = {n: self.track(Button(g, t, self.pick_moment, 'thumb', self.moment, n)) for n, t in NAMES.items()}
        for b in self.film.values(): b.pack(side='left', padx=e(5))
        self.canvas = c = tk.Canvas(root, bg=BACK, highlightthickness=1, highlightbackground=BACK, highlightcolor=LINE, takefocus=1, width=1, height=1); c.grid(row=1, column=0, sticky='nsew', padx=e(10), pady=e(10))
        c.bind('<Configure>', lambda e: self.draw()); c.bind('<Button-1>', self.on_press); c.bind('<B1-Motion>', self.on_drag); c.bind('<ButtonRelease-1>', self.on_release)
        for t, d in dict(Left=(-.03, 0), Right=(.03, 0), Up=(0, -.03), Down=(0, .03)).items(): c.bind(f'<{t}>', lambda e, d=d: self.on_arrow(*d))
        root.bind('<Control-o>', lambda e: self.busy or self.open_dialog()); root.bind('<Control-s>', lambda e: self.ready() and self.save()); root.bind('<Control-z>', lambda e: self.ready() and self.undo())
        self.refresh_state(); self.dropped = None; accept_drops(root, self.on_drop)
        dark_title_bar(root)
        if self.settings['check_updates']: self.check_updates(quiet=True)

    # --- construction
    def track(self, w): self.cmd.append(w); return w
    def ready(self): return self.im is not None and not self.busy
    def refresh_state(self):
        for w in self.cmd: w.state([] if self.ready() else ['disabled'])
        self.open_button.state(['disabled'] if self.busy else [])
    def show_error(self, e):
        traceback.print_exception(e); messagebox.showerror('Relight', f'Something went wrong: {e}', parent=self.r)

    # --- background work: one job at a time, the window stays responsive
    def wait_for(self, task, done):
        if not task.done(): self.r.after(20, self.wait_for, task, done)
        else: done(task)
    def run_long(self, message, f, done):
        self.busy = True; self.refresh_state(); self.status.set(message)
        def finish(t):
            self.busy = False; self.status.set(TOOLS[self.tool.get()][1])
            try:
                if t.exception(): self.show_error(t.exception())
                else: done(t.result())
            finally: self.refresh_state()
            if self.dropped: c, self.dropped = self.dropped, None; self.load(c)
        self.wait_for(self.pool.submit(f), finish)
    def request_render(self):
        self.dirty = True
        if self.im is None or self.rendering: return
        self.dirty, self.rendering = False, True; k = (self.version, *self.scene_setup()); im, depth, p, o = self.clean, self.depth, self.light_setup(), self.render_options()
        def f():
            if k != self.key: self.scene = engine.Scene(*engine.shrink(im, depth, 450), *k[1:]); self.key = k
            return self.scene.render(p, **o)
        def done(t):
            self.rendering = False
            if t.exception(): return self.show_error(t.exception())
            self.rendered = t.result(); self.draw()
            if self.dirty: self.request_render()
        self.wait_for(self.pool.submit(f), done)
    def light_setup(self): p = engine.tint(engine.M[self.moment.get()], **self.tints); return p if self.lum is None else engine.move_light(p, *self.lum)
    def scene_setup(self): return self.val['threshold'].get(), self.faces, self.eyes      # no face: the engine guesses one
    def render_options(self): return {n: self.val[n].get() for n in self.val if n != 'threshold'}

    # --- settings and updates
    def in_background(self, f, done):
        """Its own thread: a slow connection must not hold the renders, nor the window when it closes."""
        t = Future()
        def run():
            try: t.set_result(f())
            except Exception as e: t.set_exception(e)
        threading.Thread(target=run, daemon=True).start(); self.wait_for(t, done)
    def open_settings(self):
        if self.panel and self.panel.winfo_exists(): self.panel.lift(); return
        e = lambda v: round(v*self.z); self.panel = w = tk.Toplevel(self.r, bg=PANEL, padx=e(24), pady=e(20)); w.title('Settings'); w.transient(self.r); w.resizable(False, False); w.bind('<Escape>', lambda ev: w.destroy())
        w.geometry(f'+{self.r.winfo_rootx()+self.r.winfo_width()//2-e(190)}+{self.r.winfo_rooty()+e(120)}'); q = dict(bg=PANEL, fg=TEXT, font=('Segoe UI', 10), anchor='w'); tk.Label(w, text=f'{update.NAME} {update.VERSION}', **{**q, 'font': ('Segoe UI Semibold', 11)}).pack(fill='x')
        v = tk.BooleanVar(w, self.settings['check_updates'])
        def change(): self.settings['check_updates'] = v.get(); update.save_settings(self.settings)
        w.choice = tk.Checkbutton(w, text='Check for updates at startup', variable=v, command=change, selectcolor=BACK, activebackground=PANEL, activeforeground=TEXT, highlightthickness=1, highlightbackground=PANEL, bd=0, **q); w.choice.variable = v; w.choice.pack(fill='x', pady=(e(12), e(12)))
        self.update_action = Button(w, 'Download and install' if self.found else 'Check now', self.act_on_update, 'block'); self.update_action.pack(fill='x'); tk.Label(w, textvariable=self.update_text, wraplength=e(330), justify='left', height=2, width=46, **{**q, 'fg': GREY, 'anchor': 'nw'}).pack(fill='x', pady=(e(10), 0)); self.show_update(); dark_title_bar(w)
    def show_update(self, text=None, working=False):
        """Bring the button and the text in line with what is known."""
        if text is not None: self.update_text.set(text); self.updating = working
        if self.panel and self.panel.winfo_exists(): b = self.update_action; b.label = 'Download and install' if self.found else 'Check now'; b.state(['disabled'] if getattr(self, 'updating', False) else [])
    def act_on_update(self): self.install_update() if self.found else self.check_updates()
    def check_updates(self, quiet=False):
        self.show_update('Checking...', True)
        def done(t):
            if t.exception(): traceback.print_exception(t.exception()); return self.show_update('' if quiet else 'Could not check for updates. Is this PC online?')
            u = t.result()
            if u is None: return self.show_update('' if quiet else 'You have the latest version.')
            if not update.EXE: return self.show_update(f"Version {u['version']} is available on GitHub.")      # started from the source code: nothing to replace
            self.found = u; self.show_update(f"Version {u['version']} is available ({u['size']//10**6} MB)."); self.update_button.pack(side='right', padx=(0, round(6*self.z)))
        self.in_background(update.find_update, done)
    def install_update(self):
        u = self.found; self.progress = 0; self.show_update('Downloading...', True)
        def tick():
            if self.updating: self.update_text.set(f'Downloading... {100*self.progress:.0f} %'); self.r.after(200, tick)
        def done(t):
            if t.exception(): traceback.print_exception(t.exception()); return self.show_update(f'The update failed, nothing was changed: {t.exception()}')
            self.found = None; self.update_button.pack_forget(); self.show_update(f"Version {u['version']} is installed. It will be used at the next start.", True)
            if messagebox.askyesno('Relight', f"Version {u['version']} is installed. Restart now?\n\nUnsaved changes will be lost.", parent=self.r): update.restart(); self.r.destroy()
        self.in_background(lambda: update.install(u, lambda v: setattr(self, 'progress', v)), done); tick()

    # --- files
    def open_dialog(self):
        c = filedialog.askopenfilename(parent=self.r, title='Open a photo', filetypes=[('Photos', '*.webp *.png *.jpg *.jpeg *.bmp')])
        if c: self.load(c)
    def on_drop(self, c):
        if self.busy: self.dropped = c      # opened as soon as the current job is done
        else: self.load(c)
    def load(self, path_in, depth=None):
        def f():
            im = read_image(path_in); d = depth_map(im[..., ::-1]) if depth is None else depth
            q = find_faces(im); v = tuple(c for c, _ in q); s = engine.guess_threshold(d, v); return im, d, s, engine.guess_face(d, s), v, sum((o for _, o in q), ()), thumbnails(im, d, s, v)
        def done(q):
            self.im, self.depth, s, self.guess, self.faces, self.eyes, thumbs = q; self.clean = self.im; self.path_in = os.path.abspath(path_in); self.version += 1; self.history = []; self.lum = self.rendered = None
            self.val['threshold'].set(s); self.show_original.set(False); n = os.path.basename(path_in); self.r.title(f'{update.NAME} - {n}'); self.file_name.set(n if len(n) < 31 else n[:14]+'...'+n[-14:]); self.request_render()
            for m, i in thumbs.items(): self.film[m].picture = i; self.film[m].draw()
        self.run_long('Computing depth, a few seconds (about 30 without a graphics card)...', f, done)
    def ask_name(self, suffix):
        folder, name = os.path.split(self.path_in)
        c = filedialog.asksaveasfilename(parent=self.r, title='Save as PNG and JPG', initialdir=folder, initialfile=f'{os.path.splitext(name)[0]}_{suffix}', confirmoverwrite=False)
        if not c: return None
        b, e = os.path.splitext(c); b = b if e.lower() in ('.png', '.jpg', '.jpeg') else c
        if any(os.path.normcase(os.path.abspath(b+x)) == os.path.normcase(self.path_in) for x in ('.png', '.jpg')):
            messagebox.showwarning('Relight', 'This name would replace the original photo. Please choose another one.', parent=self.r); return None
        existing = [os.path.basename(b+x) for x in ('.png', '.jpg') if os.path.exists(b+x)]
        return b if not existing or messagebox.askyesno('Relight', f"Replace {' and '.join(existing)}?", parent=self.r) else None
    def saved(self, b): self.status.set(f'Saved: {os.path.basename(b)}.png and .jpg')
    def save(self):
        b = self.ask_name(NAMES[self.moment.get()].lower().replace(' ', '_'))
        if not b: return
        im, depth, k, p, o = self.clean, self.depth, self.scene_setup(), self.light_setup(), self.render_options()
        def f(): write_image(b, engine.Scene(im, depth, *k).render(p, **o)); return b
        self.run_long('Saving at full size...', f, self.saved)
    def save_contact_sheet(self):
        b = self.ask_name('contact_sheet')
        if not b: return
        im, depth, k, o = self.clean, self.depth, self.scene_setup(), self.render_options()
        def f():      # every moment keeps its own light position and colors
            s = engine.Scene(*engine.shrink(im, depth, 720), *k); write_image(b, contact_sheet({n: s.render(engine.M[n], **o) for n in NAMES})); return b
        self.run_long('Creating the contact sheet...', f, self.saved)

    # --- display
    def draw(self):
        c = self.canvas; c.delete('all'); L, H = c.winfo_width(), c.winfo_height()
        if self.im is None: c.create_text(L/2, H/2, text='Drop a photo here', fill=DIM, font=('Segoe UI', 14)); return
        i = self.im if self.show_original.get() or self.rendered is None else self.rendered; h, w = self.im.shape[:2]; q = min((L-16)/w, (H-16)/h)
        if q <= 0: return
        lw, lh = max(1, round(w*q)), max(1, round(h*q)); ox, oy = (L-lw)//2, (H-lh)//2; self.image_box = (ox, oy, lw, lh)
        self.picture = ImageTk.PhotoImage(Image.fromarray(cv2.resize(i, (lw, lh), interpolation=cv2.INTER_AREA if lw < i.shape[1] else cv2.INTER_CUBIC)[..., ::-1]), master=self.r); c.create_image(ox, oy, image=self.picture, anchor='nw')
        if self.show_original.get(): return
        disc = lambda x, y, a, b, **o: c.create_oval(ox+(x-a)*lw, oy+(y-b)*lh, ox+(x+a)*lw, oy+(y+b)*lh, **o); o = self.tool.get(); u = 1/lw, 1/lh
        if o == 'light':
            x, y = self.light_position()
            t = round(26*self.z); i = Image.new('RGBA', (4*t, 4*t)); d = ImageDraw.Draw(i); q = 4*t/26; [d.ellipse((13*q-r*q, 13*q-r*q, 13*q+r*q, 13*q+r*q), outline=l, fill=f, width=round(k*q)) for r, l, f, k in ((13, '#000000a0', None, 4), (12, 'white', None, 2), (6, None, self.color('key'), 0))]
            self.marker = ImageTk.PhotoImage(i.resize((t, t), Image.LANCZOS), master=self.r); c.create_image(ox+x*lw, oy+y*lh, image=self.marker)
        elif o == 'face': [disc(*v, outline=l, width=k) for v in ([self.draft_face] if self.draft_face else self.faces or [self.guess]) for l, k in (('black', 4), ('white', 2))]
        elif o == 'eyes':
            for x, y in self.eye_points(): disc(x, y, 8*u[0], 8*u[1], outline='#ff4d4d', width=3)
        elif self.stroke:
            e = max(2, .025*min(lw, lh)); t = [(ox+x*lw, oy+y*lh) for x, y in self.stroke]; c.create_line(*sum(t+t[-1:], ()), fill='#ff4d4d', width=e, capstyle='round', joinstyle='round')
    def light_position(self): return self.lum or tuple(min(1, max(0, v)) for v in engine.M[self.moment.get()]['center'])
    def eye_points(self): return self.eyes or engine.guess_eyes(self.guess)
    def pick_moment(self): self.lum = None; self.tints = {}; self.show_colors(); self.request_render()
    def show_colors(self):
        for n, b in self.swatches.items(): b.swatch = self.color(n); b.draw()
    def color(self, n): c = engine.tint(engine.M[self.moment.get()], **self.tints)[n][1]; return tuple(round(255*float(v)/max(c)) for v in c)
    def pick_color(self, n):
        c = colorchooser.askcolor('#%02x%02x%02x' % self.color(n), parent=self.r, title='Light color' if n == 'key' else 'Fill color')[0]
        if c: self.tints[n] = c; self.show_colors(); self.request_render()
    def reset(self):
        for l in SLIDERS.values():
            for _, n, _, _, v in l:
                if n != 'threshold': self.val[n].set(v)
        self.pick_moment()
    def pick_tab(self):
        for n, g in self.pages.items(): g.pack(fill='x') if n == self.tab.get() else g.pack_forget()
    def pick_tool(self): self.show_original.set(False); self.status.set(TOOLS[self.tool.get()][1]); self.draw()

    # --- mouse and keyboard
    def locate(self, ev): x, y, l, h = self.image_box; return min(1, max(0, (ev.x-x)/l)), min(1, max(0, (ev.y-y)/h))
    def remember(self): self.history = self.history[-19:]+[(self.clean, self.faces, self.eyes)]
    def on_press(self, ev):
        self.canvas.focus_set()
        if not self.ready() or self.show_original.get(): return
        self.start = p = self.locate(ev); o = self.tool.get(); self.gesture = o
        if o == 'eyes': self.remember(); self.eye_mask = int(np.argmin([np.hypot(x-p[0], y-p[1]) for x, y in self.eye_points()]))
        elif o == 'eraser': self.stroke = []
        self.on_drag(ev)
    def on_drag(self, ev):
        if getattr(self, 'gesture', None) is None: return
        x, y = self.locate(ev); a, b = self.start
        if self.gesture == 'light': self.lum = (x, y); self.request_render()
        elif self.gesture == 'face': self.draft_face = ((a+x)/2, (b+y)/2, max(abs(x-a)/2, .001), max(abs(y-b)/2, .001))
        elif self.gesture == 'eyes': q = list(self.eye_points()); q[self.eye_mask] = (x, y); self.eyes = tuple(q); self.faces = self.faces or (self.guess,)
        else: self.stroke.append((x, y))
        self.draw()
    def on_release(self, ev):
        o = getattr(self, 'gesture', None); self.gesture = None
        if o == 'face' and self.draft_face:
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
        if self.ready() and self.tool.get() == 'light': x, y = self.light_position(); self.lum = (min(1, max(0, x+dx)), min(1, max(0, y+dy))); self.request_render()
    def undo(self):
        if self.history: self.clean, self.faces, self.eyes = self.history.pop(); self.version += 1; self.request_render()

if __name__ == '__main__':
    try: ctypes.windll.shcore.SetProcessDpiAwareness(1)      # sharp text on scaled displays
    except (AttributeError, OSError): pass
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(update.NAME)      # our logo in the taskbar instead of the Python one
    r = tk.Tk(); App(r); r.mainloop()
