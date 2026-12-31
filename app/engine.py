# Relights a character photo from its depth map
# Distances are written for an image whose short side is 1125 px, then multiplied by e, so the preview matches the full size.
import functools, cv2, numpy as np
blur = lambda q, k: cv2.GaussianBlur(q, (0, 0), max(k, .15))
st = lambda v, lo, hi: (lambda q: q*q*(3-2*q))(np.clip((v-lo)/(hi-lo), 0, 1))
bvr = lambda *k: np.array(k[::-1], np.float32)
unit = lambda *v: np.array(v, np.float32)/np.linalg.norm(v)
screen = lambda r, q: 1-(1-r)*(1-q)
# key / sky: (direction, color, strength); reach and soft: shadow length and blur; background: (far from the light, near it); center of the glow; face_light: light on the face
M = {
 'dawn':        dict(key=((-.80, -.34, .50), (1.24, .86, .76), .88), sky=((.55, -.60, .58), (.84, .90, 1.04), .40), amb=(.60, .58, .64), reach=280, soft=18, opacity=.62,
                     background=((.80, .80, .90), (1.08, .88, .80)), center=(-.05, .22), face_light=(1.12, 1.04, 1.07), face_keep=.52, haze=(.26, (1.0, .87, .82)), contrast=.12, vignette=.16),
 'midday':        dict(key=((.22, -.80, .56), (1.22, 1.13, .96), 1.05), sky=((-.45, -.40, .80), (.80, .92, 1.08), .34), amb=(.56, .60, .66), reach=110, soft=7, opacity=.80,
                     background=((1.12, 1.13, 1.12), (1.24, 1.20, 1.10)), center=(.60, .0), face_light=(1.32, 1.26, 1.17), face_keep=.50, haze=(.0, (1, 1, 1)), contrast=.14, vignette=.10),
 'golden_hour': dict(key=((.74, -.36, .66), (1.42, .92, .50), 1.15), sky=((-.60, -.55, .58), (.62, .68, .92), .34), amb=(.50, .44, .46), reach=340, soft=30, opacity=.42,
                     background=((.74, .62, .62), (1.38, .98, .58)), center=(1.05, .28), face_light=(1.22, 1.04, .90), face_keep=.46, haze=(.13, (1.0, .74, .44)), contrast=.26, vignette=.20),
 'sunset':     dict(key=((.74, -.36, .66), (1.45, .60, .34), 1.15), sky=((-.60, -.55, .58), (.56, .48, .92), .40), amb=(.50, .44, .46), reach=340, soft=30, opacity=.42,
                     background=((.36, .32, .56), (1.12, .56, .46)), center=(1.05, .28), face_light=(1.22, 1.04, .90), face_keep=.46, haze=(.12, (.95, .46, .42)), contrast=.26, vignette=.20),
 'blue_hour': dict(key=((-.50, -.66, .56), (.52, .74, 1.20), .62), sky=((.80, -.25, .50), (.80, .62, .92), .30), amb=(.30, .39, .60), reach=150, soft=26, opacity=.50,
                     background=((.27, .40, .66), (.58, .54, .78)), center=(1.05, .12), face_light=(.86, .87, 1.02), face_keep=.48, haze=(.10, (.38, .48, .74)), contrast=.20, vignette=.32),
 'night':        dict(key=((.74, -.32, .62), (1.40, .80, .38), .86), sky=((-.66, -.56, .50), (.36, .56, 1.0), .50), amb=(.13, .17, .29), reach=300, soft=30, opacity=.50,
                     background=((.09, .13, .25), (.70, .42, .24)), center=(1.10, .34), face_light=(.92, .74, .64), face_keep=.42, haze=(.05, (.60, .40, .26)), contrast=.30, vignette=.44)}
M['original'] = {**M['golden_hour'], 'relight': False}      # the photo keeps its own light; the color and the place are only for the lens effects

# styles of the cast shadows and of the lens effects, the first one is the default
STYLES = {'cast': ('Blinds', 'Window', 'Leaves', 'Palm', 'Fence', 'Drawing'), 'cast2': ('Blinds', 'Window', 'Leaves', 'Palm', 'Fence', 'Drawing'), 'flare': ('Sun', 'Cinema', 'Vintage', 'Mist', 'Prism'), 'streak': ('Cinema', 'Color', 'Cross', 'Rainbow'), 'rays': ('Soft', 'Beams', 'Fine'), 'dust': ('Dust', 'Bokeh', 'Snow', 'Rain', 'Embers'), 'edge': ('Thin', 'Wide', 'Two colors', 'Outline')}

# starburst: (blades, turn, uneven, scratches, seed), size, strength; core, halo, veil: (radius, falloff, strength); mix: share of white, of the light's color and of 'own'; veil_own: share of 'own' in the veil
# ghosts: (place along the axis, radius, strength, RGB); shape: blades, turn, blur of the border, brightness of the border, rainbow, how much the barrel cuts, width
FLARES = {
 'Sun':     dict(star=((8, .2, .012, 22, 3), 2.2, .055), core=(.024, 1.9, 6), halo=(.085, 1.6, .40), veil=(.38, 1.7, .075), own=(1, 1, 1), mix=(.16, .84, 0), veil_own=0, shape=(8, .3, .05, .5, .03, .35, 1),
                 ghosts=((.55, .020, .10, (.5, 1, .75)), (.78, .045, .030, (1, .62, .3)), (1.28, .030, .055, (.45, .75, 1)), (1.62, .105, .020, (.55, 1, .7)), (1.78, .060, .028, (1, .5, .75)), (2.15, .20, .014, (.6, .6, 1)))),
 'Cinema':  dict(star=((0, 0, 0, 26, 8), 1.2, .035), core=(.018, 1.9, 7), halo=(.075, 1.5, .34), veil=(.45, 1.6, .05), own=(.07, .30, 1), mix=(.42, .33, .25), veil_own=.5, shape=(0, 0, .10, .65, .03, 0, .55),
                 ghosts=((.62, .050, .050, (.15, .45, 1)), (.95, .022, .085, (.3, .8, 1)), (1.35, .085, .030, (.25, .4, 1)), (1.62, .040, .045, (.7, .4, 1)), (2.05, .150, .018, (.2, .5, 1)))),
 'Vintage': dict(star=((6, .5, .02, 20, 5), 1.7, .055), core=(.032, 1.7, 5), halo=(.13, 1.5, .40), veil=(.60, 1.5, .085), own=(1, .46, .13), mix=(.12, .40, .48), veil_own=1, shape=(6, .5, .07, .45, .045, .3, 1),
                 ghosts=((.30, .070, .055, (1, .42, .10)), (.52, .120, .038, (1, .55, .18)), (.74, .052, .085, (1, .70, .35)), (1.05, .028, .12, (.35, 1, .65)), (1.30, .150, .030, (1, .38, .16)), (1.52, .075, .050, (.30, .80, .75)), (1.85, .230, .022, (1, .45, .2)))),
 'Mist':    dict(star=None, core=(.044, 1.8, 9), halo=(.14, 1.35, .75), veil=(.45, 1.5, .10), own=(1, 1, 1), mix=(.14, .86, 0), veil_own=0, shape=(), ghosts=()),
 'Prism':   dict(star=((0, 0, 0, 60, 21), 2.2, .05), core=(.024, 1.8, 6), halo=(.08, 1.5, .36), veil=(.38, 1.6, .05), own=(1, 1, 1), mix=(.2, .8, 0), veil_own=0, shape=(0, 0, .05, .7, .03, 0, 1), ghosts=((1.45, .050, .030, (.5, .8, 1)), (1.9, .12, .016, (1, .6, .9))))}

def wave(l): g = lambda m, a, b: np.exp(-.5*((l-m)/(a if l < m else b))**2); return np.float32((1.1*g(450, 22, 26), g(545, 38, 38), 1.06*g(600, 38, 32)+.30*g(442, 16, 22)))      # wavelength in nm -> BGR

@functools.lru_cache(None)
def starburst(blades, turn, uneven, scratches, seed, N=1024, radius=135):
    """Rays of a very bright point through a lens: Fourier transform of the opening between its blades, one wavelength after the other. 1 = mean value at 12 % of the width."""
    g = np.random.default_rng(seed); Y, X = np.mgrid[:N, :N].astype(np.float32)-N/2; D = np.hypot(X, Y); m = np.clip(radius*(1.13 if blades else 1)-D+.5, 0, 1)
    for k in range(blades): w = turn+2*np.pi*k/blades+g.normal(0, uneven); m *= np.clip(radius*(1+g.normal(0, uneven))-(X*np.cos(w)+Y*np.sin(w))+.5, 0, 1)
    for _ in range(scratches):      # on the glass: fine uneven rays
        a, b = g.normal(0, radius*.5, 2); w = g.random()*np.pi; l = g.uniform(4, radius*.7); p = [tuple(int(16*v) for v in (N/2+a+s*l*np.cos(w), N/2+b+s*l*np.sin(w))) for s in (-1, 1)]; cv2.line(m, *p, float(g.uniform(.2, .7)), 1, cv2.LINE_AA, 4)
    F = np.fft.fftshift(np.abs(np.fft.rfft2(m, (N, N)))**2, 0); F = np.hstack([np.roll(F[::-1], 1, 0)[:, N//2:0:-1], F[:, :N//2]]).astype(np.float32); F /= F.max(); o = [np.zeros((N, N), np.float32)]*3
    for l in np.linspace(410, 690, 48): z = l/560; q = cv2.warpAffine(F, np.float32([[z, 0, N/2*(1-z)], [0, z, N/2*(1-z)]]), (N, N)); o = [cv2.scaleAdd(q, float(k)/z/z, c) for k, c in zip(wave(l), o)]
    o = blur(np.dstack(o)/sum(wave(l) for l in np.linspace(410, 690, 48)), 1.5); L = o.mean(2); k = L[(D > .11*N) & (D < .13*N)].mean()      # the sun is a disc, not a point: no rings around it
    return o/np.maximum(k, L/60)[..., None]*(1-st(D/N, .30, .5))[..., None]

@functools.lru_cache(None)
def stencil(style, N=1024):
    """What stands between the light and the scene, 0 = open, 1 = closed. The square is twice as wide as the short side of the photo, and repeats, except the window.
    Instead of a name, style can be a drawing: lines made of (filled, points), with the face at (0, 0) and the short side of the photo as unit. Its square is four times as wide as the short side."""
    if not isinstance(style, str):
        N = 1536; m = np.zeros((N, N), np.uint8)
        for full, l in style:
            q = np.int32((np.array(l)/4+.5)*N*16); cv2.polylines(m, [q], full, 255, round(.04*N/4), cv2.LINE_AA, 4)
            if full: cv2.fillPoly(m, [q], 255, cv2.LINE_AA, 4)
        return m.astype(np.float32)/255
    g = np.random.default_rng(12); Y, X = np.mgrid[:N, :N].astype(np.float32)/N; bump = lambda v, w, k: 1-st(np.abs(v), w-k, w+k)      # 1 inside a band of half width w, with a border of width k
    if style == 'Blinds':
        n = 20; o, t, b = g.normal(0, .035, n), g.normal(0, .10, n), g.uniform(.40, .56, n); t[3] = .26; b[3] = .62; m = np.zeros((N, N), np.float32); w = np.sin(2*np.pi*X)      # no two slats hang alike, one is bent
        for i in range(-1, n+1): k = i % n; m = np.maximum(m, bump(Y*n-i-.5-o[k]-t[k]*w, b[k]*.48, .05))
        for x in (.18, .52, .85): m = np.maximum(m, bump(X-x+.002*np.sin(Y*2*np.pi*n), .0022, .001)*.9)      # cords
        return m
    if style == 'Window':
        u, v = np.abs(X-.5)/.34, np.abs(Y-.5)/.42; o = bump(u, 1, .006)*bump(v, 1, .006)*(1-bump(u-.34, .040, .006))*(1-bump(v-.36, .034, .006)); return 1-o*(1-.75*bump(v-.36, .055, .004)*(v > .36))      # the sash is thicker on one side of the bars
    if style == 'Fence':      # wire mesh: two wires that twist around each other at every knot
        n = 13; a, b = (X+Y)*n, (X-Y)*n; f = lambda v: (v % 1)-.5; q = lambda p, k: np.abs(f(p+.055*np.sin(2*np.pi*k))); m = np.maximum(bump(q(a, b), .045, .02), bump(q(b, a), .045, .02)); return np.maximum(m, bump(X-.04, .011, .001))
    m = np.zeros((N, N), np.float32)
    def draw(o, p):      # polygon, repeated over the borders
        for i in (-1, 0, 1):
            for j in (-1, 0, 1): cv2.fillPoly(o, [np.int32((p+(i*N, j*N))*16)], 1, cv2.LINE_AA, 4)
    def blade(o, x, y, w, l, thick, bend=0):      # pointed leaf that starts at (x, y)
        t = np.linspace(0, 1, 12); r = thick*np.sin(np.pi*t**.8)*(1-.25*t); d = w+bend*t; c = np.stack([x+np.cumsum(np.cos(d))*l/12, y+np.cumsum(np.sin(d))*l/12], 1); q = np.stack([-np.sin(d), np.cos(d)], 1)*r[:, None]; draw(o, np.vstack([c+q, (c-q)[::-1]]))
    if style == 'Palm':
        for x, y, w, l, turn in ((.02, .10, .35, .85, .75), (.98, .30, 2.75, .80, -.80), (.30, .98, -1.05, .72, .85), (.62, .52, .25, .55, .9)):
            t = np.linspace(0, 1, 46); d = w+turn*t**1.4; px, py = N*(x+np.cumsum(np.cos(d))*l/46), N*(y+np.cumsum(np.sin(d))*l/46); q = np.stack([-np.sin(d), np.cos(d)], 1)*(N*.0055*(1-.8*t))[:, None]; c = np.stack([px, py], 1); draw(m, np.vstack([c+q, (c-q)[::-1]]))
            for i in range(5, 46):
                for z in (-1, 1): blade(m, px[i], py[i], d[i]+z*(1.12-.55*t[i])+g.normal(0, .05), N*.21*l*np.sin(np.pi*(.12+.80*t[i]))*g.uniform(.85, 1.1), N*.0062, .25*z)
        return m
    far = np.zeros_like(m)      # Leaves: branches near the light's path, and the mass of the tree far behind them
    for o, n, z in ((far, 24, 1.5), (m, 26, 1.15)):
        for _ in range(n):
            x, y = g.random(2)*N; w = g.random()*2*np.pi; turn = g.normal(0, .06)
            for i in range(9):
                blade(o, x, y, w, N*.026*z, N*.0022*z); x += np.cos(w)*N*.020*z; y += np.sin(w)*N*.020*z; w += turn+g.normal(0, .09); blade(o, x, y, w+(1 if i % 2 else -1)*g.uniform(.6, 1.0), N*g.uniform(.042, .064)*z, N*g.uniform(.0095, .0135)*z, g.normal(0, .35))
    return 1-(1-m)*(1-.62*cv2.GaussianBlur(np.pad(far, 64, 'wrap'), (0, 0), .008*N)[64:-64, 64:-64])

@functools.lru_cache(8)
def soft_stencil(style, soft, N=1024):
    """The stencil at three distances from what casts the shadow: the further, the softer."""
    if not isinstance(style, str): return np.dstack([cv2.GaussianBlur(stencil(style), (0, 0), k*(.35+.65*soft)*768) for k in (.0016, .0045, .0110)])
    m = np.pad(stencil(style), 96, 'wrap') if style != 'Window' else np.pad(stencil(style), 96, constant_values=1); return np.dstack([cv2.GaussianBlur(m, (0, 0), k*(.35+.65*soft)*N)[96:-96, 96:-96] for k in (.0012, .0034, .0085)])

def smooth_line(points):
    """Line drawn by hand -> (filled, points): evenly spaced, without the shaking; filled when it comes back to where it started."""
    p = np.float64(points); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))] if len(p) > 1 else np.zeros(1); wide = np.hypot(*np.ptp(p, axis=0)); n = int(np.clip(d[-1]/.010, 2, 400)); full = bool(wide > .12 and np.hypot(*(p[-1]-p[0])) < .22*wide)
    p = np.stack([np.interp(np.linspace(0, d[-1], n), d, c) for c in p.T], 1); q = np.vstack([p[-3:], p, p[:3]]) if full and n > 3 else np.vstack([p[:1]]*3+[p]+[p[-1:]]*3)
    return full, tuple((round(float(x), 4), round(float(y), 4)) for x, y in zip(*(np.convolve(c, np.array([1, 3, 6, 7, 6, 3, 1])/27, 'valid') for c in q.T)))

def shrink(im, depth, side=375):
    """Small copy for the preview."""
    q = min(1, side/min(depth.shape)); return [cv2.resize(v, None, fx=q, fy=q, interpolation=cv2.INTER_AREA) for v in (im, depth)]

def film_noise(H, W, e): g = blur(np.random.default_rng(17).normal(0, 1, (H, W)).astype(np.float32), .7*e); return g/g.std()

def add_grain(r, noise, amount):
    """r: image from 0 to 1; the grain is strongest in the middle tones."""
    q = r.mean(2); return r+(noise*.011*amount*(.45+1.8*q*(1-q)))[..., None]

def erase(im, mask):
    """Eraser: replace the white area of the mask with its surroundings."""
    return cv2.inpaint(im, mask, 5*min(im.shape[:2])/1125, cv2.INPAINT_TELEA)

def guess_threshold(depth, faces=()):
    """Depth (0-1) that best separates near from far, with every face, and the neck behind it, on the near side."""
    part = lambda c, r, T: slice(min(T-1, max(0, int((c-r/2)*T))), max(1, int((c+r/2)*T)+1))      # a face can be cut by the edge
    near = [np.median(depth[part(y, b, depth.shape[0]), part(x, a, depth.shape[1])])/65535-.16 for x, y, a, b in faces]
    return max(.05, min([cv2.threshold((depth >> 8).astype(np.uint8), 0, 255, cv2.THRESH_OTSU)[0]/255]+near))

def guess_face(depth, threshold):
    """Ellipse (cx, cy, rx, ry) as fractions of width and height, from the top of the largest silhouette."""
    H, W = depth.shape; nb, lab, stats, _ = cv2.connectedComponentsWithStats((depth > threshold*65535).astype(np.uint8))
    if nb < 2: return .5, .35, .18, .12
    s = lab == 1+np.argmax(stats[1:, 4]); widths = s.sum(1); top = int(np.argmax(widths > .05*W))
    # shortcut: assumes an upright head at the top of the silhouette, only used when no face is detected
    head = slice(top, top+max(1, int(.10*H))); l = float(np.percentile(widths[head], 90))
    cx = float(np.nonzero(s[head])[1].mean())
    return cx/W, min(.95, (top+.90*l)/H), .38*l/W, .43*l/H

def find_ground(pr, threshold):
    """Depth of the ground plane at every pixel, or None: the ground under a character is not part of it. pr: depth, 0 to 1."""
    H, W = pr.shape; h, w = 120, max(8, round(120*W/H)); q = cv2.resize(pr, (w, h), interpolation=cv2.INTER_NEAREST); y, x = np.mgrid[0:h, 0:w]; y, x = (y.ravel()+.5)/h, (x.ravel()+.5)/w
    P = np.stack([x, y, np.ones_like(x)], 1).astype(np.float32); z = q.ravel(); low = np.nonzero(y > .5)[0]; g = np.random.default_rng(5).choice(low, (600, 3))
    A = P[g]; ok = np.abs(np.linalg.det(A)) > .005; c = np.linalg.solve(A[ok], z[g[ok]][..., None])[..., 0]; c = c[(c[:, 1] > .15) & (np.abs(c[:, 0]) < c[:, 1])]      # nearer towards the bottom
    if not len(c): return None
    best = c[np.argmax((np.abs(P[low]@c.T-z[low, None]) < .012).sum(0))]
    for _ in range(3): near = (np.abs(P@best-z) < .015) & (y > .3); best = np.linalg.lstsq(P[near], z[near], rcond=None)[0] if near.sum() > 9 else best
    # it must be large and go on behind the character: a chest or a coat stops at the outline
    if near.mean() < .06 or (z[near] < threshold).mean() < .05: return None
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32); return best[0]*(X+.5)/W+best[1]*(Y+.5)/H+best[2]

def above_ground(up, e):
    """0 to 1: what stands on the ground. up: height above it. Bumps and a kerb along the bottom are dropped: only what is attached to something clearly higher is kept."""
    H, W = up.shape; nb, lab, stats, _ = cv2.connectedComponentsWithStats((up > .035).astype(np.uint8)); keep = np.zeros(nb, np.uint8); keep[lab[up > .10]] = 1
    keep[(stats[:, 2] == W) & (stats[:, 1] > .5*H)] = 0; keep[0] = 0
    k = 2*max(1, round(20*e))+1; return st(up, .004, .03)*blur(cv2.dilate(keep[lab], np.ones((k, k), np.uint8)).astype(np.float32), 9*e)      # wide and soft: no hard line across a foot

def guess_eyes(face):
    cx, cy, rx, ry = face; return tuple((cx+i*.5*rx, cy-.47*ry) for i in (-1, 1))

def move_light(p, x, y):
    """Moment whose light is placed at (x, y), as fractions of the image."""
    (_, c, f) = p['key']; return {**p, 'key': ((2*x-1, 2*y-1, .62), c, f), 'center': (x, y)}

def second_light(p, x, y, behind=False):
    """Moment whose fill is a real light placed at (x, y): as strong as the main one, with its own shadows, rim and glow on the background.
    behind: it is behind the characters, and only reaches their outlines and what is around them."""
    _, c, _ = p['sky']; return {**p, 'behind': behind, 'sky': ((2*x-1, 2*y-1, -.45 if behind else .62), tuple(np.multiply(c, 1.2/max(c))), 1.1*p['key'][2]), 'second': (x, y)}

def tint(p, key=None, sky=None):
    """Moment whose light (key) or fill (sky) takes another RGB color; only the hue counts, the background and the face follow."""
    p = dict(p)
    for n, c in (('key', key), ('sky', sky)):
        if c is None: continue
        d, old, f = p[n]; c = np.array(c, float); new = c/c.max()*max(old) if c.max() > 0 else np.full(3, max(old)); q = np.minimum(new/old, 3); x = lambda v, k=1: tuple(np.multiply(v, q**k)); p[n] = (d, tuple(new), f)
        if n == 'key': p.update(background=(p['background'][0], x(p['background'][1])), face_light=x(p['face_light'], .5), haze=(p['haze'][0], x(p['haze'][1])))
        else: p.update(background=(x(p['background'][0]), p['background'][1]), amb=x(p['amb']))
    return p

class Scene:
    def __init__(self, im, depth, threshold=None, faces=None, eyes=None):
        """im: BGR uint8; depth: uint16 of the same size; faces: ellipses; eyes: two (x, y) points per face, in the same order; positions are fractions of the image."""
        assert im.shape[:2] == depth.shape, 'photo and depth sizes differ'
        H, W = depth.shape; self.e = e = min(H, W)/1125; self.f = f = im.astype(np.float32)/255; pr = depth.astype(np.float32)/65535
        self.threshold = threshold = guess_threshold(depth) if threshold is None else threshold
        self.scale = min(1, max(a for _, _, a, _ in faces)*W/(.18*min(H, W))) if faces else 1      # small characters get small shadows; .18: face size in a portrait
        self.faces = faces = faces or [guess_face(depth, threshold)]; eyes = eyes or [p for q in faces for p in guess_eyes(q)]
        Y, X = np.mgrid[0:H, 0:W].astype(np.float32); self.X, self.Y = X/W, Y/H; L = f.mean(2)
        gau = lambda x, y, a, b, p: np.exp(-(((self.X-x)/a)**2+((self.Y-y)/b)**2)**p)
        near = st(pr, threshold-.05, threshold+.05); ground = find_ground(pr, threshold); edge = max(.8*e, .8)      # below .8 px the outline looks like stairs
        self.a = a = blur(near if ground is None else near*above_ground(np.where(near > 0, pr-ground, 0), e), edge); self.outline = np.clip(blur(near, edge)-blur(near, 9*e), 0, 1)      # without the ground: no glow where the feet meet it
        self.far = st(threshold-pr, 0, .15); t = np.bincount((depth >> 6).ravel(), minlength=1024)/depth.size; i = int(t[:200].argmax()); self.sky = i/1024 if t[max(0, i-1):i+2].sum() > .09 else None      # depth of the sky: the model gives all of it the same value
        v = np.zeros_like(pr)
        for q in faces: inside = gau(*q, 1) > .5; pv = float(np.median(pr[inside])) if inside.any() else .6; v = np.maximum(v, gau(*q, 3)*st(pr, pv-.17, pv-.10))
        self.v = v
        k = 1500*e; self.h = h = blur(cv2.bilateralFilter(pr*k, 0, .02*k, 4*e), 2.2*e)
        subject = pr[a > .5]; self.ceiling = (float(np.median(subject)) if subject.size else 1)*k+.15*k      # an arm reaching to the camera must not block all the light
        gx, gy = (cv2.Sobel(h, cv2.CV_32F, *o, scale=1/8) for o in ((1, 0), (0, 1)))
        m = np.sqrt(gx*gx+gy*gy)+1e-6; q = np.minimum(m, 2.2)/m      # limits the jumps at silhouettes
        d = (blur(L, .9*e)-blur(L, 5*e))*e; w = 1.5*(1-.85*v)*a       # knit, hair strands, folds
        n = np.dstack([-gx*q-cv2.Sobel(d, cv2.CV_32F, 1, 0)*w, -gy*q-cv2.Sobel(d, cv2.CV_32F, 0, 1)*w, np.ones_like(h)])
        self.n = n/np.linalg.norm(n, axis=2, keepdims=True); r = 26*e
        self.ao = a*np.clip(sum(np.clip(blur(h, k*r)-h, 0, 1.2*k*r)/(1.2*k*r) for k in (.4, 1, 2.2))/3, 0, 1)
        k = 2*round(90*e)+1; behind = blur(st(cv2.dilate(h, np.ones((k, k), np.uint8))-h, 200*e, 400*e), 6*e)      # a wall far behind a character: no dark halo around the outline
        self.ao *= 1-behind*(1-np.clip(sum(gau(x, y, 1.2*i, 1.3*j, 3) for x, y, i, j in faces), 0, 1))
        self.eye_mask = sum(gau(x, y, .205*faces[i//2][2], .098*faces[i//2][3], 2) for i, (x, y) in enumerate(eyes))*st(L, .16, .34)
        self.shine = .10+.35*st(L, .72, .88)*a+.22*sum(gau(x, y+.5*b, .38*a, .18*b, 3) for x, y, a, b in faces)
        self.grain = film_noise(H, W, e); self.lamps = self.find_lamps(L)

    def find_lamps(self, L):
        """0 to 1: lamps, headlights, lit windows and the halo around them. Very bright and small, in a dark photo: in daylight, what is bright is only lit by the sun."""
        e, a = self.e, self.a; top = self.f.max(2); night = 1-st(float(L.mean()), .23, .32)
        core = st(top, .84, .97)*st(top-cv2.resize(blur(cv2.resize(top, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), 25*e), top.shape[::-1]), .22, .45)*night; core = core*(1-a*(1-st(L, .93, .99)))*(1-self.v)      # on a character, only what is burnt out: not a white shirt
        nb, lab, stats, _ = cv2.connectedComponentsWithStats((core > .1).astype(np.uint8)); keep = np.ones(nb, np.float32); mean = np.bincount(lab.ravel(), (self.h/(1500*e)).ravel(), nb)/np.maximum(stats[:, 4], 1)
        keep[(stats[:, 4] > .0012*L.size) & (mean < .1) | (stats[:, 4] > .00015*L.size) & (mean < (self.sky or -1)+.012)] = 0; core = core*keep[lab]      # large and very far: the sky through a window, a sunset, the moon
        halo = np.clip(blur(core, 7*e)*2.2+blur(core, 24*e)*2.5, 0, 1)*st(top, .25, .8)
        return np.maximum(core, halo*(1-.3*a))

    def shadow(self, l, reach, soft, steps=36, q=.5):
        """Share of light blocked: step towards the light and check whether the relief rises above the ray."""
        H, W = self.h.shape; g = cv2.resize(self.h, (round(W*q), round(H*q)), interpolation=cv2.INTER_AREA); reach, soft = (q*self.e*self.scale for q in (reach, soft))
        top = np.minimum(g, self.ceiling); lxy = max(float(np.hypot(l[0], l[1])), 1e-3); ux, uy, mz = l[0]/lxy, l[1]/lxy, l[2]/lxy; o = np.zeros_like(g)
        for t in np.linspace(.02, 1, steps)**1.4*reach:
            v = cv2.warpAffine(top, np.float32([[1, 0, -ux*t*q], [0, 1, -uy*t*q]]), (g.shape[1], g.shape[0]), borderMode=cv2.BORDER_REPLICATE)
            o = np.maximum(o, np.clip((v-g-t*mz-soft*.15)/(soft*(.4+t/reach)), 0, 1)*(1-.55*t/reach))
        return cv2.resize(blur(o, 4.4*q*self.e), (W, H), interpolation=cv2.INTER_LINEAR)

    @functools.cached_property
    def nooks(self):
        """What the automatic shading needs and the light does not change: hollows, ground next to the feet, wide slopes in x and y, where shading is allowed."""
        e, a = self.e, self.a; H, W = a.shape; pr = self.h/(1500*e); R = min(H, W); inside = 1-st(a-blur(a, 5*e), .02, .25)      # an outline must not turn into a black line
        hollow = sum(self.shadow((np.cos(t), np.sin(t), .75), 110, 16, 14, min(.5, 300/R)) for t in np.arange(8)*np.pi/4)/8; hollow = st(hollow, .06, .50)*a*(.2+.8*inside)
        feet = np.zeros_like(a); ground = find_ground(pr, self.threshold)
        if ground is not None:
            q = min(1, 260/R); d, s = (cv2.resize(v, (round(W*q), round(H*q)), interpolation=cv2.INTER_AREA) for v in (pr, a)); s = st(s, .6, .95); r = 26*e*q*max(self.scale, .45); o = np.zeros_like(d); steps = np.linspace(d.min(), d.max(), 18); w = max(float(steps[1]-steps[0]), 1e-4)
            for z in steps: near = np.abs(d-z)/w; v = s*np.clip(1-near/1.5, 0, 1); o += np.clip(1-near, 0, 1)*np.clip(2.2*blur(v, r)+1.8*blur(v, 2.6*r), 0, 1)      # only from what is as far away as this piece of ground
            feet = np.clip(cv2.resize(o, (W, H), interpolation=cv2.INTER_LINEAR), 0, 1)*(1-a)*(1-st(np.abs(pr-ground), .03, .07))
        allowed = (1-.45*self.v)*(.35+.65*st(blur(self.f.mean(2), 3*e), .03, .20))*(1-np.clip(self.eye_mask, 0, 1))*(1-self.lamps)      # less on faces and where the photo is already dark
        return hollow, feet, *(blur(self.n[..., i], 7*e*max(self.scale, .5)) for i in (0, 1)), a*(.1+.9*inside)*(1-.4*self.v), allowed

    def shade(self, l, other=0):
        """Automatic shading, 0 to 1: hollows, the ground next to the feet, and what turns away from the light l. other: light received from the second one."""
        hollow, feet, nx, ny, body, allowed = self.nooks; away = st(-(nx*l[0]+ny*l[1])/max(float(np.hypot(l[0], l[1])), 1e-3), .05, .75)*body*(1-other)
        return (1-(1-.56*hollow)*(1-.26*away)*(1-.62*feet))*allowed

    def drawn(self, p, points, x=0, y=0, size=1, turn=0, front=1, second=False):
        """Line drawn on the photo (fractions of it) -> line of the stencil, so that its shadow falls where it was drawn. The settings are those of cast."""
        d = p['sky' if second else 'key'][0]; vx, vy, _ = self.slope(unit(d[0], d[1], d[2]*front)); H, W = self.h.shape; R = min(H, W); q = np.float64(points); cx, cy = np.mean(self.faces, 0)[:2]
        at = lambda a, b: self.h[int(np.clip(b*H, 0, H-1)), int(np.clip(a*W, 0, W-1))]; g = np.median([at(*k) for k in q])-at(cx, cy); u, v = (q[:, 0]-cx-x)*W+g*vx*.25, (q[:, 1]-cy-y)*H+g*vy*.25; a = -np.radians(100*turn)
        return smooth_line(np.clip(np.stack([u*np.cos(a)-v*np.sin(a), u*np.sin(a)+v*np.cos(a)], 1)/R/size, -1.9, 1.9))

    def slope(self, l):
        """How far a shadow slides when the relief rises, in x and y, and how much the light comes from the side."""
        L = float(np.hypot(l[0], l[1])); k = max(L/max(l[2], .2), 1e-3); t = np.clip(k, .45, .9)/k/max(l[2], .2); vx, vy = l[0]*t, l[1]*t
        return vx, vy if abs(vy) >= .35 else -.35, L      # level light: the blinds must bend all the same

    def cast(self, l, style, soft, x=0, y=0, size=1, turn=0):
        """Shadow of the stencil, 0 to 1. Every point is followed back towards the light, so the shadow slides over the relief and breaks at the outlines. It gets wider and softer away from the light.
        x, y: moved by this share of the photo; turn: in hundreds of degrees."""
        own = not isinstance(style, str); dx, dy = x, y; H, W = self.h.shape; R = min(H, W); N = 1536 if own else 1024; x, y = np.mean(self.faces, 0)[:2]; wide = np.ptp([f[0] for f in self.faces])*W/R; q = N/(2*R*(2 if own else max(self.scale, .6, .9*wide) if style == 'Window' else max(self.scale, .75 if style in ('Leaves', 'Palm') else .5)))/size; vx, vy, L = self.slope(l)
        g = blur(self.h, 3.5*self.e); i, j = (int(np.clip(v*n, 0, n-1)) for v, n in ((y, H), (x, W))); g = g-g[i, j]      # the window falls on the face
        u, v = (self.X-x)*W, (self.Y-y)*H; away = -(u*l[0]+v*l[1])/max(L, .15)/R; z = 1 if own else 1/(1+.34*np.clip(away, -1, 1.6)); k = .25 if own else .55; u, v = (u+g*vx*k)*z-dx*W, (v+g*vy*k)*z-dy*H; a = (0 if own else -.16)-np.radians(100*turn)      # leaning a little: straight lines would follow the borders of the photo
        m = cv2.remap(soft_stencil(style, round(min(5., float(soft)/size), 1)), *(np.float32(c*q+N/2) for c in (u*np.cos(a)-v*np.sin(a), u*np.sin(a)+v*np.cos(a))), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT if own or style == 'Window' else cv2.BORDER_WRAP, borderValue=(0, 0, 0) if own else (1, 1, 1))
        w = np.clip(.35+(.30 if own else .70)*away-g/(700*self.e), 0, 2); m = m[..., 0]*np.clip(1-w, 0, 1)+m[..., 1]*(1-np.abs(w-1))+m[..., 2]*np.clip(w-1, 0, 1)
        return blur(m, .6*self.e)*(1 if self.sky is None else st(self.h/(1500*self.e), self.sky+.004, self.sky+.03))      # nothing on the sky

    def lens(self, r, p, edge, rays, dust, streak, flare, styles, size, source):
        """What the light does in the air and in the lens. It takes the color of the light, and the character can hide it."""
        H, W = self.h.shape; R = min(H, W); lx, ly = (min(1, max(0, v)) for v in p['center']); x, y = source or (lx, ly); c = np.array(p['key'][1]); c = c/max(c.max(), 1e-3); C = bvr(*c); a = self.a
        X, Y = (self.X-x)*W, (self.Y-y)*H; d = cv2.magnitude(X, Y)/R; angle = cv2.phase(X, Y); add = lambda r, o, top=.95: screen(r, np.clip(o, 0, top))
        q = max(2, int(.02*R)); i, j = int(y*(H-1)), int(x*(W-1)); see = 1-float(a[max(0, i-q):i+q+1, max(0, j-q):j+q+1].mean())      # share of the light that is not behind the character
        if edge: r = add(r, self.edge_light(p, C, styles['edge'])*edge)
        if rays: r = add(r, (self.shafts(x, y, d, angle, styles['rays'])*rays)[..., None]*C, .9)
        if dust: r = add(r, self.particles(lx, ly, C, p, styles['dust'], size)*dust)
        if streak:
            line = lambda u, v, n: np.exp(-np.abs(u)/n/size)*(.95*np.exp(-(v/(.0045*R*size))**2)+.38*np.exp(-np.abs(v)/(.016*R*size))); o = line(X, Y, .42*W)[..., None]; s = styles['streak']
            if s == 'Cross': o = np.maximum(line(X, Y, .22*R), line(Y, X, .22*R))[..., None]
            hue = (X/W*1.3 % 1)[..., None]*6      # Rainbow: the color changes along the line
            r = add(r, o*streak*(.3+.7*see)*(np.clip(np.abs((hue+np.float32([2, 4, 0])) % 6-3)-1, .12, 1) if s == 'Rainbow' else bvr(.45*c[0]+.2, .45*c[1]+.35, .45*c[2]+.6) if s == 'Cinema' else .25+.75*C))
        if flare: r = 1-(1-r**2.2)*np.exp(-self.flare(r, x, y, d/size, angle, bvr(*c**2.1), see, styles['flare'], size)*flare); r = np.clip(r, 0, 1)**(1/2.2)      # added as real light: the center burns to white, the color stays around it
        return r

    def edge_light(self, p, C, style):
        """Bright line at every jump in depth, also between two people: on the side of the light, or all around."""
        (gx, gy, _), e = p['key'][0], self.e; wide = style == 'Wide'; w = (st(self.h-blur(self.h, (15 if wide else 5)*e*max(self.scale, .6)), 12*e, (200 if wide else 90)*e)*self.a)[..., None]*.8
        side = 1.04*(self.n[..., 0]*gx+self.n[..., 1]*gy)/(np.hypot(gx, gy)+1e-3); lit = lambda s: np.clip(.35+s, 0, 1)[..., None]
        if style == 'Outline': return w*C
        if style == 'Two colors': f = np.array(p['sky'][1]); return w*(np.clip(.1+1.3*side, 0, 1)[..., None]*C+np.clip(.1-1.3*side, 0, 1)[..., None]*bvr(*f/max(f.max(), 1e-3)))
        return w*lit(side)*C

    def back_light(self, place, C, strength):
        """Light behind the characters: a halo around it that they hide, and a bright line on the outlines, on its side; all around when it is right behind them."""
        x, y = place; e, a = self.e, self.a; u, v = min(((x-q[0], y-q[1]) for q in self.faces), key=lambda d: np.hypot(*d)); far = min(1, np.hypot(u, v)/.35); n = np.hypot(u, v)+1e-3
        w = st(self.h-blur(self.h, 11*e*max(self.scale, .6)), 14*e, 130*e)*a; side = 1.04*(self.n[..., 0]*u+self.n[..., 1]*v)/n
        H, W = a.shape; d = np.hypot((self.X-x)*W, (self.Y-y)*H)/min(H, W)
        return np.clip(((w*1.15*(1-far+far*np.clip(.1+1.3*side, 0, 1))+(1-a)*(.42*np.exp(-(d/.42)**2)+.22*np.exp(-(d/.13)**2)))*strength)[..., None]*C, 0, .95)

    def shafts(self, x, y, d, angle, style):
        """The lit air is smeared away from the light, and cut by the character."""
        H, W = d.shape; h, w = H//2, W//2; small = lambda q: cv2.resize(q, (w, h), interpolation=cv2.INTER_AREA); smooth, lo, hi, base, more = {'Soft': (3.2, .40, .62, .6, .55), 'Beams': (2.4, .42, .60, .35, .95), 'Fine': (.8, .35, .75, .35, .95)}[style]
        n = blur(np.tile(np.random.default_rng(4).random(180).astype(np.float32), (1, 3)), smooth)[0, 180:361]; n = np.interp(cv2.resize(angle, (w, h), interpolation=cv2.INTER_NEAREST)*180/(2*np.pi), np.arange(181), n).astype(np.float32)
        o = small((1-self.a)*(.4+.6*self.far)*np.exp(-d/.6)*(.7+.4*self.f.mean(2)))*(base+more*st(n, lo, hi))
        for k in range(6): z = 1-.30/2**k; o = (o+cv2.warpAffine(o, np.float32([[1/z, 0, x*w*(1-1/z)], [0, 1/z, y*h*(1-1/z)]]), (w, h)))/2
        return cv2.resize(o, (W, H))*(1-.55*self.v)*(1-.35*self.a)*.95

    def particles(self, x, y, C, p, style, size):
        """Specks in the air, sharp or out of focus; most of them are behind the character."""
        H, W = self.h.shape; R = min(H, W); g = np.random.default_rng(9); front, back = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32); f = np.array(p['sky'][1]); f = bvr(*f/max(f.max(), 1e-3)); tint = np.zeros((H, W, 3), np.float32) if style == 'Bokeh' else None
        if style in ('Rain', 'Embers'):
            for k in range(420 if style == 'Rain' else 170):
                px, py, l, b, near = g.random(5); q = front if near < .35 else back; px, py = (1.2*px-.1)*W, (py**.6 if style == 'Embers' else py)*H; l, lean, thick = ((.05+.10*l)*R, .16, (.0011+.0014*near)*R) if style == 'Rain' else ((.002+.022*l*l)*R, 1.4*b-.7, (.0018+.0030*l)*R); l, thick = l*size, thick*size
                end = (px+lean*l, py-l); m = np.floor(np.minimum((px, py), end)-thick-2).astype(int); n = np.ceil(np.maximum((px, py), end)+thick+3).astype(int); m, n = np.maximum(m, 0), np.minimum(n, (W, H))
                if (n <= m).any(): continue
                s = slice(m[1], n[1]), slice(m[0], n[0]); u, v = self.X[s]*W-px, self.Y[s]*H-py; L = np.hypot(lean*l, l); k = np.clip((u*lean*l-v*l)/L/L, 0, 1); q[s] += np.exp(-(np.hypot(u-k*lean*l, v+k*l)/thick)**2)*(.12+.25*b if style == 'Rain' else (.5+.7*b)*(1-.7*k))
            if style == 'Embers': return (front+back*(1-self.a))[..., None]*bvr(1, .50, .13)+blur(front+back*(1-self.a), .008*R)[..., None]*bvr(1, .35, .06)*1.4
            return (front+back*(1-self.a))[..., None]*(.55+.25*C+.2*bvr(.7, .85, 1))
        for _ in range({'Dust': 260, 'Bokeh': 46, 'Snow': 620}[style]):
            px, py, u, b, near = g.random(5); px, py = px*W, py*H; glow = np.exp(-np.hypot(px-x*W, py-y*H)/(.75*R))
            if style == 'Dust': z = R*(.0016+.019*u**6); b = (.25+.75*b)*(.45+glow)*(.4 if u > .8 else 1.25)
            elif style == 'Bokeh': z = R*(.016+.050*u); b = (.10+.22*b)*(.6+glow); near = .3+.7*near      # nearly all behind
            else: z = R*(.0020+.0055*u+.030*max(0, u-.96)*25); b = (.45+.5*b)*(.35 if u > .96 else 1)
            z *= size; k = int(2*z+2); i, j = int(py), int(px); s = slice(max(0, i-k), i+k+1), slice(max(0, j-k), j+k+1); m = np.hypot(self.X[s]*W-px, self.Y[s]*H-py)/z; o = b*((1-st(m, .90, 1.06))*(.6+.4*np.clip(m, 0, 1)**4) if style == 'Bokeh' else 1-st(m, .35 if style == 'Snow' else .6, 1.25))
            if style == 'Bokeh': tint[s] += (o*(1 if near < .4 else 1-self.a[s]))[..., None]*(C if g.random() < .6 else f)
            else: (front if near < .4 else back)[s] += o
        return tint if style == 'Bokeh' else (front+back*(1-self.a))[..., None]*(.75+.25*C if style == 'Snow' else .35+.65*C)

    def flare(self, r, x, y, d, angle, C, see, style, size):
        """Light spread by the lens, in linear values: core, halo, veil, starburst, and reflections through the center of the picture. Softer over a face."""
        H, W = d.shape; R = min(H, W); q = FLARES[style]; calm = 1-.6*self.v; own = bvr(*q['own']); near = q['mix'][0]+q['mix'][1]*C+q['mix'][2]*own; veil = C+(own-C)*q['veil_own']
        glow = lambda d, n: q[n][2]/(1+(d/q[n][0])**2)**q[n][1]; X, Y = (self.X-x)*W/R/size, (self.Y-y)*H/R/size; e = np.hypot(X/.62, Y) if style == 'Cinema' else d
        o = (glow(e, 'core')*see)[..., None]*(near+.5)+(glow(e, 'halo')*(.3+.7*see)*calm)[..., None]*near+(glow(d, 'veil')*calm)[..., None]*veil
        if q['star']: a, side, k = q['star']; a = starburst(*a); N = len(a); z = side*R*size/N; o += cv2.warpAffine(a, np.float32([[z, 0, x*W-z*N/2], [0, z, y*H-z*N/2]]), (W, H), flags=cv2.INTER_CUBIC)*(near*k*see)*calm[..., None]
        for g in q['ghosts']: self.ghost(o, x, y, *g, *q['shape'], np.clip(1.6*calm-.6, .05, 1), size)
        to = np.cos(angle-np.arctan2((.5-y)*H, (.5-x)*W))      # 1 towards the center of the picture
        if style == 'Cinema':
            u, v = np.abs(X)*R/W, np.abs(Y); n = np.interp(self.X[0]-x, np.linspace(-1.2, 1.2, 90), blur(np.random.default_rng(5).random((1, 90)).astype(np.float32), 1.2)[0]).astype(np.float32)
            line = np.exp(-(v/(.003+.006*np.exp(-u/.09)))**2)*np.exp(-u/.38)*4.2*(.6+.8*n)+np.exp(-v/.016-u/.30)*.75+np.exp(-v/.06-u/.24)*.12
            for h, k, l in ((.017, .20, .16), (-.024, .12, .11), (.052, .06, .22)): line += np.exp(-((Y-h)/.0016)**2-u/l)*k      # weaker lines beside the main one
            o += (line*(.25+.75*see))[..., None]*own
        elif style == 'Vintage':
            for k, m in enumerate((.94, 1, 1.06)): o[..., k] += np.exp(-((d-.78*m)/.035)**2)*st(to, .1, 1)*calm*.014
        elif style == 'Prism':      # ring made of short rays, violet inside, red outside
            n = blur(np.tile(np.random.default_rng(6).random(400).astype(np.float32), (1, 3)), .8)[0, 400:801]; n = np.interp(angle, np.linspace(0, 2*np.pi, 401), n).astype(np.float32); n = (.25+1.5*st(n, .35, .75))*(.25+.75*st(to, -.3, .9))*calm*.06
            a = np.linspace(.28, .46, 200); c = sum(np.exp(-((a-.33-.085*k)/.010)**2)[:, None]*wave(430+230*k) for k in np.linspace(0, 1, 24)); i = np.clip((d-.28)/.18*199, 0, 199).astype(np.int32)
            o += (c.astype(np.float32)*st(a, .28, .30)[:, None]*(1-st(a, .44, .46))[:, None]).astype(np.float32)[i]*n[..., None]
        elif style == 'Mist': l = cv2.resize(np.clip(r**2.2-.18, 0, None).astype(np.float32), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); o += cv2.resize(blur(l, .003*R*size)*.5+blur(l, .0125*R*size)*.7, (W, H))      # the bright parts of the photo glow too
        return o

    def ghost(self, o, x, y, t, z, k, color, blades, turn, soft, rim, rainbow, cut, wide, calm, size):
        """Reflection of the lens opening. Each color has its own size: the border is a fine rainbow."""
        H, W = o.shape[:2]; R = min(H, W); vx, vy = (.5-x)*W, (.5-y)*H; L = np.hypot(vx, vy)+1e-6; z = z*R*size; k = k*calm; w = 1.3*z+4+rainbow*L*t
        s = tuple(slice(*(int(np.clip(c+i*w, 0, n)) for i in (-1, 1))) for c, n in ((y*H+vy*t, H), (x*W+vx*t, W)))
        if not o[s].size: return
        for i, g in enumerate((1, 0, -1)):
            q = t*(1+.6*rainbow*g); u, v = (self.X[s]*W-x*W-vx*q)/(z*(1+rainbow*g)*wide), (self.Y[s]*H-y*H-vy*q)/(z*(1+rainbow*g)); d = np.hypot(u, v)
            if blades: d = .45*d+.55/np.cos(np.pi/blades)**.5*np.max([u*np.cos(w)+v*np.sin(w) for w in turn+2*np.pi*np.arange(blades)/blades], axis=0)      # rounded blades
            m = 1-st(d, 1-soft, 1+soft)
            if cut: m *= 1-st(np.hypot(u-vx/L*cut, v-vy/L*cut), 1-2*soft, 1+2*soft)
            o[s+(i,)] += m*(1-rim+1.6*rim*np.clip(d, 0, 1)**5)*k[s]*color[2-i]

    def render(self, p, strength=1, softness=1, blur_amount=0, haze=0, front=1, darkness=1, fill_light=1, backdrop=1, exposure=0, warmth=0, saturation=1, contrast=0, grain=0, vignette=0, glow=0, fade=0, edge=0, rays=0, dust=0, streak=0, flare=0, cast=0, cast_x=0, cast_y=0, cast_size=1, cast_turn=0, cast_blur=1, strength2=1, front2=1, softness2=1, darkness2=1, cast2=0, cast_x2=0, cast_y2=0, cast_size2=1, cast_turn2=0, cast_blur2=1, drawing=(), drawing2=(), shade=0, styles={}, size=1, source=None):
        """strength and softness: 1 = the moment's setting; blur_amount and haze: 0 to 1, added to the background.
        front: higher = light more from the front; darkness: of the shadows; fill_light: light inside the shadows; backdrop: background brightness; exposure and warmth: -1 to 1, 0 = none.
        contrast, grain, vignette, glow (around bright areas) and fade (of the blacks): effects on top of the light, 0 = none, 1 = the moment's setting.
        cast: shadows of something outside the photo, 0 to 1; cast_x, cast_y, cast_size, cast_turn: see cast; cast_blur: multiplies their softness; drawing: lines of the style Drawing, see stencil; edge, rays, dust, streak, flare: see lens; 0 = none; styles: one name of STYLES for some of them;
        strength2 to darkness2, cast2 to cast_blur2: the same for the second light, unused without it;
        shade: automatic shading, see shade; 0 = none, 1 = normal;
        size: of the flare, the streak and the particles; source: (x, y) where flare, streak and rays start, None = the light."""
        e, a, n, v = self.e, self.a, self.n, self.v; (dk, ck, fk), (ds, cs, fs) = p['key'], p['sky']; second, behind = p.get('second'), p.get('behind'); shape, shape2 = (d if n == 'Drawing' else n for n, d in ((styles.get('cast', STYLES['cast'][0]), drawing), (styles.get('cast2', STYLES['cast2'][0]), drawing2))); cast, cast2 = cast if shape else 0, cast2 if shape2 else 0; fk = fk*strength; fs = fs*(strength2 if second else fill_light); k, s = unit(dk[0], dk[1], dk[2]*front), unit(ds[0], ds[1], ds[2]*(front2 if second else 1)); f = self.f
        if blur_amount:
            w = 1-a; g = blur(f*w[..., None], 14*blur_amount*e)/np.maximum(blur(w, 14*blur_amount*e), 1e-3)[..., None]      # the character must not bleed into the background
            q = (w*self.far)[..., None]; f = f*(1-q)+g*q
        cx, cy = p['center']; glow_at = lambda x, y: np.exp(-((self.X-x)/.62)**2-((self.Y-y)/.50)**2); near = glow_at(cx, cy)
        if p.get('relight', True):
            vk = 1-min(1, p['opacity']*darkness)*self.shadow(k, p['reach'], p['soft']*softness)*(1-.45*v); vs = 1 if behind else 1-min(1, p['opacity']*darkness2)*self.shadow(s, p['reach'], p['soft']*softness2)*(1-.45*v) if second else 1-.45*self.shadow(s, 170, 14)
            if cast: c = 1-cast*self.cast(k, shape, softness*cast_blur, cast_x, cast_y, cast_size, cast_turn); vk = vk*c; c = c[..., None]
            c2 = 1-cast2*self.cast(s, shape2, softness2*cast_blur2, cast_x2, cast_y2, cast_size2, cast_turn2) if cast2 and second and not behind else 1; vs = vs*c2
            nk, ns = np.clip(n@k, 0, 1), np.clip(n@s, 0, 1)
            if shade: f = f*(1-np.clip(shade*self.shade(k, ns*min(1, strength2) if second and not behind else 0), 0, .85))[..., None]
            lum = (bvr(*p['amb'])*fill_light+(fk*nk*vk)[..., None]*bvr(*ck)+(fs*ns*vs)[..., None]*bvr(*cs))*(1-.55*self.ao)[..., None]
            g = p['face_keep']*(.65 if second else 1)*v[..., None]; lum = lum*(1-g)+bvr(*p['face_light'])*(g*(.25+.75*c) if cast else g)      # two lights: the face must show both
            background = bvr(*p['background'][0])*(1-near[..., None])+bvr(*p['background'][1])*near[..., None]
            if cast: background = background*(1-.80*(1-c)); lum = lum*(1+.12*cast-.52*(1-c))*(1+(4*cast*c*(1-c))*bvr(.10, .01, -.03))      # the main light also lights a part of the rest; the border of a shadow on skin and cloth is a little warmer
            if second: w = (.8*min(1, strength2)*glow_at(*second)*(.2+.8*c2))[..., None]; background = background*(1-w)+bvr(*cs)*max(p['background'][1])/max(cs)*max(1, strength2)*w
            background = background*backdrop
            r = f*(lum*a[..., None]+background*(1-a[..., None]))*(1+.42*self.eye_mask)[..., None]
            r = np.maximum(r, f*self.lamps[..., None]*min(1, backdrop))      # a lamp gives its own light
            r = np.where(r > .68, .68+.30*(1-np.exp(-(r-.68)/.30)), r)
            for d, c, w, q, m in ((k, ck, .75, 34, vk), (s, cs, .42*(min(1, strength2) if second else 1), 30, vs)):
                hv = np.clip(n@unit(*(d+np.array([0, 0, 1]))), 0, 1)
                r = screen(np.clip(r, 0, 1), np.clip((hv**q*self.shine*m*a*w)[..., None]*bvr(*c), 0, .95))
            rim = self.outline*a*nk*vk*(1-.5*v)
            r = screen(r, np.clip(rim[..., None]*bvr(*ck)*.85*fk, 0, .95))
            if behind: r = screen(r, self.back_light(second, bvr(*cs)/max(cs), min(1.6, fs)))
            elif second: r = screen(r, np.clip((self.outline*a*ns*vs*(1-.5*v))[..., None]*bvr(*cs)*1.1*fs, 0, .95))
        else: r = f*(a+backdrop*(1-a))[..., None]
        qb, cb = p['haze']; b = haze*(qb*(.35+.65*near)*(1-.72*a)+.6*self.far*(1-a))
        r = screen(r, np.clip(b, 0, 1)[..., None]*bvr(*cb))
        if edge or rays or dust or streak or flare: r = self.lens(np.clip(r, 0, 1), p, edge, rays, dust, streak, flare, {n: styles.get(n, l[0]) for n, l in STYLES.items()}, size, source)
        r = screen(r, .30*glow*blur(np.clip(r-.66, 0, 1), 16*e)) if glow else r
        c = p['contrast']*contrast; r = r*(1-c)+r*r*(3-2*r)*c; r = bvr(.024, .027, .042)*fade+r*(1-.04*fade)
        r *= (1-min(1, p['vignette']*vignette)*st(np.hypot((self.X-.50)/.78, (self.Y-.42)/.80), .45, 1.15))[..., None]
        r = np.clip(r, 0, 1); r = 1-(1-r)**(2**exposure) if exposure > 0 else r*2**exposure
        r = r*bvr(1+.2*warmth, 1, 1-.2*warmth); q = r@bvr(.299, .587, .114); r = q[..., None]*(1-saturation)+r*saturation
        if grain: r = add_grain(r, self.grain, grain)
        return (np.clip(r, 0, 1)*255+.5).astype(np.uint8)
