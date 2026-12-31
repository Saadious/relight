# Edge cases of the engine: it must neither crash nor return an empty image: python tests/test_engine.py
import os, sys, cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import engine as m
g = np.random.default_rng(1); im = g.integers(40, 200, (300, 533, 3), np.uint8)
Y, X = np.mgrid[0:300, 0:533]; ball = (((X-260)**2+(Y-170)**2 < 110**2)*40000+5000).astype(np.uint16)
for name, depth in dict(landscape=ball, flat=np.zeros_like(ball), full=np.full_like(ball, 65535)).items():
    s = m.Scene(im, depth)
    for x, y in ((.5, .5), (0, 0), (1, 1)):
        r = s.render(m.move_light(m.M['night'], x, y), strength=2, softness=.3, blur_amount=1, haze=1, flare=2, streak=2, rays=2, dust=2, edge=2)
        assert r.shape == im.shape and r.dtype == np.uint8 and np.isfinite(s.n).all() and r.std() > 1, name
s = m.Scene(im, ball)
for v in (0, 1):      # every setting at its minimum, then maximum, with pure colors and black
    o = {n: (lo, hi)[v] for n, lo, hi in (('strength', 0, 2), ('front', .3, 3), ('softness', .3, 3), ('darkness', 0, 1.6), ('fill_light', 0, 2), ('shade', 0, 1.5), ('cast', 0, 1), ('backdrop', 0, 2), ('blur_amount', 0, 1), ('haze', 0, 1), ('exposure', -1, 1), ('warmth', -1, 1), ('saturation', 0, 2), ('contrast', 0, 3), ('grain', 0, 3), ('vignette', 0, 2), ('glow', 0, 3), ('fade', 0, 3), ('edge', 0, 2), ('rays', 0, 2), ('dust', 0, 2), ('streak', 0, 2), ('flare', 0, 2), ('size', .3, 3))}
    for p in m.M.values():
        for c in ((0, 0, 255), (0, 0, 0)):
            t = m.tint(p, c, c); assert np.isfinite(np.concatenate([t['key'][1], t['amb'], t['face_light'], *t['background']])).all()
            with np.errstate(all='raise', under='ignore'): s.render(t, **o)
p = m.move_light({**m.M['midday'], 'amb': (1, 1, 1), 'key': (m.M['midday']['key'][0], (1, 1, 1), 0), 'sky': (m.M['midday']['sky'][0], (1, 1, 1), 0), 'background': ((1, 1, 1),)*2}, 0, 0)
s = m.Scene(im, np.zeros_like(ball), None, [(-5, -5, .1, .1)]); d = np.abs(s.render(p).astype(int)-im)[im < 170]; assert d.max() <= 1, 'neutral light and no effect must give the photo itself, except eyes and highlights'
s = m.Scene(im, ball); assert (s.render(m.M['original']) == im).all(), 'the original light must give the photo itself'; assert (s.render(m.M['original'], strength=2, front=3, darkness=1.6, fill_light=0) == im).all() and (s.render(m.M['original'], exposure=.5) > im).any()
dark = np.full_like(im, 30); s = m.Scene(dark, ball, .4, [(260/533, .5, .1, .2)]); look = lambda x, y, **k: s.render(m.move_light(m.M['night'], x, y), **k).astype(int); gain = lambda x, y, **k: look(x, y, **k)-look(x, y)
for n in ('flare', 'streak', 'rays', 'dust', 'edge'): g = gain(.1, .1, **{n: 1}); assert g.min() >= -1 and g.max() > 20, n+' must only add light'
seen = []
for n, l in m.STYLES.items():
    if n in ('cast', 'cast2'): continue      # a shadow, not a light: tested below
    for q in l: g = gain(.1, .1, **{n: 1, 'styles': {n: q}}); assert g.min() >= -1 and g.max() > 15, (n, q); assert all(np.abs(g-o).max() > 5 for o in seen), (n, q, 'looks like another one'); seen.append(g)
assert (look(.1, .1, dust=1, styles={}) == look(.1, .1, dust=1, styles={'dust': 'Dust'})).all()
g = gain(.1, .1, flare=1, source=(.9, .1)); assert g[25:35, 475:485].mean() > 100 > 5*g[25:35, 48:58].mean(), 'the flare must follow its own point'
for n in ('flare', 'streak', 'dust'): a, b = ((gain(.1, .1, **{n: 1, 'size': k}) > 12).sum() for k in (.5, 2)); assert b > 1.3*a, n+' must grow with the size'
assert gain(.1, .1, flare=1)[25:35, 48:58].mean() > 100 > 3*gain(260/533, .55, flare=1)[160:170, 255:265].mean(), 'the character hides the flare'; assert gain(.1, .1, rays=1)[60, 100].mean() > 2*gain(.1, .1, rays=1)[170, 260].mean()
two = (np.where((X-130)**2+(Y-150)**2 < 60**2, 22000, 3000)+np.where((X-400)**2+(Y-150)**2 < 80**2, 60000, 0)).clip(0, 65535).astype(np.uint16)      # a far and a near person
faces = [(400/533, .5, .12, .2), (130/533, .5, .08, .15)]; t = m.guess_threshold(two, faces); s = m.Scene(im, two, t, faces)
assert m.guess_threshold(two) > .33 > t+.05, 'the far person must not be background'; assert min(s.a[150, 130], s.v[150, 130], s.v[150, 400]) > .9 and s.a[20, 270] < .1
wall = (np.where((X-260)**2+(Y-150)**2 < 60**2, .9, .4)*65535).astype(np.uint16); q = m.Scene(im, wall, .2, [(.49, .5, .05, .1)]); assert q.ao[150, 325:340].max() < .05, 'no dark halo on a wall behind someone'
dome = (np.sqrt(np.clip(110**2-(X-260)**2-(Y-170)**2, 0, None))/110*30000+(ball > 9000)*20000+5000).astype(np.uint16); s = m.Scene(np.full_like(im, 90), dome); p = m.tint(m.move_light(m.M['night'], .02, .5), (255, 0, 0), (0, 0, 255)); g = s.render(m.second_light(p, .98, .5)).astype(int)-s.render(p); assert g[170, 330, 0] > 15 > g[170, 190, 0]+5 and g[60, 500, 0] > 15, 'the second light comes from its own side, on the character and on the background'
g = s.render(m.second_light(p, .75, .5, True)).astype(int)-s.render(p); assert g[165:175, 255:265, 0].max() < 8 and g[170, 362:370, 0].max() > 25 and g[150, 400, 0] > 40, 'from behind: the outline and the background, not the front'
grey = np.full_like(im, 120); s = m.Scene(grey, dome, .3); p = m.move_light(m.M['golden_hour'], .9, .2); r = s.render(p).astype(int); assert s.sky is not None and (s.render(p, cast=0, styles={'cast': 'Fence'}) == r).all()
l = [s.render(p, cast=1, styles={'cast': n}).astype(int) for n in m.STYLES['cast'][:-1]]; assert all((q <= 1.16*r+2).all() and (r-q)[100:240, 200:320].max() > 25 and np.abs(q-r)[20:280, 5:60].max() <= 1 for q in l), 'shadows on the character, nothing on the sky'
assert all(np.abs(q-t).max() > 25 for i, q in enumerate(l) for t in l[:i]) and np.abs(s.render(m.move_light(p, .1, .2), cast=1).astype(int)-s.render(m.move_light(p, .1, .2))).max() > 25
flat = m.Scene(grey, np.full_like(dome, 30000), .2); k = m.unit(.8, -.6, .62); s.sky = None; assert np.abs(flat.cast(k, 'Blinds', 1)-s.cast(k, 'Blinds', 1))[100:240, 200:320].max() > .5, 'the shadow must follow the relief'
lamp = np.full_like(im, 25); lamp[40:52, 60:72] = 250; lamp[100:240, 200:320] = 225; s = m.Scene(lamp, np.maximum(ball, 9000+20*X).astype(np.uint16)); r = s.render(m.M['night']); assert r[46, 66].min() > 200 and s.lamps[170, 260] < .05, 'a lamp stays lit, a white shirt is not a lamp'
assert m.Scene(np.maximum(lamp, 120), ball).lamps.max() == 0, 'nothing is a lamp in daylight'; lamp[40:52] = 25; lamp[10:60, 10:120] = 250; assert m.Scene(lamp, np.maximum(ball, 2000)).lamps[35, 60] < .05, 'the sky through a window is not a lamp'
s = m.Scene(np.full_like(im, 90), dome); p = m.move_light(m.M['night'], .02, .5); q = m.second_light(p, .98, .5); o = dict(strength2=.3, front2=3, softness2=3, darkness2=1.6, cast2=1); assert (s.render(p, **o) == s.render(p)).all(), 'without a second light its settings do nothing'
for n, v in o.items(): assert np.abs(s.render(q, **{n: v}).astype(int)-s.render(q)).max() > 3, n
s = m.Scene(np.full_like(im, 90), dome); assert np.abs(s.render(p, cast=.01).astype(int)-s.render(p)).max() <= 3, 'no jump when the slider leaves zero'
r = s.render(p, cast=1).astype(int); assert all(np.abs(s.render(p, cast=1, **{n: v}).astype(int)-r).max() > 15 for n, v in dict(cast_x=.1, cast_y=.1, cast_size=2, cast_turn=.4, cast_blur=3).items()); assert (s.render(p, cast_x=.5, cast_size=2) == s.render(p)).all()
w = s.drawn(p, [(.42, .5), (.5, .42), (.56, .5), (.5, .66), (.42, .5)], x=.1, size=1.4, turn=.5); o = dict(cast=1, cast_x=.1, cast_size=1.4, cast_turn=.5, styles={'cast': 'Drawing'}); g = s.render(p, cast=0).astype(int)-s.render(p, drawing=(w,), **o); assert w[0] and g[160, 265].max() > 20 and g[160, 170].max() < 5, 'the drawn shadow falls where it was drawn, whatever the settings'
assert (s.render(p, **o) == s.render(p)).all() and not m.smooth_line([(0, 0), (.5, 0)])[0] and len(m.smooth_line([(.1, .1)])[1]) == 2 and s.render(p, drawing=(m.smooth_line([(.1, .1)]),), **o).std() > 1
small = m.Scene(im, two, t, [(.5, .5, .02, .05)]); assert small.scale < .3 and s.scale == 1 == m.Scene(im, two).scale
for x, y in ((0, 0), (1, 1), (-.1, .5), (1.1, .5)): assert .05 <= m.guess_threshold(two, [(x, y, .1, .1)]) <= 1, 'face cut by the edge'
floor = np.where(Y > 120, (Y-120)/180*.8, 0); legs = (abs(X-260) < 30) & (Y > 40) & (Y < 270); stand = (np.where(legs, np.maximum(floor, .62), floor)*65535).astype(np.uint16)      # someone standing on the ground
s = m.Scene(im, stand, .4); assert s.a[230, 260] > .9 and s.a[150:, :200].max() < .1 and s.a[285, 260] < .1, 'the ground is not part of the character'
g = m.Scene(np.full_like(im, 120), stand, .4); p = m.move_light(m.M['golden_hour'], .9, .2); r = g.render(p).astype(int); d = r-g.render(p, shade=1); assert d.min() >= -1 and d[258:262, 240:280].min() > 15 and d[20:100, 20:120].max() <= 1, 'automatic shading: darker next to the feet, nothing far away'
s = m.Scene(np.full_like(im, 120), dome, .3); x = s.shade(m.unit(.8, 0, .62)); assert x[170, 180:200].mean() > .05+x[170, 320:340].mean() and (g.render(p, shade=0) == r).all() and np.abs(r-g.render(p, shade=.01)).max() <= 2, 'more on the side away from the light, no jump at zero'
kerb = stand.copy(); kerb[285:] = 65535; bump = (X > 60) & (X < 120) & (Y > 200) & (Y < 230); kerb[bump] += 1600; s = m.Scene(im, kerb, .4)
assert s.a[230, 260] > .9 and s.a[215, 90] < .1 and s.a[295, 90] < .1, 'neither a bump nor a kerb is a character'
assert m.find_ground(cv2.imread(os.path.join(HERE, 'sample_depth.png'), -1)/np.float32(65535), .36) is None, 'a chest is not the ground'
import depth
l = depth.find_faces(cv2.imdecode(np.fromfile(os.path.join(HERE, 'sample.webp'), np.uint8), 1)); assert len(l) == 1 and np.allclose(l[0][0], (.59, .385, .19, .12), atol=.02), l
assert depth.find_faces(im) == []
s = depth.session(False, depth.UPSCALE); g = cv2.imdecode(np.fromfile(os.path.join(HERE, 'sample.webp'), np.uint8), 1)[500:801, 400:733]; seen = []; r = depth.enlarge(g, s, seen.append)
assert r.shape == (602, 666, 3) and seen[-1] == 1 and np.abs(r.astype(int)-cv2.resize(g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)).mean() < 3, 'same image, larger'
assert np.abs(r.astype(int)-depth.enlarge(g, s, seen.append, 130)).max() <= 6, 'no seam between tiles'; assert depth.enlarge(g[:3, :5], s, seen.append).shape == (6, 10, 3)
print('edge cases ok')
