"""words.py - word timings and a packed, plannable transcript for a reel.

  python words.py --srt "VO.srt"            [--out DIR] [--fps 30]
  python words.py --audio "VO.mp3"          [--model small] [--lang en]   (local faster-whisper, free)

Writes into --out (default: the input's folder):
  words.json   one entry per word: {i, start, end, word}
  phrases.md   one line per phrase: [start-end] frames, duration, text, plus a "GIF split" hint that
               cuts any phrase longer than 2.0 s at word boundaries into 1.0-2.0 s pieces.
Phrases break after . ! ? always, after , ; : once the phrase has 3+ words, on gaps >= 0.25 s,
and at 14 words.
"""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit as rk


def transcribe(audio, model="small", lang=None):
    import numpy as np
    from faster_whisper import WhisperModel
    raw = subprocess.run([rk.FFMPEG, "-v", "error", "-i", audio, "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True).stdout
    arr = np.frombuffer(raw, dtype=np.float32)  # decoded by ffmpeg: avoids PyAV version issues
    m = None
    for dev, ct in (("cuda", "float16"), ("cpu", "int8")):
        try:
            m = WhisperModel(model, device=dev, compute_type=ct)
            segs, info = m.transcribe(arr, word_timestamps=True, language=lang)
            segs = list(segs)
            break
        except Exception as e:  # no CUDA, missing cuDNN, ...
            print(f"[{dev}] {str(e).splitlines()[0][:120]}")
            m = None
    if m is None:
        raise SystemExit("faster-whisper could not run (try --model small or base)")
    words = []
    for s in segs:
        for w in s.words or []:
            t = w.word.strip()
            if t:
                words.append({"start": round(w.start, 3), "end": round(w.end, 3), "word": t})
    for i, w in enumerate(words):
        w["i"] = i
    return words


def phrases(words, gap=0.25, maxw=14):
    out, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        end_p = re.search(r"[.!?]['\")\]]*$", w["word"]) is not None
        soft = re.search(r"[,;:—-]['\")\]]*$", w["word"]) is not None and len(cur) >= 3
        big_gap = nxt is not None and nxt["start"] - w["end"] >= gap
        if end_p or soft or big_gap or len(cur) >= maxw or nxt is None:
            out.append(cur)
            cur = []
    return out


def gif_splits(ph, maxd=2.0):
    """Split a phrase into the fewest pieces of <= maxd s at word boundaries, as even as possible."""
    import itertools, math
    n = len(ph)
    dur = ph[-1]["end"] - ph[0]["start"]
    k0 = max(1, math.ceil(dur / maxd - 1e-9))
    for k in range(k0, n + 1):
        best = None
        for cuts in itertools.combinations(range(1, n), k - 1):
            idx = (0,) + cuts + (n,)
            pcs = [ph[idx[j]:idx[j + 1]] for j in range(k)]
            lens = [p[-1]["end"] - p[0]["start"] for p in pcs]
            if max(lens) > maxd + 1e-9 and k < n:
                continue
            score = max(lens) - min(lens)
            if best is None or score < best[0]:
                best = (score, pcs)
        if best:
            return best[1]
    return [ph]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--srt")
    g.add_argument("--audio")
    ap.add_argument("--out")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--model", default="small")
    ap.add_argument("--lang")
    a = ap.parse_args()
    src = a.srt or a.audio
    out = a.out or os.path.dirname(os.path.abspath(src))
    os.makedirs(out, exist_ok=True)
    words = rk.words_from_cues(rk.parse_srt(a.srt)) if a.srt else transcribe(a.audio, a.model, a.lang)
    json.dump(words, open(os.path.join(out, "words.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    F = lambda t: rk.F(t, a.fps)
    lines = [f"# Packed transcript ({len(words)} words, {words[-1]['end']:.2f}s)" if words else "# (no words)", "",
             "Times are VO seconds; f = frame at %d fps. 'GIF split' = <=2 s pieces at word boundaries." % a.fps, ""]
    for k, ph in enumerate(phrases(words), 1):
        s, e = ph[0]["start"], ph[-1]["end"]
        text = " ".join(w["word"] for w in ph)
        lines.append(f"P{k:02d} [{s:6.2f}-{e:6.2f}] f{F(s)}-f{F(e)} ({e - s:4.2f}s) w{ph[0]['i']}-{ph[-1]['i']}  {text}")
        if e - s > 2.0:
            for j, pc in enumerate(gif_splits(ph)):
                ps, pe = pc[0]["start"], pc[-1]["end"]
                lines.append(f"      GIF split {chr(97 + j)}: [{ps:6.2f}-{pe:6.2f}] ({pe - ps:4.2f}s)  "
                             + " ".join(w["word"] for w in pc))
    open(os.path.join(out, "phrases.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {os.path.join(out, 'words.json')} and phrases.md")


if __name__ == "__main__":
    main()
