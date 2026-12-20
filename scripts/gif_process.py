"""gif_process.py - turn a picked GIF / stock clip into a slot-exact, high-quality B-roll shot.

  python gif_process.py SRC.mp4 OUT_9x8.mp4 --frames 45 [--start 0.6] [--target 9x8|9x16|WxH]
                        [--crop auto|center|X:Y:W:H] [--xfrac 0.5] [--yfrac 0.5] [--zoom 1.0]
                        [--sharpen 0.7] [--crf 15] [--speed 1.0] [--preview crop.png] [--frames-dir DIR]
  python gif_process.py SRC.mp4 OUT.mp4 --dur 1.50 ...      (frames = round(dur * 30))

What it does (one pass, no audio):
  1. removes black bars (cropdetect), 2. picks a crop of the target aspect centred on the subject
  (auto: where things move + what stands out, with a gentle centre pull; or --xfrac/--yfrac/--crop),
  3. scales with lanczos, sharpens (unsharp), converts to 30 fps, 4. trims to EXACTLY --frames frames
  from --start (holding the last frame if the source is short - it reports how many),
  5. encodes libx264 crf 15 yuv420p. --preview writes the source frames with the crop box drawn
  (check it before you trust 'auto'). --frames-dir also writes the frames as JPGs for an HTML template.
Smoothness (the reel plays at 30 fps, and a choppy GIF reads as lag):
  it measures the source's REAL frame rate (frames that actually change). With --smooth auto (default) a
  source under 22 real fps is motion-interpolated up to 30 fps (mpdecimate + minterpolate, motion-compensated);
  --smooth interp forces it, --smooth off never does it. The finished clip is measured again and the
  report says 'smooth' or warns (real fps < 24, or a frame held 3+ times). Look at an interpolated clip
  before you use it: fast motion can warp; if it does, pick another GIF rather than ship stutter.
Targets: 9x8 = 1080x960 (top half of a 9:16 reel), 9x16 = 1080x1920 (full-screen insert).
"""
import argparse, os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit as rk
import gif_qc

try:
    import cv2
except Exception:
    cv2 = None

SIZES = {"9x8": (1080, 960), "9x16": (1080, 1920), "16x9": (1920, 1080), "1x1": (1080, 1080)}


def blur(a, k):
    if cv2 is not None:
        return cv2.GaussianBlur(a, (0, 0), k)
    return a


def spectral_saliency(img):
    """Spectral-residual saliency (Hou & Zhang 2007) on a small grayscale image."""
    small = img.astype(np.float32)
    if cv2 is not None:
        small = cv2.resize(small, (64, max(8, int(64 * img.shape[0] / img.shape[1]))), interpolation=cv2.INTER_AREA)
    F = np.fft.fft2(small)
    A, P = np.abs(F), np.angle(F)
    L = np.log(A + 1e-6)
    R = L - (cv2.blur(L, (3, 3)) if cv2 is not None else L.mean())
    S = np.abs(np.fft.ifft2(np.exp(R + 1j * P))) ** 2
    S = blur(S.astype(np.float32), 2.5)
    if cv2 is not None:
        S = cv2.resize(S, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    return S


def subject_center(src, start, dur, box):
    """(cx, cy) in source pixels: motion energy + saliency inside box, pulled gently to the centre."""
    info = rk.probe(src)
    W, H = info["width"], info["height"]
    fr = rk.gray_frames(src, n=12, width=320, start=start, dur=max(0.3, dur)).astype(np.float32)
    h, w = fr.shape[1:]
    sx, sy = W / w, H / h
    motion = np.abs(np.diff(fr, axis=0)).mean(axis=0) if len(fr) > 1 else np.zeros((h, w), np.float32)
    motion = blur(motion, 6)
    sal = spectral_saliency(fr.mean(axis=0))
    def norm(a):
        a = a - a.min()
        return a / (a.max() + 1e-6)
    E = 0.65 * norm(motion) + 0.35 * norm(sal)
    bx, by, bw, bh = box
    x0, y0, x1, y1 = int(bx / sx), int(by / sy), int((bx + bw) / sx), int((by + bh) / sy)
    mask = np.zeros_like(E)
    mask[y0:y1, x0:x1] = 1
    yy, xx = np.mgrid[0:h, 0:w]
    cxb, cyb = (x0 + x1) / 2, (y0 + y1) / 2
    prior = np.exp(-(((xx - cxb) / (0.45 * w)) ** 2 + ((yy - cyb) / (0.45 * h)) ** 2))
    Wt = (E ** 2) * prior * mask
    if Wt.sum() < 1e-6:
        return bx + bw / 2, by + bh / 2
    cx = float((Wt * xx).sum() / Wt.sum()) * sx
    cy = float((Wt * yy).sum() / Wt.sum()) * sy
    return cx, cy


def plan_crop(src, start, dur, target_wh, mode="auto", xfrac=None, yfrac=None, zoom=1.0, no_bars=False):
    info = rk.probe(src)
    W, H = info["width"], info["height"]
    TW, TH = target_wh
    ar = TW / TH
    if mode not in ("auto", "center") and re.match(r"^\d+:\d+:\d+:\d+$", mode):
        x, y, w, h = map(int, mode.split(":"))
        return {"x": x, "y": y, "w": w, "h": h, "src_w": W, "src_h": H, "how": "manual"}
    box = (0, 0, W, H)
    if not no_bars:
        lb = gif_qc.letterbox(src, info["duration"] or 3)
        if lb and (lb[0] < W - 8 or lb[1] < H - 8) and lb[0] > W * 0.4 and lb[1] > H * 0.4:
            box = (lb[2], lb[3], lb[0], lb[1])
    bx, by, bw, bh = box
    if bw / bh > ar:
        ch = bh / zoom
        cw = ch * ar
    else:
        cw = bw / zoom
        ch = cw / ar
    cw, ch = int(cw) // 2 * 2, int(ch) // 2 * 2
    if mode == "auto" and (xfrac is None or yfrac is None):
        cx, cy = subject_center(src, start, dur, box)
    else:
        cx, cy = bx + bw / 2, by + bh / 2
    x = cx - cw / 2 if xfrac is None else bx + (bw - cw) * xfrac
    y = cy - ch / 2 if yfrac is None else by + (bh - ch) * yfrac
    x = int(min(max(x, bx), bx + bw - cw)) // 2 * 2
    y = int(min(max(y, by), by + bh - ch)) // 2 * 2
    return {"x": x, "y": y, "w": cw, "h": ch, "src_w": W, "src_h": H, "box": list(box), "how": mode,
            "upscale": round(TW / cw, 2)}


def preview(src, crop, start, dur, out):
    items = []
    box = f"drawbox=x={crop['x']}:y={crop['y']}:w={crop['w']}:h={crop['h']}:color=yellow@0.95:t=4"
    for k, f in enumerate((0.1, 0.5, 0.9)):
        items.append((start + dur * f, f"{start + dur * f:.2f}s"))
    ins, fl = [], []
    for i, (t, lab) in enumerate(items):
        ins += ["-ss", f"{t:.3f}", "-i", src]
        dt = rk.drawtext(lab if i else f"crop {crop['w']}x{crop['h']} @ {crop['x']},{crop['y']}  {lab}", size=16)
        fl.append(f"[{i}:v]trim=end_frame=1,{box},scale=360:-2,setsar=1" + (f",{dt}" if dt else "") + f"[c{i}]")
    fl.append("[c0][c1][c2]hstack=inputs=3[o]")
    rk.run([rk.FFMPEG, "-y", "-v", "error", *ins, "-filter_complex", ";".join(fl), "-map", "[o]", "-frames:v", "1", out])
    return out


def motion_profile(path, start=0.0, dur=None, fps=30, thr=0.35):
    """How smoothly a clip plays at `fps`: resample to fps and count frames that repeat the one before.
    Returns {real_fps, dup_ratio, max_hold, n}; max_hold = longest run of one picture (1 = every frame new)."""
    args = [rk.FFMPEG, "-v", "error"]
    if start:
        args += ["-ss", f"{start:.4f}"]
    args += ["-i", path]
    if dur:
        args += ["-t", f"{dur:.4f}"]
    args += ["-an", "-vf", f"fps={fps},scale=128:128,format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(args, capture_output=True).stdout
    a = np.frombuffer(raw, np.uint8)
    n = len(a) // (128 * 128)
    if n < 3:
        return {"real_fps": float(fps), "dup_ratio": 0.0, "max_hold": 1, "n": n}
    fr = a[: n * 128 * 128].reshape(n, 128, 128).astype(np.float32)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))
    dup = d < thr
    run = best = 1
    for x in dup:
        run = run + 1 if x else 1
        best = max(best, run)
    ratio = float(dup.mean())
    return {"real_fps": round(fps * (1 - ratio), 1), "dup_ratio": round(ratio, 3), "max_hold": int(best), "n": n}


def process(src, out, frames, start=0.0, target="9x8", crop_mode="auto", xfrac=None, yfrac=None, zoom=1.0,
            sharpen=0.7, crf=15, speed=1.0, fps=30, preview_png=None, frames_dir=None, no_bars=False, smooth="auto"):
    TW, TH = SIZES.get(target) or tuple(int(v) for v in target.lower().split("x"))
    info = rk.probe(src)
    dur_needed = frames / fps * speed
    crop = plan_crop(src, start, min(dur_needed, max(0.3, info["duration"] - start)), (TW, TH), crop_mode,
                     xfrac, yfrac, zoom, no_bars)
    if preview_png:
        preview(src, crop, start, min(dur_needed, max(0.3, info["duration"] - start)), preview_png)
    vf = []
    if abs(speed - 1.0) > 1e-3:
        vf.append(f"setpts=(PTS-STARTPTS)/{speed}")
    src_prof = motion_profile(src, start, dur_needed + 0.2, fps)
    src_real = src_prof["real_fps"] * speed if speed < 1 else src_prof["real_fps"]
    interp = smooth == "interp" or (smooth == "auto" and src_real < 22)
    if interp:
        # drop the repeated frames (keeping their timing), then build real in-between frames
        vf += ["mpdecimate", f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"]
    vf += [f"fps={fps}", f"crop={crop['w']}:{crop['h']}:{crop['x']}:{crop['y']}",
           f"scale={TW}:{TH}:flags=lanczos"]
    if sharpen > 0:
        vf.append(f"unsharp=5:5:{sharpen}:5:5:0")
    vf += ["setsar=1", "tpad=stop_mode=clone:stop_duration=30", f"trim=end_frame={frames}", "setpts=PTS-STARTPTS",
           "format=yuv420p"]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    rk.run([rk.FFMPEG, "-y", "-v", "error", "-ss", f"{start:.4f}", "-t", f"{dur_needed + 1.0:.4f}", "-i", src, "-an",
            "-vf", ",".join(vf), "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-r", str(fps),
            "-movflags", "+faststart", out])
    n = rk.count_frames(out)
    avail = max(0.0, (info.get("vduration") or info["duration"]) - start) / max(speed, 1e-6)
    held = max(0, frames - int(avail * fps + 1e-6))
    if frames_dir:
        os.makedirs(frames_dir, exist_ok=True)
        rk.run([rk.FFMPEG, "-y", "-v", "error", "-i", out, "-q:v", "2", os.path.join(frames_dir, "%04d.jpg")])
    prof = motion_profile(out, 0, max(0.1, (frames - held) / fps), fps)
    rep = {"out": out, "frames": n, "wanted": frames, "crop": crop, "held_last_frames": held,
           "source_real_fps": src_prof["real_fps"], "interpolated": interp, "real_fps": prof["real_fps"],
           "max_hold": prof["max_hold"]}
    print(f"wrote {out}: {n}/{frames} frames, crop {crop['w']}x{crop['h']} at {crop['x']},{crop['y']} "
          f"({crop['how']}, x{crop.get('upscale', '?')} upscale)" + (f", held last frame x{held}" if held else ""))
    if n != frames:
        print(f"WARNING: frame count {n} != {frames}")
    tag = " (interpolated from %.0f real fps - check for warping)" % src_prof["real_fps"] if interp else ""
    if prof["real_fps"] >= 24 and prof["max_hold"] <= 2:
        print(f"smooth: {prof['real_fps']} real fps, longest hold {prof['max_hold']} frame(s){tag}")
    else:
        rep["choppy"] = True
        print(f"WARNING: choppy - {prof['real_fps']} real fps, a picture held {prof['max_hold']} frames{tag}. "
              f"Pick a smoother GIF (or a stock clip) for this slot.")
    up = crop.get("upscale") or TW / max(1, crop["w"])
    if up > 2.6:
        rep["soft"] = True
        print(f"WARNING: x{up:.1f} upscale will look soft at {TW}x{TH}. Find a bigger source, or show this clip "
              f"smaller (templates/gif-in-frame.html card or phone mode) instead of full-bleed.")
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--frames", type=int)
    g.add_argument("--dur", type=float)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--target", default="9x8")
    ap.add_argument("--crop", default="auto", help="auto | center | X:Y:W:H (source pixels)")
    ap.add_argument("--xfrac", type=float, help="0 = left edge, 1 = right edge of the usable area")
    ap.add_argument("--yfrac", type=float)
    ap.add_argument("--zoom", type=float, default=1.0, help=">1 crops tighter (costs resolution)")
    ap.add_argument("--sharpen", type=float, default=0.7)
    ap.add_argument("--crf", type=int, default=15)
    ap.add_argument("--speed", type=float, default=1.0, help="0.8 = slower, 1.2 = faster")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--preview")
    ap.add_argument("--frames-dir")
    ap.add_argument("--keep-bars", action="store_true")
    ap.add_argument("--smooth", default="auto", choices=["auto", "interp", "off"],
                    help="auto: interpolate sources under 22 real fps up to 30 fps")
    a = ap.parse_args()
    frames = a.frames if a.frames else rk.F(a.dur, a.fps)
    process(a.src, a.out, frames, a.start, a.target, a.crop, a.xfrac, a.yfrac, a.zoom, a.sharpen, a.crf, a.speed,
            a.fps, a.preview, a.frames_dir, a.keep_bars, a.smooth)


if __name__ == "__main__":
    main()
