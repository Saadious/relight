# Buttons, sliders and icons, drawn large and scaled down: tkinter alone has no smooth rounded corners
import tkinter as tk
from tkinter import font as tkfont
from PIL import Image, ImageDraw, ImageTk
BACK, PANEL, RAISED, LINE, DIM, GREY, TEXT, FOCUS = '#161617', '#222224', '#3a3a3d', '#48484b', '#6c6c70', '#a9a9ad', '#f2f2f2', '#6aa7ff'
S = 4      # supersampling factor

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
    elif name == 'eraser': segment((6.5, 15.5), (2.5, 11.5), (10.5, 3.5), (15.5, 8.5), (8.5, 15.5)); segment((6.5, 7.5), (11.5, 12.5)); segment((6, 15.5), (16, 15.5))

class Base(tk.Canvas):
    """Drawn area usable with mouse and keyboard (the blue ring only shows for the keyboard)."""
    def __init__(self, parent, w, h):
        self.z = parent.winfo_fpixels('1i')/96; super().__init__(parent, width=round(w*self.z), height=round(h*self.z), bg=parent['bg'], highlightthickness=0, takefocus=1); self.disabled = self.hover = False
        for e in ('<Configure>', '<FocusIn>', '<FocusOut>'): self.bind(e, lambda ev: self.draw())
    def state(self, l): self.disabled = 'disabled' in l; self.configure(takefocus=0 if self.disabled else 1, cursor='' if self.disabled else 'hand2'); self.draw()
    def focus_ring(self, d, w, h, r):
        if self.focus_get() == self: d.rounded_rectangle((0, 0, w*S-1, h*S-1), r, outline=FOCUS, width=round(2*self.z*S))

class Button(Base):
    """kind: flat, primary, block, tool, tab, thumb, color; var and value: the choice whose state it shows."""
    def __init__(self, parent, label, action, kind='flat', var=None, value=True, icon=None):
        self.label_font = tkfont.Font(parent, family='Segoe UI Semibold' if kind == 'primary' else 'Segoe UI', size=9 if kind in ('tool', 'thumb') else 10); z = parent.winfo_fpixels('1i')/96; l = self.label_font.measure(label)/z
        w, h = dict(tool=(60, 56), tab=(l+4, 34), thumb=(104, 100), color=(l+40, 34)).get(kind, (l+28, 34)); super().__init__(parent, w, h)
        self.label, self.action, self.kind, self.var, self.value, self.icon, self.picture, self.swatch = label, action, kind, var, value, icon, None, PANEL
        if var is not None: var.trace_add('write', lambda *a: self.draw())
        for e, v in (('<Enter>', True), ('<Leave>', False)): self.bind(e, lambda ev, v=v: (setattr(self, 'hover', v), self.draw()))
        self.bind('<ButtonRelease-1>', lambda e: 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height() and self.trigger()); self.bind('<space>', lambda e: self.trigger()); self.bind('<Return>', lambda e: self.trigger())
    def trigger(self):
        if self.disabled: return
        if self.var is not None: self.var.set(not self.var.get() if isinstance(self.var, tk.BooleanVar) else self.value)
        self.action()
    def draw(self):
        w, h = self.winfo_width(), self.winfo_height(); g, k = self.kind, self.z*S; selected = self.var is not None and self.var.get() == self.value and not self.disabled
        if w < 2: return
        c = DIM if self.disabled else BACK if g == 'primary' else TEXT if selected or self.hover or g not in ('tool', 'tab') else GREY; r = (8 if g == 'thumb' else 7)*k
        def f(i, d):
            W, H = w*S, h*S
            if g == 'primary': d.rounded_rectangle((0, 0, W-1, H-1), r, fill=PANEL if self.disabled else '#ffffff' if self.hover else TEXT)
            elif g == 'tab':
                if selected: d.rectangle((0, H-2*k, W, H), fill=TEXT)
            elif g == 'color':
                d.ellipse((k, 3*k, 29*k, 31*k), fill=LINE); d.ellipse((2*k, 4*k, 28*k, 30*k), fill=PANEL); d.ellipse((4*k, 6*k, 26*k, 28*k), fill=LINE if self.disabled else self.swatch)
            elif g == 'thumb':
                m = Image.new('L', i.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, W-1, H-1), r, fill=255 if selected or self.hover else 200); v = Image.new('RGB', i.size, PANEL)
                if self.picture:
                    v = self.picture.resize(i.size, Image.BILINEAR); o = Image.new('L', (1, H), 0); o.putdata([max(0, round(210*(y/H-.6)/.4)) for y in range(H)]); v.paste('black', (0, 0), o.resize(i.size))
                i.paste(v, (0, 0), m)
                if selected: d.rounded_rectangle((0, 0, W-1, H-1), r, outline='white', width=round(2*k))
            elif selected or g == 'block' or self.hover and not self.disabled and g == 'flat': d.rounded_rectangle((0, 0, W-1, H-1), r, fill=RAISED)
            if self.icon: icon(d, self.icon, W/2-9*k, 9*k, k, c)
            self.focus_ring(d, w, h, r)
        self.im = smooth(w, h, self['bg'], f); self.delete('all'); self.create_image(0, 0, image=self.im, anchor='nw')
        x, y, a = {'tool': (w/2, h-14*self.z, 'center'), 'thumb': (w/2, h-14*self.z, 'center'), 'color': (38*self.z, h/2, 'w'), 'tab': (w/2, h/2-1, 'center')}.get(g, (w/2, h/2, 'center')); self.create_text(x, y, text=self.label, font=self.label_font, fill=c, anchor=a)

class Slider(Base):
    """Label, value (100 = the moment's own setting) and slider; double-click = start value."""
    def __init__(self, parent, label, var, a, b, start, action):
        super().__init__(parent, 100, 44); self.label, self.var, self.a, self.b, self.action, self.grabbed = label, var, a, b, action, False; var.trace_add('write', lambda *q: self.draw())
        self.bind('<Button-1>', self.grab); self.bind('<B1-Motion>', self.drag); self.bind('<Double-Button-1>', lambda e: (setattr(self, 'grabbed', False), self.set_value(start)))
        for t, s in (('Left', -1), ('Right', 1)): self.bind(f'<{t}>', lambda e, s=s: self.set_value(self.var.get()+s*(b-a)/50))
    def set_value(self, v):
        if not self.disabled: self.var.set(min(self.b, max(self.a, v))); self.action()
    def grab(self, e):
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
        self.create_text(0, 9*self.z, text=self.label, font=('Segoe UI', 10), fill=c, anchor='w'); self.create_text(w, 9*self.z, text='%+d' % n if self.a < 0 and n else n, font=('Segoe UI', 10), fill=DIM if self.disabled else GREY, anchor='e')
