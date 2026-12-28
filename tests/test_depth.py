# Depth on the graphics card, then on the processor when the card fails, against a reference map: python tests/test_depth.py   (about 40 s, needs the model)
import os, sys, cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import time, depth, window
im = window.read_image(os.path.join(HERE, 'sample.webp'))[..., ::-1]; ref = cv2.imread(os.path.join(HERE, 'sample_depth.png'), -1)/65535.; real, seen = depth.session, []
def check(name):
    t = time.time(); d = depth.depth_map(im)/65535.; c, e = np.corrcoef(d.ravel(), ref.ravel())[0, 1], np.abs(d-ref).mean(); print('%s %.1fs, correlation %.5f, mean difference %.4f' % (name, time.time()-t, c, e)); assert c > .995 and e < .015
def broken(gpu=False):
    seen.append(gpu)
    if gpu: raise RuntimeError('simulated failure')
    return real()
check('default'); depth.session = broken; check('after a simulated card failure'); assert seen == [True, False]
