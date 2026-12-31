# The three models: depth of a photo (bright = near), faces in it, and enlargement
import os, traceback, cv2, numpy as np, onnxruntime as ort
# '..', 'app': a light update brings its own folder of code, next to this one, without the models
MODEL, FACES, UPSCALE = (os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app', 'model', n) for n in ('model.onnx', 'faces.onnx', 'upscale.onnx'))

def session(gpu=False, model=None):
    o = ort.SessionOptions(); o.intra_op_num_threads = 6
    if gpu: o.enable_mem_pattern = False      # required by DirectML; high_performance: the real graphics card on laptops that have two
    return ort.InferenceSession(model or MODEL, o, providers=([('DmlExecutionProvider', {'performance_preference': 'high_performance'})] if gpu else [])+['CPUExecutionProvider'])

def compute_depth(rgb, s, side=1036):
    """rgb uint8 -> 16-bit map of the same size."""
    H, W = rgb.shape[:2]; e = side/min(H, W)
    w, h = (max(14, round(v*e/14)*14) for v in (W, H))
    x = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA if e < 1 else cv2.INTER_CUBIC).astype(np.float32)/255
    x = ((x-np.float32([.485, .456, .406]))/np.float32([.229, .224, .225])).transpose(2, 0, 1)[None]
    def run_once(v):
        d = s.run(None, {s.get_inputs()[0].name: np.ascontiguousarray(v)})[0].squeeze()
        d = cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC); return (d-d.min())/max(float(np.ptp(d)), 1e-6)
    d = (run_once(x)+run_once(x[..., ::-1])[:, ::-1])/2      # average with the mirrored image: more stable
    return ((d-d.min())/max(float(np.ptp(d)), 1e-6)*65535).astype(np.uint16)

def find_faces(im, side=1080):
    """BGR image -> one (ellipse, (eye, eye)) per face, largest first, as fractions of the image; empty if none is found."""
    H, W = im.shape[:2]; k = min(1, side/max(H, W)); x = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); h, w = x.shape[:2]
    try: l = cv2.FaceDetectorYN.create('onnx', np.fromfile(FACES, np.uint8), np.zeros(0, np.uint8), (w, h), .7, .3).detect(x)[1]      # read by numpy: OpenCV fails on paths with accents
    except Exception: traceback.print_exc(); l = None      # the photo must still open
    l = [] if l is None else sorted(l.astype(float).tolist(), key=lambda q: -q[2])
    return [(((x+.5*a)/w, (y+.56*b)/h, .51*a/w, .41*b/h), ((ax/w, ay/h), (bx/w, by/h))) for x, y, a, b, ax, ay, bx, by, *_ in l]

def depth_map(rgb):
    """Graphics card, or processor if it fails; the model is reloaded for each photo (<1 s) to give the card its memory back."""
    try: return compute_depth(rgb, session(True))
    except Exception: traceback.print_exc(); return compute_depth(rgb, session())

def enlarge(im, s, progress, largest=700, pad=36):
    """BGR image -> twice as large, tile by tile to spare the memory; pad: overlap, so that no seam shows."""
    H, W = im.shape[:2]; h, w = (-(-T//-(-T//largest)) for T in (H, W)); out = np.zeros((2*H, 2*W, 3), np.uint8); name = s.get_inputs()[0].name      # h, w: equal tiles, all the same size
    x = cv2.copyMakeBorder(im, pad, pad+h, pad, pad+w, cv2.BORDER_REPLICATE)[..., ::-1]; tiles = [(a, b) for a in range(0, H, h) for b in range(0, W, w)]
    for i, (a, b) in enumerate(tiles):
        v = s.run(None, {name: x[a:a+h+2*pad, b:b+w+2*pad].transpose(2, 0, 1)[None].astype(np.float32)/255})[0][0].transpose(1, 2, 0)      # the model enlarges 4 times
        v = cv2.resize(v, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)[2*pad:2*(pad+h), 2*pad:2*(pad+w), ::-1]; q = out[2*a:2*(a+h), 2*b:2*(b+w)]; q[:] = (np.clip(v[:q.shape[0], :q.shape[1]], 0, 1)*255+.5).astype(np.uint8); progress((i+1)/len(tiles))
    return out

def upscale(im, progress=lambda v: None):
    """Graphics card, or processor if it fails."""
    try: return enlarge(im, session(True, UPSCALE), progress)
    except Exception: traceback.print_exc(); return enlarge(im, session(False, UPSCALE), progress)
