"""reelkit - shared helpers for the Faster Motion scripts (from incomplete-motion).

ffmpeg/ffprobe wrappers, frame math, SRT parsing, edit.json loading, frame grabs and
labelled contact sheets. Standard library + numpy (cv2 optional elsewhere).
"""
import json, math, os, re, shutil, subprocess, sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
FPS = 30

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# ---------------------------------------------------------------- process helpers
def run(cmd, capture=False, check=True):
    """Run a command list; raise with the tail of stderr on failure."""
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        short = " ".join(str(c) for c in cmd)
        raise RuntimeError(f"command failed ({r.returncode}): {short[:600]}\n{r.stderr[-2000:]}")
    return r.stdout if capture else r


def F(t, fps=FPS):
    """Seconds -> frame index (the same rounding every script uses)."""
    return int(round(float(t) * fps))


def lufs(path, start=0.0, dur=None):
    """Integrated loudness (EBU R128, LUFS) of a file's audio, or None. dur limits the measured part."""
    cmd = [FFMPEG, "-v", "info"] + (["-ss", f"{start:.3f}"] if start else []) + \
          (["-t", f"{dur:.3f}"] if dur else []) + ["-i", path, "-vn", "-af", "ebur128", "-f", "null", "-"]
    err = run(cmd, check=False).stderr
    m = re.findall(r"I:\s+(-?[0-9.]+) LUFS", err)
    return float(m[-1]) if m else None


# ---------------------------------------------------------------- probing
def probe(path):
    out = run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], capture=True)
    j = json.loads(out)
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), None)
    info = {"path": path, "duration": float(j.get("format", {}).get("duration") or 0), "has_audio": a is not None}
    if v:
        def rate(key):
            try:
                n, d = (v.get(key) or "0/1").split("/")
                return float(n) / float(d) if float(d) else 0.0
            except Exception:
                return 0.0
        fps = rate("avg_frame_rate")
        if not (0 < fps <= 240):
            fps = rate("r_frame_rate")
        w, h = int(v.get("width") or 0), int(v.get("height") or 0)
        rot = 0
        try:
            rot = int(float((v.get("tags") or {}).get("rotate", 0)))
        except Exception:
            pass
        for sd in v.get("side_data_list") or []:
            if "rotation" in sd:
                try:
                    rot = int(float(sd["rotation"]))
                except Exception:
                    pass
        if abs(rot) % 180 == 90:
            w, h = h, w
        info.update(width=w, height=h, fps=fps, nb_frames=int(v.get("nb_frames") or 0), vcodec=v.get("codec_name"))
        if v.get("duration"):
            info["vduration"] = float(v["duration"])
        if not info["duration"] and info.get("vduration"):
            info["duration"] = info["vduration"]
    return info


def count_frames(path):
    out = run([FFPROBE, "-v", "error", "-count_frames", "-select_streams", "v:0",
               "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", path], capture=True)
    try:
        return int(out.strip().split(",")[0])
    except Exception:
        return -1


# ---------------------------------------------------------------- text / SRT
def parse_srt(path):
    """-> list of (start, end, text)."""
    txt = open(path, encoding="utf-8-sig", errors="replace").read().replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in re.split(r"\n\s*\n", txt.strip()):
        lines = [l for l in block.split("\n") if l.strip()]
        ti = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ti is None:
            continue
        m = re.match(r"\s*(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lines[ti])
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / (10 ** len(m.group(4)))
        e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / (10 ** len(m.group(8)))
        text = re.sub(r"<[^>]+>|\{[^}]+\}", "", " ".join(lines[ti + 1:])).strip()
        text = JUNK.sub("", text).strip()
        if text:
            cues.append((s, e, text))
    return cues


# transcription-service banners that sometimes sit in the first cue
JUNK = re.compile(r"\(?\s*transcribed by [^.)]*\.?\s*(go unlimited to remove this message\.?)?\s*\)?|"
                  r"\(?\s*go unlimited to remove this message\.?\s*\)?|subtitles by [^\n]*amara\.org[^\n]*",
                  re.I)


def words_from_cues(cues):
    """One word per cue stays exact; multi-word cues are split in proportion to letters (marked approx)."""
    words = []
    for s, e, text in cues:
        toks = text.split()
        if len(toks) == 1:
            words.append({"start": round(s, 3), "end": round(e, 3), "word": toks[0]})
            continue
        total = sum(max(1, len(t)) for t in toks)
        t = s
        for tok in toks:
            d = (e - s) * max(1, len(tok)) / total
            words.append({"start": round(t, 3), "end": round(t + d, 3), "word": tok, "approx": True})
            t += d
    for i, w in enumerate(words):
        w["i"] = i
    return words


STOP = set("""a an the of to in on for and or but is are was were be been being it its it's this that these those
with at by from as your you you're i i'm me my we our us they them their he she his her him so very just not no
do does did can could will would should shall may might must have has had into over than then there here what
which who whom whose when where why how all any some each every one two also too only even more most such own
same both few many much get got gets let lets make makes made like up down out off about again once""".split())


def content_words(text):
    toks = re.findall(r"[a-z0-9']+", text.lower())
    return [t.strip("'") for t in toks if t.strip("'") and t.strip("'") not in STOP]


# ---------------------------------------------------------------- ffmpeg filter escaping
def find_font():
    for p in ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arial.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(p):
            return p
    return None


def ff_path(p):
    """Escape a path for use inside a filter argument (fontfile=, subtitles=)."""
    p = os.path.abspath(p).replace("\\", "/")
    return p.replace(":", "\\:").replace("'", "\\'")


def ff_text(s):
    s = str(s).replace("\\", "/").replace("'", "\u2019").replace(":", "\\:").replace("%", "\\%")
    return s.replace(",", "\\,").replace(";", "\\;").replace("[", "(").replace("]", ")")


_TXT_DIR = None


def drawtext(text, x="6", y="6", size=18, color="white", box="black@0.65"):
    """drawtext reading its text from a file with expansion off, so any character is safe."""
    global _TXT_DIR
    import tempfile, hashlib
    font = find_font()
    if not font:
        return None
    if _TXT_DIR is None:
        _TXT_DIR = tempfile.mkdtemp(prefix="reelkit_txt_")
    fn = os.path.join(_TXT_DIR, hashlib.md5(str(text).encode("utf-8")).hexdigest()[:16] + ".txt")
    with open(fn, "w", encoding="utf-8") as fh:
        fh.write(str(text))
    return (f"drawtext=fontfile='{ff_path(font)}':textfile='{ff_path(fn)}':expansion=none:x={x}:y={y}:"
            f"fontsize={size}:fontcolor={color}:box=1:boxcolor={box}:boxborderw=5")


# ---------------------------------------------------------------- frames & sheets
def gray_frames(path, n=12, width=320, start=0.0, dur=None):
    """n evenly spaced grayscale frames (numpy uint8, shape n x h x w)."""
    import numpy as np
    info = probe(path)
    W, H = info.get("width", 0), info.get("height", 0)
    if not W:
        raise RuntimeError(f"no video stream in {path}")
    total = info["duration"] or (info.get("nb_frames", 0) / (info.get("fps") or 25))
    d = dur if dur else max(0.05, total - start)
    w = int(width) // 2 * 2
    h = max(2, int(round(H * w / W / 2)) * 2)
    rate = n / max(d, 0.05)
    cmd = [FFMPEG, "-v", "error", "-ss", f"{start:.4f}", "-t", f"{d:.4f}", "-i", path,
           "-vf", f"fps={rate:.6f},scale={w}:{h}:flags=area,format=gray", "-frames:v", str(n),
           "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    k = len(raw) // (w * h)
    if k == 0:  # fall back to the first frame
        cmd = [FFMPEG, "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area,format=gray",
               "-frames:v", "1", "-f", "rawvideo", "-"]
        raw = subprocess.run(cmd, capture_output=True).stdout
        k = len(raw) // (w * h)
    return np.frombuffer(raw[: k * w * h], dtype=np.uint8).reshape(k, h, w)


def grid(items, out, cols=4, cell_w=270, cell_h=None, pad=6, bg="white", label_size=None):
    """items: list of dicts {path, t | f (exact frame index, at fps=item.get('fps', 30)), label}.
    One frame per item, labelled, tiled with xstack. Use f for exact frames (a cut's last/first frame):
    a time on a frame boundary rounds up and can land on the next frame."""
    if not items:
        return None
    ins, fl, labs = [], [], []
    if cell_h is None:
        p0 = probe(items[0]["path"])
        cell_h = int(round(cell_w * p0["height"] / max(1, p0["width"]) / 2)) * 2
    ls = label_size or max(12, cell_w // 15)
    for i, it in enumerate(items):
        # -ss keeps the first frame whose pts >= t, so seek half a frame early to get frame f exactly
        t = (it["f"] - 0.5) / it.get("fps", FPS) if "f" in it else float(it.get("t", 0))
        ins += ["-ss", f"{max(0.0, t):.4f}", "-i", it["path"]]
        f = (f"[{i}:v]trim=end_frame=1,scale={cell_w}:{cell_h}:force_original_aspect_ratio=decrease,"
             f"pad={cell_w}:{cell_h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")
        if it.get("label"):
            dt = drawtext(it["label"], size=ls)
            if dt:
                f += "," + dt
        fl.append(f + f"[c{i}]")
        labs.append(f"[c{i}]")
    n = len(items)
    if n == 1:
        fl.append("[c0]copy[o]")
    else:
        rows = math.ceil(n / cols)
        lay = "|".join(f"{(i % cols) * (cell_w + pad)}_{(i // cols) * (cell_h + pad)}" for i in range(n))
        fl.append("".join(labs) + f"xstack=inputs={n}:layout={lay}:fill={bg}[o]")
    run([FFMPEG, "-y", "-v", "error", *ins, "-filter_complex", ";".join(fl), "-map", "[o]", "-frames:v", "1", out])
    return out


def sheet(path, out, n=6, cols=3, cell_w=300, start=0.0, dur=None, title=None):
    """n evenly spaced frames of one clip, each labelled with its time; optional title on the first."""
    info = probe(path)
    total = info["duration"] or 1.0
    d = dur if dur else max(0.05, total - start)
    times = [start + d * (k + 0.5) / n for k in range(n)]
    items = []
    for k, t in enumerate(times):
        lab = f"{t:.2f}s" if (k or not title) else f"{title}  {t:.2f}s"
        items.append({"path": path, "t": t, "label": lab})
    return grid(items, out, cols=cols, cell_w=cell_w)


# ---------------------------------------------------------------- edit.json
def load_edit(path):
    """Load and validate an edit.json (see templates/edit.example.json)."""
    E = json.load(open(path, encoding="utf-8-sig"))
    base = E.get("project") or os.path.dirname(os.path.abspath(path))
    fps = int(E.get("fps", FPS))

    def res(p):
        if not p:
            return None
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(base, p))

    E["_base"], E["fps"] = base, fps
    for k in ("vo", "aroll", "top", "final", "small", "words"):
        if E.get(k):
            E[k] = res(E[k])
    for k in ("vo", "aroll"):
        if E.get(k) and not os.path.exists(E[k]):
            raise SystemExit(f"edit.json: '{k}' file not found: {E[k]}")
    dur = E.get("duration")
    if dur in (None, "auto"):
        if not E.get("vo"):
            raise SystemExit("edit.json: duration is 'auto' but no vo is given")
        dur = probe(E["vo"])["duration"]
    E["duration"] = float(dur)
    segs = sorted(E["segments"], key=lambda s: float(s["t0"]))
    problems = []
    for i, s in enumerate(segs):
        if s.get("t1") == "end":
            s["t1"] = E["duration"]
        s["t0"], s["t1"] = float(s["t0"]), float(s["t1"])
        s.setdefault("layout", "split")
        s["f0"], s["f1"] = F(s["t0"], fps), F(s["t1"], fps)
        s["n"] = s["f1"] - s["f0"]
        for k in ("clip", "full"):
            if s.get(k):
                s[k] = res(s[k])
        if s["n"] < 1:
            problems.append(f"segment {i} ({s['t0']}-{s['t1']}) is shorter than one frame")
        if i and abs(segs[i - 1]["t1"] - s["t0"]) > 1e-6:
            problems.append(f"gap/overlap between segment {i-1} (ends {segs[i-1]['t1']}) and {i} (starts {s['t0']})")
        if s.get("kind") == "gap":
            if s.get("clip") or s.get("full"):
                problems.append(f"segment {i} is a gap but has a file (a gap stays black for the user's own clip)")
        elif s["layout"] == "split" and not s.get("clip"):
            problems.append(f"segment {i} is split but has no clip")
        elif s["layout"] == "full" and not (s.get("full") or s.get("clip")):
            problems.append(f"segment {i} is full but has no full/clip file")
        for k in ("clip", "full"):
            if s.get(k) and not os.path.exists(s[k]):
                problems.append(f"segment {i}: missing file {s[k]}")
    M = E.get("music") or {}
    if M.get("path"):
        M["path"] = res(M["path"])
        if not os.path.exists(M["path"]):
            problems.append(f"music file not found: {M['path']} (remove the music block for voice only)")
    if segs and abs(segs[0]["t0"]) > 1e-6:
        problems.append(f"first segment starts at {segs[0]['t0']}, not 0")
    if segs and abs(segs[-1]["t1"] - E["duration"]) > 0.5 / fps:
        problems.append(f"last segment ends at {segs[-1]['t1']} but duration is {E['duration']}")
    E["segments"] = segs
    E["_problems"] = problems
    E["_F"] = lambda t: F(t, fps)
    return E


def ranges_expr(ranges):
    """[(f0, f1_exclusive), ...] -> ffmpeg enable expression on frame index n."""
    parts = [f"between(n,{a},{b - 1})" for a, b in ranges if b > a]
    return "+".join(parts) if parts else "0"
