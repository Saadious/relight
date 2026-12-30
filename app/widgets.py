# Buttons, sliders and icons, drawn large and scaled down: tkinter alone has no smooth rounded corners
import colorsys, ctypes, functools, glob, os, tkinter as tk, numpy as np
from tkinter import font as tkfont
from PIL import Image, ImageChops, ImageDraw, ImageTk
BACK, SIDE, PANEL, RAISED, LINE, DIM, GREY, TEXT, FOCUS = '#3b3b3b', '#333333', '#2c2c2c', '#4d4d4d', '#5a5a5a', '#858585', '#bcbcbc', '#f3f3f3', '#6aa7ff'      # neutral greys: they do not tint the photo
FONT, MEDIUM, BOLD = 'Bricolage Grotesque', 'Bricolage Grotesque Medium', 'Bricolage Grotesque SemiBold'
for p in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', '*.ttf')): ctypes.windll.gdi32.AddFontResourceExW(p, 0x10, 0)      # for this program only, nothing is installed
S = 4      # supersampling factor

def frame_style(w, *l):
    """Frame drawn by Windows 11 (Windows 10 ignores it). 33, 2: round corners; 34: border color; 35: title bar color."""
    for n, v in l or ((33, 2), (34, 0x5a5a5a)): ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(w.wm_frame(), 16)), n, ctypes.byref(ctypes.c_int(v)), 4)

def smooth(w, h, background, f):
    i = Image.new('RGB', (w*S, h*S), background); f(i, ImageDraw.Draw(i)); return ImageTk.PhotoImage(i.resize((w, h), Image.LANCZOS))

def icon(d, name, x, y, k, c):
    """Draw the icon in a square of 18 units of k pixels, top left corner at (x, y)."""
    t = round(1.6*k); P = lambda *q: [(x+a*k, y+b*k) for a, b in q]; disc = lambda cx, cy, a, b, **o: d.ellipse(P((cx-a, cy-b), (cx+a, cy+b)), **o)
    def segment(*q): d.line(P(*q), fill=c, width=t, joint='curve'); [disc(a, b, .8, .8, fill=c) for a, b in q]
    if name == 'light':
        disc(9, 9, 3.8, 3.8, outline=c, width=t)
        for a, b in ((0, 1), (1, 0), (.7, .7), (.7, -.7)):
            for s in (-1, 1): segment((9+s*a*6, 9+s*b*6), (9+s*a*7.4, 9+s*b*7.4))
    elif name == 'face':
        disc(9, 9, 5.8, 7.8, outline=c, width=t); d.arc(P((6.4, 8.2), (11.6, 13)), 30, 150, fill=c, width=t); disc(7, 7.6, .9, .9, fill=c); disc(11, 7.6, .9, .9, fill=c)
    elif name == 'eyes':
        b = lambda s: [((1-u)**2*1.5+2*u*(1-u)*9+u*u*16.5, 9+s*2*u*(1-u)*11) for u in (i/14 for i in range(15))]; segment(*b(-1)); segment(*b(1)); disc(9, 9, 2.6, 2.6, outline=c, width=t)
    elif name == 'settings':
        for v, a in ((5.5, 11), (12.5, 7)): segment((2, v), (a-2, v)); segment((a+2, v), (16, v)); disc(a, v, 2, 2, outline=c, width=t)
    elif name == 'photo': d.rounded_rectangle(P((2, 3), (16, 15)), 2*k, outline=c, width=t); segment((3, 12.5), (6.5, 9), (9.5, 12), (11.8, 9.8), (15, 12.6)); disc(11.8, 6.4, 1.2, 1.2, outline=c, width=t)
    elif name == 'presets': [d.rounded_rectangle(P((x, y), (x+5.6, y+5.6)), 1.4*k, outline=c, width=t) for x in (2.6, 9.8) for y in (2.6, 9.8)]
    elif name == 'plus': segment((9, 4), (9, 14)); segment((4, 9), (14, 9))
    elif name == 'minus': segment((4, 9), (14, 9))
    elif name == 'check': segment((3.5, 9.5), (7.5, 13.5), (14.5, 5))
    elif name == 'next': segment((7, 4.5), (11.5, 9), (7, 13.5))
    elif name == 'close': segment((5, 5), (13, 13)); segment((5, 13), (13, 5))
    elif name == 'eraser': segment((6.5, 15.5), (2.5, 11.5), (10.5, 3.5), (15.5, 8.5), (8.5, 15.5)); segment((6.5, 7.5), (11.5, 12.5)); segment((6, 15.5), (16, 15.5))

@functools.lru_cache(None)
def loader(i, size, steps=48):
    """Step i of the loading ring: the ball of the logo, lit by a light that travels around it."""
    z = size*3; c, q, w = z/2, .43*z, max(3, round(.026*z)); a = 2*np.pi*i/steps-np.pi/2; lx, ly = np.cos(a), np.sin(a); key = np.array((255, 164, 92))
    Y, X = (np.mgrid[0:z, 0:z]-c)/(.27*z); d = X*X+Y*Y; side = X*lx+Y*ly; up = np.sqrt(np.clip(1-d, 0, 1))
    ball = key*np.clip(.86*side+.45*up, 0, 1)[..., None]**1.2+np.array((84, 112, 214))*.85*np.clip(.1*up-.8*side, 0, 1)[..., None]+14
    im = Image.fromarray(np.dstack([np.clip(ball, 0, 255), 255*(d <= 1)]).astype(np.uint8), 'RGBA'); g = ImageDraw.Draw(im); box = (c-q, c-q, c+q, c+q); g.ellipse(box, outline='#6a6a6a', width=w)
    for j in range(60): k = (1-j/60)**1.4; b = np.degrees(a)-2.2*j; g.arc(box, b-2.6, b, fill=tuple(int(v) for v in key*k+106*(1-k)), width=w)
    x, y = c+(q-w/2)*lx, c+(q-w/2)*ly
    for s, f in ((.058, '#ffffff'), (.038, '#ffa45c')): g.ellipse((x-s*z, y-s*z, x+s*z, y+s*z), fill=f)
    return im.resize((size, size), Image.LANCZOS)

class Base(tk.Canvas):
    """Drawn area usable with mouse and keyboard (the blue ring only shows for the keyboard)."""
    def __init__(self, parent, w, h):
        self.z = parent.winfo_fpixels('1i')/96; super().__init__(parent, width=round(w*self.z), height=round(h*self.z), bg=parent['bg'], highlightthickness=0, takefocus=1); self.disabled = self.hover = False
        for e in ('<Configure>', '<FocusIn>', '<FocusOut>'): self.bind(e, lambda ev: self.draw())
    def state(self, l): self.disabled = 'disabled' in l; self.configure(takefocus=0 if self.disabled else 1, cursor='' if self.disabled else 'hand2'); self.draw()
    def focus_ring(self, d, w, h, r):
        if self.focus_get() == self: d.rounded_rectangle((0, 0, w*S-1, h*S-1), r, outline=FOCUS, width=round(2*self.z*S))

class Button(Base):
    """kind: flat, toggle, switch (label on the left, switch at the right edge), row (line of a menu), nav (opens a panel, note: text on the right), primary, block, link, icon, tool, section, thumb, add, color, dot; var and value: the choice whose state it shows."""
    def __init__(self, parent, label, action, kind='flat', var=None, value=True, icon=None):
        self.label_font = tkfont.Font(parent, family=BOLD if kind in ('primary', 'section') else FONT if kind in ('tool', 'color', 'link') else MEDIUM, size=9 if kind == 'tool' else 11 if kind == 'section' else 10); z = parent.winfo_fpixels('1i')/96; l = self.label_font.measure(label)/z
        w, h = dict(tool=(58, 58), icon=(36, 36), section=(60, 37), thumb=(123, 96), add=(123, 96), color=(l+38, 34), toggle=(l+66, 36), switch=(l+60, 36), row=(l+56, 32), nav=(l+110, 36), dot=(28, 28), link=(l+8, 28)).get(kind, (l+28, 36)); super().__init__(parent, w, h)
        self.label, self.action, self.kind, self.var, self.value, self.icon, self.picture, self.swatch, self.note = label, action, kind, var, value, icon, None, PANEL, ''
        if var is not None: n = var.trace_add('write', lambda *a: self.draw()); self.bind('<Destroy>', lambda e: var.trace_remove('write', n))
        for e, v in (('<Enter>', True), ('<Leave>', False)): self.bind(e, lambda ev, v=v: (setattr(self, 'hover', v), self.draw()))
        self.bind('<ButtonRelease-1>', lambda e: 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height() and self.trigger()); self.bind('<space>', lambda e: self.trigger()); self.bind('<Return>', lambda e: self.trigger())
    def rename(self, label): self.label = label; self.configure(width=round((self.label_font.measure(label)/self.z+28)*self.z)); self.draw()
    def trigger(self):
        if self.disabled: return
        if self.var is not None: self.var.set(not self.var.get() if isinstance(self.var, tk.BooleanVar) else self.value)
        self.action()
    def draw(self):
        w, h = self.winfo_width(), self.winfo_height(); g, z, k = self.kind, self.z, self.z*S; selected = self.var is not None and self.var.get() == self.value and not self.disabled; hover = self.hover and not self.disabled
        if w < 2: return
        c = DIM if self.disabled else PANEL if g == 'primary' or g == 'thumb' and selected else TEXT if selected or hover or g not in ('tool', 'link') else GREY; r = 9*k; text = self.label; chip = 0
        if g == 'thumb':
            while self.label_font.measure(text) > w-(30 if w > 100*z else 20)*z and len(text) > 1: text = text.rstrip('.')[:-1]+'...' if text.endswith('...') else text[:-1]+'...'
            chip = self.label_font.measure(text)+16*z
        def f(i, d):
            W, H = w*S, h*S; full = (0, 0, W-1, H-1)
            if g == 'primary': d.rounded_rectangle(full, r, fill=LINE if self.disabled else '#ffffff' if hover else TEXT)
            elif g == 'section': d.line((0, 0, W, 0), fill=LINE, width=round(k)); icon(d, 'minus' if selected else 'plus', W-15*k, H/2-7.5*k, .8*k, c)
            elif g == 'dot': d.ellipse((2*k, 2*k, 26*k, 26*k), fill=LINE if self.disabled else self.swatch, outline=TEXT if hover else None, width=round(2*k))
            elif g == 'color': d.ellipse((k, 3*k, 29*k, 31*k), fill=TEXT if selected else DIM); d.ellipse((2.4*k, 4.4*k, 27.6*k, 29.6*k), fill=self['bg']); d.ellipse((4*k, 6*k, 26*k, 28*k), fill=LINE if self.disabled else self.swatch)
            elif g == 'thumb':
                e = 5*k if selected else 0; m = Image.new('L', i.size, 0); ImageDraw.Draw(m).rounded_rectangle((e, e, W-1-e, H-1-e), r-e/2, fill=255); v = Image.new('RGB', i.size, PANEL)
                if self.picture: v = self.picture.resize(i.size, Image.BILINEAR)
                ImageDraw.Draw(v).rounded_rectangle((-r, H-1-e-24*k, e+chip*S, H+r), 7*k, fill=TEXT if selected else PANEL); i.paste(v, (0, 0), m)
                if selected or hover: d.rounded_rectangle(full, r+2*k, outline='white' if selected else GREY, width=round(2*k))
            elif g == 'add':
                n = 26      # dashes
                m = Image.new('L', i.size, 0); ImageDraw.Draw(m).rounded_rectangle(full, r, outline=255, width=round(1.5*k)); q = Image.new('RGB', i.size, c); s = Image.new('L', i.size, 0); [ImageDraw.Draw(s).pieslice((-W, -W, 2*W, W+H), j*360/n, (j+.6)*360/n, fill=255) for j in range(n)]
                i.paste(q, (0, 0), ImageChops.multiply(m, s)); icon(d, 'plus', W/2-9*k, 22*k, k, c)
            elif g in ('toggle', 'switch'):      # small switch, so that on and off cannot be mistaken
                if hover and g == 'toggle': d.rounded_rectangle(full, r, fill=RAISED)
                a, b = 12*k if g == 'toggle' else W-31*k, H/2-8*k; d.rounded_rectangle((a, b, a+28*k, b+16*k), 8*k, fill=TEXT if selected else GREY if hover else DIM); x = a+(12 if selected else 0)*k; d.ellipse((x+2.5*k, b+2.5*k, x+13.5*k, b+13.5*k), fill=PANEL)
            elif g == 'nav': icon(d, 'next', W-17*k, H/2-8*k, .9*k, c)
            elif g == 'row':
                if hover: d.rounded_rectangle(full, 6*k, fill=LINE)
                if selected: icon(d, 'check', W-26*k, H/2-8*k, .9*k, c)
            elif g != 'link' and (selected or g == 'block' or hover): d.rounded_rectangle(full, r, fill=LINE if g == 'block' and hover else RAISED)
            if self.icon: icon(d, self.icon, W/2-9*k*1.15, H/2-9*k*1.15 if g == 'icon' else 8*k, 1.15*k, c)
            self.focus_ring(d, w, h, r)
        self.im = smooth(w, h, self['bg'], f); self.delete('all'); self.create_image(0, 0, image=self.im, anchor='nw')
        x, y, a = {'tool': (w/2, h-14*z, 'center'), 'thumb': ((13 if selected else 8)*z, h-(17 if selected else 12)*z, 'w'), 'add': (w/2, h-28*z, 'center'), 'color': (37*z, h/2, 'w'), 'section': (0, h/2, 'w'), 'toggle': (48*z, h/2, 'w'), 'link': (0, h/2, 'w'), 'switch': (2*z, h/2, 'w'), 'row': (12*z, h/2, 'w'), 'nav': (0, h/2, 'w')}.get(g, (w/2, h/2, 'center'))
        if g == 'nav': self.create_text(w-20*z, h/2, text=self.note, font=self.label_font, fill=DIM if self.disabled else GREY, anchor='e')
        if g not in ('icon', 'dot'): self.create_text(x, y, text=text, font=self.label_font, fill=c, anchor=a)

class Field(tk.Canvas):
    """Text field with round corners; the text itself is in entry."""
    def __init__(self, parent, chars, size, var=None):
        self.z = z = parent.winfo_fpixels('1i')/96; super().__init__(parent, bg=parent['bg'], highlightthickness=0); c = '#242424'
        self.entry = e = tk.Entry(self, textvariable=var, width=chars, bg=c, fg=TEXT, insertbackground=TEXT, selectbackground=DIM, relief='flat', highlightthickness=0, bd=0, font=(FONT, size)); self.configure(width=e.winfo_reqwidth()+round(22*z), height=round(36*z)); self.bind('<Configure>', self.draw)
        for n in ('<FocusIn>', '<FocusOut>'): e.bind(n, self.draw)
    def draw(self, ev=None):
        w, h, k = self.winfo_width(), self.winfo_height(), self.z*S; self.im = smooth(w, h, self['bg'], lambda i, d: d.rounded_rectangle((0, 0, w*S-1, h*S-1), 9*k, fill='#242424', outline=GREY if self.focus_get() == self.entry else LINE, width=round(1.2*k)))
        self.delete('all'); self.create_image(0, 0, image=self.im, anchor='nw'); self.create_window(round(11*self.z), h//2, window=self.entry, anchor='w', width=w-round(22*self.z))

def popup(parent, x, y, items, chosen=None):
    """Menu at the screen position (x, y), kept inside the main window. items: (label, action)."""
    r = parent.winfo_toplevel(); w = tk.Toplevel(r, bg=RAISED); z = parent.winfo_fpixels('1i')/96; w.configure(padx=round(5*z), pady=round(5*z)); w.withdraw(); w.overrideredirect(True); w.transient(r); v = tk.StringVar(w, chosen or '')
    def close(): w.destroy(); (r.focus_lastfor() or r).focus_force()
    rows = w.rows = [Button(w, n, lambda f=f: (close(), f()), 'row', v, n) for n, f in items]; at = [next((i for i, (n, f) in enumerate(items) if n == chosen), -1)]
    for b in rows: b.configure(takefocus=0, cursor='hand2'); b.pack(fill='x')
    def move(s):
        at[0] = (max(at[0], 0 if s < 0 else -1)+s) % len(rows)
        for i, b in enumerate(rows): b.hover = i == at[0]; b.draw()
    def click(ev):
        if not (0 <= ev.x_root-w.winfo_rootx() < w.winfo_width() and 0 <= ev.y_root-w.winfo_rooty() < w.winfo_height()): close()
    w.bind('<Up>', lambda ev: move(-1)); w.bind('<Down>', lambda ev: move(1)); w.bind('<Return>', lambda ev: at[0] >= 0 and rows[at[0]].trigger()); w.bind('<Escape>', lambda ev: close()); w.bind('<Button>', click); w.bind('<FocusOut>', lambda ev: ev.widget is w and w.destroy())
    w.update_idletasks(); a, b = r.winfo_rootx(), r.winfo_rooty(); x, y = max(a, min(x, a+r.winfo_width()-w.winfo_reqwidth())), max(b, min(y, b+r.winfo_height()-w.winfo_reqheight()))
    w.geometry(f'+{round(x)}+{round(y)}'); w.deiconify(); w.lift(); frame_style(w); w.focus_force(); w.grab_set(); return w

class Wheel(Base):
    """Color wheel: the angle is the hue, the distance to the center the saturation. No brightness: the strength of the light sets it."""
    def __init__(self, parent, action):
        super().__init__(parent, 172, 172); self.action, self.hue, self.sat = action, 0, 0; self.bind('<Button-1>', self.pick); self.bind('<B1-Motion>', self.pick)
        for t, a, b in (('Left', -.01, 0), ('Right', .01, 0), ('Up', 0, .03), ('Down', 0, -.03)): self.bind(f'<{t}>', lambda e, a=a, b=b: self.choose((self.hue+a) % 1, min(1, max(0, self.sat+b))))
        z = round(172*self.z)*2; Y, X = (np.mgrid[0:z, 0:z]+.5-z/2)/(z/2-14*self.z); d = np.hypot(X, Y); h = (np.arctan2(-Y, X)/(2*np.pi) % 1)[..., None]
        c = np.clip(np.abs((h*6+np.array((0, 4, 2))) % 6-3)-1, 0, 1); c = 1-np.clip(d, 0, 1)[..., None]*(1-c); m = np.clip((1-d)*(z/2-14*self.z), 0, 1)[..., None]; back = np.array([v//256 for v in self.winfo_rgb(self['bg'])])
        self.disc = Image.fromarray((c*255*m+back*(1-m)).astype(np.uint8)).resize((z//2, z//2), Image.LANCZOS)
    def show(self, rgb): self.hue, self.sat = colorsys.rgb_to_hsv(*(v/255 for v in rgb))[:2]; self.draw()
    def choose(self, h, s):
        if not self.disabled: self.hue, self.sat = h, s; self.draw(); self.action(tuple(round(255*v) for v in colorsys.hsv_to_rgb(h, s, 1)))
    def pick(self, e): self.focus_set(); w = self.disc.width/2; x, y = (e.x-w)/(w-7*self.z), (w-e.y)/(w-7*self.z); self.choose(float(np.arctan2(y, x)/(2*np.pi) % 1), min(1, float(np.hypot(x, y))))
    def draw(self):
        i = self.disc.convert('L').convert('RGB') if self.disabled else self.disc.copy(); w = i.width; r = w/2-7*self.z; a = 2*np.pi*self.hue; x, y, k = w/2+r*self.sat*np.cos(a), w/2-r*self.sat*np.sin(a), 11*self.z
        n = round(2*k); m = Image.new('RGBA', (n*S, n*S)); d = ImageDraw.Draw(m); d.ellipse((0, 0, n*S-1, n*S-1), fill='#00000090'); d.ellipse((S, S, (n-1)*S, (n-1)*S), fill='white'); d.ellipse((3.4*S, 3.4*S, (n-3.4)*S, (n-3.4)*S), fill=tuple(round(255*v) for v in colorsys.hsv_to_rgb(self.hue, self.sat, 1)))
        m = m.resize((n, n), Image.LANCZOS); i.paste(m, (round(x-n/2), round(y-n/2)), m)
        if self.focus_get() == self: ImageDraw.Draw(i).ellipse((1, 1, w-2, w-2), outline=FOCUS, width=round(2*self.z))
        self.im = ImageTk.PhotoImage(i, master=self); self.delete('all'); self.create_image(0, 0, image=self.im, anchor='nw')

class Slider(Base):
    """style, styles: variable and names of the kinds to choose from, next to the label.
    Label, value (100 = the moment's own setting) and slider; double-click = start value."""
    def __init__(self, parent, label, var, a, b, start, action, style=None, styles=()):
        super().__init__(parent, 100, 44); self.style, self.styles = style, styles; self.label_font, self.style_font = tkfont.Font(self, family=FONT, size=10), tkfont.Font(self, family=MEDIUM, size=10); self.label, self.var, self.a, self.b, self.action, self.grabbed = label, var, a, b, action, False; var.trace_add('write', lambda *q: self.draw())
        self.bind('<Button-1>', self.grab); self.bind('<B1-Motion>', self.drag); self.bind('<Double-Button-1>', lambda e: (setattr(self, 'grabbed', False), self.set_value(start)))
        if style:
            n = style.trace_add('write', lambda *q: self.draw()); self.bind('<Destroy>', lambda e: style.trace_remove('write', n))
            for t, s in (('Up', -1), ('Down', 1)): self.bind(f'<{t}>', lambda e, s=s: self.choose(styles[(styles.index(style.get())+s) % len(styles)]))
        for t, s in (('Left', -1), ('Right', 1)): self.bind(f'<{t}>', lambda e, s=s: self.set_value(self.var.get()+s*(b-a)/50))
    def set_value(self, v):
        if not self.disabled: self.var.set(min(self.b, max(self.a, v))); self.action()
    def choose(self, name):
        if self.disabled: return
        self.style.set(name)
        if self.var.get() == 0: self.var.set(1)      # otherwise the choice would show nothing
        self.action()
    def grab(self, e):
        x = self.label_font.measure(self.label)
        if self.style and not self.disabled and e.y <= 20*self.z and x < e.x < x+self.style_font.measure(self.style.get())+34*self.z:
            self.grabbed = False; self.menu = popup(self, self.winfo_rootx()+x, self.winfo_rooty()+round(20*self.z), [(n, lambda n=n: self.choose(n)) for n in self.styles], self.style.get()); return
        self.grabbed = e.y > 20*self.z; self.drag(e)      # clicking the label changes nothing
    def drag(self, e):
        r = 8*self.z
        if self.grabbed: self.set_value(self.a+(self.b-self.a)*(e.x-r)/(self.winfo_width()-2*r))
    def draw(self):
        w, h = self.winfo_width(), self.winfo_height(); k = self.z*S
        if w < 20: return
        v = self.var.get(); t = min(1, max(0, (v-self.a)/(self.b-self.a))); n = round(100*v); c = DIM if self.disabled else TEXT
        def f(i, d):
            y, x = 32*k, 8*k+t*(w*S-16*k); d.rounded_rectangle((0, y-1.5*k, w*S-1, y+1.5*k), 1.5*k, fill=LINE); d.rounded_rectangle((0, y-1.5*k, x, y+1.5*k), 1.5*k, fill=c)
            d.ellipse((x-10*k, y-10*k, x+10*k, y+10*k), fill=FOCUS if self.focus_get() == self else self['bg']); d.ellipse((x-7*k, y-7*k, x+7*k, y+7*k), fill=c)
        self.im = smooth(w, h, self['bg'], f); self.delete('all'); self.create_image(0, 0, image=self.im, anchor='nw')
        self.create_text(0, 9*self.z, text=self.label, font=(FONT, 10), fill=c, anchor='w')
        if self.style:
            x = self.label_font.measure(self.label)+10*self.z; q = DIM if self.disabled else GREY; self.create_text(x, 9*self.z, text=self.style.get(), font=self.style_font, fill=q, anchor='w'); x += self.style_font.measure(self.style.get())+6*self.z; z = self.z; self.create_line(x, 7.5*z, x+4*z, 11.5*z, x+8*z, 7.5*z, fill=q, width=1.5*z, capstyle='round', joinstyle='round')
        self.create_text(w, 9*self.z, text='%+d' % n if self.a < 0 and n else n, font=(MEDIUM, 10), fill=DIM if self.disabled else GREY, anchor='e')
