"""gif_qc.py - automatic quality checks for GIF / stock candidates (a pre-filter: your eyes decide).

  python gif_qc.py clip1.mp4 [clip2.mp4 ...] [--json out.json]

Per clip: real size and length, letterbox bars (and the crop that removes them), sharpness,
effective frame rate (duplicate frames removed), cuts inside the clip, and overlay suspicion:
  logo?      static high-contrast detail in a corner while the picture moves (channel bug, watermark)
  text-band? static detail in a top/bottom band (burned-in caption / meme text)
  watermark-text / caption-text / scene-text
             OCR hits (free 'rapidocr_onnxruntime' package), classed by position: small text in a corner,
             wide text in the top/bottom band, or text inside the scene (a sign: usually fine)
  static     the picture barely moves (a still image posing as a GIF)
  blurry / low-fps / low-res
Returns a score adjustment used by gif_find.py. Thresholds are tuned on Tenor mp4 renditions.
"""
import json, os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit as rk

try:
    import cv2
except Exception:  # cv2 is optional
    cv2 = None

_OCR = None


def _ocr():
    global _OCR
    if _OCR is None:
        _OCR = False
        for mod in ("rapidocr_onnxruntime", "rapidocr"):
            try:
                m = __import__(mod, fromlist=["RapidOCR"])
                _OCR = m.RapidOCR()
                break
            except Exception:
                continue
    return _OCR or None


def letterbox(path, dur):
    """Crop (w, h, x, y) that removes black bars, or None."""
    out = subprocess.run([rk.FFMPEG, "-v", "info", "-t", f"{min(dur, 6):.2f}", "-i", path, "-vf",
                          "cropdetect=limit=0.09:round=2:reset=0", "-an", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", out)
    if not m:
        return None
    w, h, x, y = map(int, m[-1])
    return (w, h, x, y)


def edges(f):
    if cv2 is not None:
        return cv2.Canny(f, 60, 160) > 0
    g = f.astype(np.float32)
    gx = np.abs(np.diff(g, axis=1, prepend=g[:, :1]))
    gy = np.abs(np.diff(g, axis=0, prepend=g[:1, :]))
    return (gx + gy) > 70


def overlay_check(frames):
    """Static detail in corners / top-bottom bands vs. the moving centre of the picture."""
    k, h, w = frames.shape
    std = frames.astype(np.float32).std(axis=0)
    motion = float(np.percentile(std, 90))  # the moving part of the frame (a face can be small)
    pers = np.mean([edges(f) for f in frames], axis=0)
    static_edge = (pers >= 0.8) & (std < 8)
    def dens(y0, y1, x0, x1):
        return float(static_edge[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].mean())
    centre = dens(0.3, 0.7, 0.3, 0.7)
    corners = {"top-left": dens(0, .22, 0, .3), "top-right": dens(0, .22, .7, 1),
               "bottom-left": dens(.78, 1, 0, .3), "bottom-right": dens(.78, 1, .7, 1)}
    bands = {"top": dens(0, .2, .1, .9), "bottom": dens(.8, 1, .1, .9)}
    flags = []
    if motion < 4.0:
        flags.append("static")
    else:
        cname, cval = max(corners.items(), key=lambda kv: kv[1])
        if cval >= 0.012 and cval >= 4 * (centre + 0.002):
            flags.append(f"logo?({cname})")
        bname, bval = max(bands.items(), key=lambda kv: kv[1])
        if bval >= 0.02 and bval >= 3 * (centre + 0.002):
            flags.append(f"text-band?({bname})")
    return {"motion": round(motion, 2), "centre_static": round(centre, 4),
            "corner_static": {k2: round(v, 4) for k2, v in corners.items()},
            "band_static": {k2: round(v, 4) for k2, v in bands.items()}}, flags


def sharpness(frames):
    vals = []
    for f in frames:
        g = f.astype(np.float32)
        if cv2 is not None:
            vals.append(float(cv2.Laplacian(g, cv2.CV_32F).var()))
        else:
            lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
            vals.append(float(lap.var()))
    return float(np.median(vals)) if vals else 0.0


def unique_fps(path, dur):
    out = subprocess.run([rk.FFMPEG, "-v", "error", "-i", path, "-an", "-vf", "mpdecimate", "-f", "framemd5", "-"],
                         capture_output=True, text=True, errors="replace").stdout
    n = sum(1 for line in out.splitlines() if line and not line.startswith("#"))
    return n / dur if dur > 0 else 0.0


def internal_cuts(path, thr=0.33):
    out = subprocess.run([rk.FFMPEG, "-v", "error", "-i", path, "-an", "-vf",
                          f"select='gt(scene,{thr})',metadata=print:file=-", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stdout
    return [round(float(t), 2) for t in re.findall(r"pts_time:([0-9.]+)", out)]


def ocr_text(path, dur):
    eng = _ocr()
    if not eng:
        return None
    # each hit is classed by where it sits: watermark = small, in a corner; caption = wide, in the
    # top/bottom band; scene = anywhere else (a sign, a screen inside the shot - usually fine)
    if cv2 is None:
        return None
    hits = {}
    for t in (dur * 0.2, dur * 0.5, dur * 0.8):
        raw = subprocess.run([rk.FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                              "-vf", "scale=640:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                             capture_output=True).stdout
        if not raw:
            continue
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        H, W = img.shape[:2]
        try:
            res = eng(img)
            res = res[0] if isinstance(res, tuple) else res
        except Exception:
            continue
        for item in res or []:
            box, txt, conf = item[0], str(item[1]).strip(), float(item[2])
            if conf < 0.6 or len(txt) < 2:
                continue
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            cx, cy = (min(xs) + max(xs)) / 2 / W, (min(ys) + max(ys)) / 2 / H
            bw = (max(xs) - min(xs)) / W
            edge_y = cy < 0.22 or cy > 0.78
            if edge_y and (cx < 0.3 or cx > 0.7) and bw < 0.3:
                kind = "watermark"
            elif edge_y and bw >= 0.3:
                kind = "caption"
            else:
                kind = "scene"
            hits.setdefault(kind, set()).add(txt)
    return {k: sorted(v)[:4] for k, v in hits.items()}


def qc(path, need_dur=0.0, target_ar=1080 / 960):
    info = rk.probe(path)
    dur = info.get("vduration") or info["duration"] or 0.0
    W, H = info.get("width", 0), info.get("height", 0)
    r = {"path": path, "w": W, "h": H, "dur": round(dur, 2), "fps": round(info.get("fps", 0), 2)}
    box = letterbox(path, dur) if dur else None
    if box and (box[0] < W - 8 or box[1] < H - 8):
        r["letterbox_crop"] = list(box)
        bw, bh = box[0], box[1]
    else:
        bw, bh = W, H
    # usable crop for the target aspect (after removing bars)
    cw = min(bw, bh * target_ar)
    r["crop_w"], r["crop_h"] = int(cw), int(cw / target_ar)
    frames = rk.gray_frames(path, n=12, width=320, start=0, dur=dur) if dur else np.zeros((0, 2, 2), np.uint8)
    flags = []
    if len(frames) >= 4:
        ov, f2 = overlay_check(frames)
        r["overlay"] = ov
        flags += f2
        sf = rk.gray_frames(path, n=6, width=480, start=0, dur=dur)
        r["sharpness"] = round(sharpness(sf), 1)
        if r["sharpness"] < 60:
            flags.append("blurry")
    r["unique_fps"] = round(unique_fps(path, dur), 1) if dur else 0
    # smoothness: the reel plays at 30 fps, so a source under ~20 real frames a second stutters on screen.
    # (mpdecimate can under-count very calm footage; gif_process.py measures the final clip too.)
    if r["unique_fps"] and r["unique_fps"] < 12:
        flags.append("low-fps")
    elif r["unique_fps"] and r["unique_fps"] < 20:
        flags.append("choppy")
    r["cuts"] = internal_cuts(path) if dur else []
    txt = ocr_text(path, dur) if dur else None
    if txt:
        r["ocr"] = txt
        for kind in ("watermark", "caption", "scene"):
            if txt.get(kind):
                flags.append(f"{kind}-text")
    elif txt is None:
        r["ocr"] = "off (python -m pip install rapidocr_onnxruntime)"
    if r["crop_w"] < 420:
        flags.append("low-res")
    if need_dur and dur + 1e-3 < need_dur:
        flags.append(f"short({dur:.1f}<{need_dur:.1f}s)")
    r["flags"] = flags
    pen = {"watermark-text": 3.0, "caption-text": 1.8, "scene-text": 0.4, "static": 3.0, "blurry": 1.0,
           "low-res": 1.0, "low-fps": 2.5, "choppy": 1.5}
    adj = 0.0
    for f in flags:
        adj -= pen.get(f, 2.0 if f.startswith("logo?") else 1.2 if f.startswith("text-band?") else 0.4)
    r["qc_adjust"] = adj
    return r


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--json")
    ap.add_argument("--target", default="9x8", help="9x8 | 9x16 | W:H")
    a = ap.parse_args()
    ar = {"9x8": 1080 / 960, "9x16": 1080 / 1920}.get(a.target)
    if ar is None:
        w, h = a.target.split(":")
        ar = float(w) / float(h)
    res = []
    for c in a.clips:
        r = qc(c, target_ar=ar)
        res.append(r)
        print(f"{os.path.basename(c)}: {r['w']}x{r['h']} {r['dur']}s crop {r['crop_w']}x{r['crop_h']} "
              f"sharp {r.get('sharpness')} ufps {r['unique_fps']} cuts {r['cuts']} flags {r['flags']}")
    if a.json:
        json.dump(res, open(a.json, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
