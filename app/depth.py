# Depth of a photo with ONNX Runtime (bright = near)
import os, traceback, cv2, numpy as np, onnxruntime as ort
MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'model', 'model.onnx')

def session(gpu=False):
    o = ort.SessionOptions(); o.intra_op_num_threads = 6
    if gpu: o.enable_mem_pattern = False      # required by DirectML; high_performance: the real graphics card on laptops that have two
    return ort.InferenceSession(MODEL, o, providers=([('DmlExecutionProvider', {'performance_preference': 'high_performance'})] if gpu else [])+['CPUExecutionProvider'])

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

def depth_map(rgb):
    """Graphics card, or processor if it fails; the model is reloaded for each photo (<1 s) to give the card its memory back."""
    try: return compute_depth(rgb, session(True))
    except Exception: traceback.print_exc(); return compute_depth(rgb, session())
