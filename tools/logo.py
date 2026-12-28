# Draws the logo: python tools/logo.py  ->  app/relight.ico and docs/logo.png
import os
import numpy as np
from PIL import Image
st = lambda v, a, b: (lambda q: q*q*(3-2*q))(np.clip((v-a)/(b-a), 0, 1))
unit = lambda *v: np.array(v)/np.linalg.norm(v)
WARM, COOL = np.array([255, 166, 90])/255, np.array([96, 130, 255])/255

def logo(n):
    """Ball lit by the light marker; below 33 px the marker becomes a plain dot."""
    N = max(1024, n) if n > 64 else n*16; Y, X = (np.mgrid[0:N, 0:N]+.5)/N; b = .5/n; small = n < 33; lx, ly = .77, .23
    q = np.maximum(np.abs(np.dstack([X, Y])-.5)-.27, 0); square = st(.23-np.hypot(q[..., 0], q[..., 1]), -b, b); far = np.hypot(X-lx, Y-ly)
    c = np.ones((N, N, 3))*(.085+.05*(1-Y))[..., None]+(np.exp(-far**2/.05)*.35)[..., None]*WARM
    def paint(color, m): c[:] = c*(1-m[..., None])+np.clip(color, 0, 1)*m[..., None]
    x, y = (X-.44)/.30, (Y-.57)/.30; d = np.hypot(x, y); p = np.dstack([x, y, np.sqrt(np.clip(1-d*d, 0, 1))]); key, fill_light = (np.clip(p@v, 0, 1) for v in (unit(.72, -.55, .32), unit(-.7, .6, .35)))
    paint(st(key, 0, .75)[..., None]*WARM*1.1+(.8*fill_light**1.2)[..., None]*COOL+.05+(key**24)[..., None]*.45, st(1-d, -b/.3, b/.3))
    if small: paint(np.array([1, .9, .75]), st(.085-far, -b, b))
    else: paint(np.ones(3), st(.085-far, -b, b)*st(far-.065, -b, b)); paint(WARM*1.05, st(.05-far, -b, b))
    return Image.fromarray((np.dstack([np.clip(c, 0, 1), square])*255+.5).astype(np.uint8), 'RGBA').resize((n, n), Image.LANCZOS)

if __name__ == '__main__':
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); t = [logo(n) for n in (256, 128, 64, 48, 32, 24, 16)]; t[0].save('app/relight.ico', sizes=[i.size for i in t], append_images=t[1:]); logo(512).save('docs/logo.png')
