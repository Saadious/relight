# Relights a character photo from its depth map
# Distances are written for an image whose short side is 1125 px, then multiplied by e, so the preview matches the full size.
import cv2, numpy as np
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

# styles of the lens effects, the first one is the default
STYLES = {'flare': ('Classic', 'Star', 'Halo', 'Vintage'), 'streak': ('Cinema', 'Color', 'Cross', 'Rainbow'), 'rays': ('Soft', 'Beams', 'Fine'), 'dust': ('Dust', 'Bokeh', 'Snow', 'Rain', 'Embers'), 'edge': ('Thin', 'Wide', 'Two colors', 'Outline')}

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
        self.far = st(threshold-pr, 0, .15)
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
        self.grain = film_noise(H, W, e)

    def shadow(self, l, reach, soft, steps=36):
        """Share of light blocked: step towards the light and check whether the relief rises above the ray."""
        H, W = self.h.shape; q = .5; g = cv2.resize(self.h, (round(W*q), round(H*q)), interpolation=cv2.INTER_AREA); reach, soft = (q*self.e*self.scale for q in (reach, soft))
        top = np.minimum(g, self.ceiling); lxy = max(float(np.hypot(l[0], l[1])), 1e-3); ux, uy, mz = l[0]/lxy, l[1]/lxy, l[2]/lxy; o = np.zeros_like(g)
        for t in np.linspace(.02, 1, steps)**1.4*reach:
            v = cv2.warpAffine(top, np.float32([[1, 0, -ux*t*q], [0, 1, -uy*t*q]]), (g.shape[1], g.shape[0]), borderMode=cv2.BORDER_REPLICATE)
            o = np.maximum(o, np.clip((v-g-t*mz-soft*.15)/(soft*(.4+t/reach)), 0, 1)*(1-.55*t/reach))
        return cv2.resize(blur(o, 2.2*self.e), (W, H), interpolation=cv2.INTER_LINEAR)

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
        if flare: r = add(r, self.flare(x, y, d/size, angle, C, see, styles['flare'], size)*flare*(.35+.65*see), .98)
        return r

    def edge_light(self, p, C, style):
        """Bright line at every jump in depth, also between two people: on the side of the light, or all around."""
        (gx, gy, _), e = p['key'][0], self.e; wide = style == 'Wide'; w = (st(self.h-blur(self.h, (15 if wide else 5)*e*max(self.scale, .6)), 12*e, (200 if wide else 90)*e)*self.a)[..., None]*.8
        side = 1.04*(self.n[..., 0]*gx+self.n[..., 1]*gy)/(np.hypot(gx, gy)+1e-3); lit = lambda s: np.clip(.35+s, 0, 1)[..., None]
        if style == 'Outline': return w*C
        if style == 'Two colors': f = np.array(p['sky'][1]); return w*(np.clip(.1+1.3*side, 0, 1)[..., None]*C+np.clip(.1-1.3*side, 0, 1)[..., None]*bvr(*f/max(f.max(), 1e-3)))
        return w*lit(side)*C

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

    def flare(self, x, y, d, angle, C, see, style, size):
        """Core, star, reflections through the center of the picture, rainbow ring."""
        H, W = d.shape; R = min(H, W); calm = 1-.7*self.v; to = np.arctan2((.5-y)*H, (.5-x)*W)      # calm: softer over a face
        rays = {'Classic': ((3, .35, 260, .63), (4, 1.1, 420, .35), (5, .2, 700, .25)), 'Star': ((2, 0, 1500, 1.1), (2, np.pi/4, 1100, .55)), 'Halo': (), 'Vintage': ((3, .1, 160, .5),)}[style]
        star = sum((np.abs(np.cos(angle*n+f))**s*k for n, f, s, k in rays), np.zeros_like(d))*np.exp(-d/(.34 if style == 'Star' else .16)); veil = {'Classic': .13, 'Star': .10, 'Halo': .22, 'Vintage': .26}[style]
        o = ((1.3*np.exp(-(d/.022)**2))[..., None]*(.5+.5*C)+(.55*np.exp(-d/.075)+star)[..., None]*C)*see+(veil*np.exp(-d/.32))[..., None]*C
        spots = {'Classic': ((.45, .030, .30, (1, .75, .5)), (.72, .016, .42, (.6, .9, 1)), (1.12, .055, .19, (.7, 1, .75)), (1.38, .024, .38, (1, .6, .8)), (1.65, .090, .14, (.65, .75, 1)), (2., .038, .27, (1, .85, .6)), (2.25, .13, .10, (.8, .65, 1))),
                 'Vintage': ((.35, .040, .30, (1, .55, .25)), (.62, .075, .18, (1, .7, .3)), (.90, .028, .42, (.4, .9, .85)), (1.25, .110, .15, (1, .5, .25)), (1.55, .050, .30, (.35, .8, .9)), (1.95, .160, .12, (1, .65, .3)))}.get(style, ())
        for t, z, k, q in spots:
            px, py, z = (x+(.5-x)*t)*W, (y+(.5-y)*t)*H, z*R*size; s = tuple(slice(max(0, int(m-1.2*z)), max(0, int(m+1.2*z)+1)) for m in (py, px)); u, v = self.X[s]*W-px, self.Y[s]*H-py
            g = (np.max([np.abs(u*np.cos(w)+v*np.sin(w)) for w in (.3, .3+np.pi/3, .3+2*np.pi/3)], axis=0) if style == 'Vintage' and u.size else np.hypot(u, v))/z      # Vintage: six-sided, like the blades of an old lens
            o[s] += ((1-st(g, .92, 1.04))*(.55+.45*np.clip(g, 0, 1)**3)*k*calm[s])[..., None]*bvr(*q)*(.4+.6*C)
        ring, wide, strength = {'Classic': (.615, .018, .08), 'Halo': (.36, .030, .20), 'Vintage': (.80, .030, .06)}.get(style, (1, 1, 0)); side = strength*calm*(1 if style == 'Halo' else st(np.cos(angle-to), -.2, 1))
        if strength:
            for k, m in enumerate((1.03, 1, .97) if style != 'Halo' else (.93, 1, 1.07)): o[..., k] += np.exp(-((d-m*ring)/wide)**2)*side      # rainbow
        return o

    def render(self, p, strength=1, softness=1, blur_amount=0, haze=0, front=1, darkness=1, fill_light=1, backdrop=1, exposure=0, warmth=0, saturation=1, contrast=0, grain=0, vignette=0, glow=0, fade=0, edge=0, rays=0, dust=0, streak=0, flare=0, styles={}, size=1, source=None):
        """strength and softness: 1 = the moment's setting; blur_amount and haze: 0 to 1, added to the background.
        front: higher = light more from the front; darkness: of the shadows; fill_light: light inside the shadows; backdrop: background brightness; exposure and warmth: -1 to 1, 0 = none.
        contrast, grain, vignette, glow (around bright areas) and fade (of the blacks): effects on top of the light, 0 = none, 1 = the moment's setting.
        edge, rays, dust, streak, flare: see lens; 0 = none; styles: one name of STYLES for some of them;
        size: of the flare, the streak and the particles; source: (x, y) where flare, streak and rays start, None = the light."""
        e, a, n, v = self.e, self.a, self.n, self.v; (dk, ck, fk), (ds, cs, fs) = p['key'], p['sky']; fk = fk*strength; fs = fs*fill_light; k, s = unit(dk[0], dk[1], dk[2]*front), unit(*ds); f = self.f
        if blur_amount:
            w = 1-a; g = blur(f*w[..., None], 14*blur_amount*e)/np.maximum(blur(w, 14*blur_amount*e), 1e-3)[..., None]      # the character must not bleed into the background
            q = (w*self.far)[..., None]; f = f*(1-q)+g*q
        vk = 1-min(1, p['opacity']*darkness)*self.shadow(k, p['reach'], p['soft']*softness)*(1-.45*v); vs = 1-.45*self.shadow(s, 170, 14)
        nk, ns = np.clip(n@k, 0, 1), np.clip(n@s, 0, 1)
        lum = (bvr(*p['amb'])*fill_light+(fk*nk*vk)[..., None]*bvr(*ck)+(fs*ns*vs)[..., None]*bvr(*cs))*(1-.55*self.ao)[..., None]
        g = p['face_keep']*v[..., None]; lum = lum*(1-g)+bvr(*p['face_light'])*g
        cx, cy = p['center']; near = np.exp(-((self.X-cx)/.62)**2-((self.Y-cy)/.50)**2)
        background = bvr(*p['background'][0])*(1-near[..., None])+bvr(*p['background'][1])*near[..., None]; background = background*backdrop
        r = f*(lum*a[..., None]+background*(1-a[..., None]))*(1+.42*self.eye_mask)[..., None]
        r = np.where(r > .68, .68+.30*(1-np.exp(-(r-.68)/.30)), r)
        for d, c, w, q, m in ((k, ck, .75, 34, vk), (s, cs, .42, 30, vs)):
            hv = np.clip(n@unit(*(d+np.array([0, 0, 1]))), 0, 1)
            r = screen(np.clip(r, 0, 1), np.clip((hv**q*self.shine*m*a*w)[..., None]*bvr(*c), 0, .95))
        rim = self.outline*a*nk*vk*(1-.5*v)
        r = screen(r, np.clip(rim[..., None]*bvr(*ck)*.85*fk, 0, .95))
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
