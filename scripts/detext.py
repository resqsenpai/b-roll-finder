"""Erase text (captions, watermarks, logos) from a GIF clip WITHOUT cropping it.
RapidOCR finds text in each frame -> mask (dilated, held a few frames) -> LaMa (OpenCV Zoo ONNX) inpaints a
region around the mask -> only masked pixels are blended back. Frames outside [t0, t1] are left as they are
(they are never shown). Writes <out> (default gifs_clean/<tenor id or file name>.mp4) at the source frame rate, full frame, same size.
LaMa model: --model, else ~/.incomplete-motion/lama/lama.onnx, else D:/Vegi/work/models/lama.onnx.
usage: python -I detext.py <gif.mp4> [--out clean.mp4] [--cut] [--t0 s --t1 s] [--box x,y,w,h]... [--nobox x,y,w,h]... [--audit]
Copied into b-roll-finder from D:/Vegi/work/detext.py (2026-12-19); the original is unchanged."""
import argparse, os, re, subprocess, sys, json, time
import numpy as np, cv2
import onnxruntime as ort

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("--out", help="output mp4 (default gifs_clean/<id>.mp4)")
ap.add_argument("--model", help="path to lama.onnx")
ap.add_argument("--cut", action="store_true",
                help="decode and write only [t0, t1] (use for long clips: the whole video is otherwise held in memory)")
ap.add_argument("--t0", type=float, default=0.0)
ap.add_argument("--t1", type=float, default=1e9)
ap.add_argument("--box", action="append", default=[], help="extra always-masked box x,y,w,h (source px)")
ap.add_argument("--nobox", action="append", default=[], help="ignore OCR hits inside x,y,w,h")
ap.add_argument("--audit", action="store_true", help="only list the text found")
ap.add_argument("--min_score", type=float, default=0.5)
ap.add_argument("--hold", type=int, default=2)
ap.add_argument("--grow", type=int, default=7)
args = ap.parse_args()

_m = re.search(r"(\d{8,})", os.path.basename(args.src))
tid = _m.group(1) if _m else os.path.splitext(os.path.basename(args.src))[0]
out_path = args.out or os.path.join("gifs_clean", f"{tid}.mp4")
os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
MODEL = next((m for m in [args.model, os.path.join(os.path.expanduser("~"), ".incomplete-motion", "lama", "lama.onnx"),
                          "D:/Vegi/work/models/lama.onnx"] if m and os.path.exists(m)), None)
if MODEL is None and not args.audit:
    sys.exit("lama.onnx not found: pass --model, or put it in ~/.incomplete-motion/lama/lama.onnx")
st = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height,avg_frame_rate", "-of", "json", args.src],
                               capture_output=True, text=True).stdout)["streams"][0]
W, H, fr = st["width"], st["height"], st["avg_frame_rate"]
n_, d_ = map(float, fr.split("/")); fps = n_ / d_
_in = ["-i", args.src]
if args.cut:
    if args.t1 >= 1e9:
        sys.exit("--cut needs --t1")
    _in = ["-ss", f"{args.t0:.3f}", "-t", f"{args.t1 - args.t0:.3f}", "-i", args.src]
    args.t1, args.t0 = args.t1 - args.t0, 0.0
raw = subprocess.run(["ffmpeg", "-v", "error", *_in, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                     capture_output=True).stdout
frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).copy()
N = len(frames)
i0 = max(0, int(args.t0 * fps) - args.hold - 1)
i1 = min(N, int(np.ceil(args.t1 * fps)) + args.hold + 2)

from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
masks = np.zeros((N, H, W), np.uint8)
seen = {}
nob = [tuple(map(int, b.split(","))) for b in args.nobox]
for i in range(i0, i1):
    res, _ = ocr(frames[i], use_cls=False)
    for box, txt, score in (res or []):
        if float(score) < args.min_score or len(txt.strip()) < 2:
            continue
        pts = np.array(box, np.int32)
        x, y, w, h = cv2.boundingRect(pts)
        if any(x >= nx and y >= ny and x + w <= nx + nw and y + h <= ny + nh for nx, ny, nw, nh in nob):
            continue
        cv2.fillPoly(masks[i], [pts], 255)
        seen.setdefault(txt, [0, (x, y, w, h)])[0] += 1
    for b in args.box:
        x, y, w, h = map(int, b.split(","))
        masks[i, y:y + h, x:x + w] = 255
print(f"{tid}: frames {i0}-{i1} of {N} ({W}x{H}); text:", seen, flush=True)
if args.audit:
    sys.exit(0)

held = masks.copy()
for i in range(i0, i1):
    for d in range(1, args.hold + 1):
        if i - d >= 0: held[i] |= masks[i - d]
        if i + d < N: held[i] |= masks[i + d]
kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * args.grow + 1, 2 * args.grow + 1))

so = ort.SessionOptions(); so.log_severity_level = 3
lama = ort.InferenceSession(MODEL, so, providers=["CPUExecutionProvider"])
out = frames.copy()
t0 = time.time(); runs = 0
last_src, last_mask, last_out = None, None, None
for i in range(i0, i1):
    m = cv2.dilate(held[i], kern)
    if not m.any():
        continue
    if last_src is not None and np.array_equal(m, last_mask) and \
            np.abs(frames[i].astype(np.int16) - last_src).mean() < 0.6:      # duplicate frame: reuse
        out[i] = np.where(m[..., None] > 0, last_out, frames[i]); continue
    ys, xs = np.nonzero(m)
    bx0, bx1, by0, by1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    side = min(max(int(max(bx1 - bx0, by1 - by0) * 2.2), 200), max(W, H))
    rw, rh = min(side, W), min(side, H)
    x0 = int(np.clip((bx0 + bx1) // 2 - rw // 2, 0, W - rw)); y0 = int(np.clip((by0 + by1) // 2 - rh // 2, 0, H - rh))
    reg, regm = frames[i][y0:y0 + rh, x0:x0 + rw], m[y0:y0 + rh, x0:x0 + rw]
    img = cv2.resize(reg, (512, 512), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    mm = (cv2.resize(regm, (512, 512), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
    res = lama.run(None, {"image": img.transpose(2, 0, 1)[None], "mask": mm[None, None]})[0][0]
    res = cv2.resize(np.clip(res.transpose(1, 2, 0), 0, 255).astype(np.uint8), (rw, rh), interpolation=cv2.INTER_CUBIC)
    a = cv2.GaussianBlur(regm, (0, 0), 2).astype(np.float32)[..., None] / 255
    out[i][y0:y0 + rh, x0:x0 + rw] = (res * a + reg * (1 - a)).astype(np.uint8)
    runs += 1
    last_src, last_mask, last_out = frames[i].astype(np.int16), m, out[i].copy()
print(f"{tid}: {runs} LaMa passes in {time.time() - t0:.0f}s", flush=True)
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", fr,
                      "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", out_path],
                     stdin=subprocess.PIPE)
p.communicate(out.tobytes())
print("->", out_path, flush=True)
