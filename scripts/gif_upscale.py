"""Upscale a GIF or stock shot with Real-ESRGAN General x4v3 (ONNX, CPU, free), 128px tiles with overlap.
   python gif_upscale.py in.mp4 out.mp4 --pre 360x640 --out 1080x1920 [--blend in.mp4] [--vf filters] [--frames N] [--model path]
   9:16 shot: --pre 360x640 --out 1080x1920 | 9:8 shot: --pre 540x480 --out 1080x960
   Model (once): ~/.incomplete-motion/esr/model.onnx from
   https://huggingface.co/tamnvcc/Real-ESRGAN-General-x4v3_float/resolve/main/onnx/model.onnx
   Only for GIF/stock shots - never the user's own clips or the whole edit."""
import argparse, os, subprocess, sys, time
import numpy as np, onnxruntime as ort

MODEL = os.path.join(os.path.expanduser("~"), ".incomplete-motion", "esr", "model.onnx")
T, PAD, S = 128, 10, 4          # tile in, overlap each side, scale
CORE = T - 2 * PAD


def upscale(sess, img):          # img HxWx3 uint8 -> (4H)x(4W)x3 uint8
    h, w, _ = img.shape
    x = img.astype(np.float32) / 255.0
    nh, nw = -(-h // CORE) * CORE, -(-w // CORE) * CORE
    xp = np.pad(x, ((PAD, PAD + nh - h), (PAD, PAD + nw - w), (0, 0)), mode="reflect")
    out = np.zeros((nh * S, nw * S, 3), np.float32)
    for ty in range(0, nh, CORE):
        for tx in range(0, nw, CORE):
            tile = xp[ty:ty + T, tx:tx + T].transpose(2, 0, 1)[None]
            r = sess.run(None, {"image": np.ascontiguousarray(tile)})[0][0].transpose(1, 2, 0)
            out[ty * S:(ty + CORE) * S, tx * S:(tx + CORE) * S] = r[PAD * S:(PAD + CORE) * S, PAD * S:(PAD + CORE) * S]
    return (np.clip(out[:h * S, :w * S], 0, 1) * 255 + 0.5).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--pre", required=True); ap.add_argument("--out-size", "--out", dest="osz", required=True)
    ap.add_argument("--vf", default=""); ap.add_argument("--frames", type=int)
    ap.add_argument("--fps", default="30")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--blend", help="video on the same timeline whose texture is mixed back in (20%%)")
    a = ap.parse_args()
    pw, ph = map(int, a.pre.split("x")); ow, oh = map(int, a.osz.split("x"))
    so = ort.SessionOptions(); so.intra_op_num_threads = os.cpu_count()
    if not os.path.exists(a.model):
        sys.exit(f"model missing: {a.model} - see the download line at the top of this file")
    sess = ort.InferenceSession(a.model, so, providers=["CPUExecutionProvider"])
    vf = (a.vf + "," if a.vf else "") + f"scale={pw}:{ph}:flags=area"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.inp, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    if a.blend:
        fc = ["-i", a.blend, "-filter_complex", f"[0]scale={ow}:{oh}:flags=lanczos,format=yuv444p[e];[1]scale={ow}:{oh}:flags=lanczos,format=yuv444p[o];"
              f"[e][o]blend=all_expr='A*0.8+B*0.2':shortest=1,unsharp=5:5:0.45,format=yuv420p,setsar=1"]
    else:
        fc = ["-vf", f"scale={ow}:{oh}:flags=lanczos,unsharp=5:5:0.45,setsar=1"]
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{pw * S}x{ph * S}", "-r", a.fps, "-i", "-",
                            *fc, "-c:v", "libx264", "-crf", "14", "-preset", "slow",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    n, t0, fs = 0, time.time(), pw * ph * 3
    while True:
        buf = dec.stdout.read(fs)
        if len(buf) < fs or (a.frames and n >= a.frames):
            break
        enc.stdin.write(upscale(sess, np.frombuffer(buf, np.uint8).reshape(ph, pw, 3)).tobytes())
        n += 1
        if n % 10 == 0:
            print(f"  {n} frames, {(time.time() - t0) / n:.2f} s/frame", flush=True)
    dec.stdout.close(); dec.wait()
    enc.stdin.close(); enc.wait()
    print(f"wrote {a.out}: {n} frames in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
