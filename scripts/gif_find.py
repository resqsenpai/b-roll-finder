"""gif_find.py - find word-matched, realistic, high-quality GIF / stock candidates for one B-roll slot.

  python gif_find.py --slot 04b-paying --words "without paying for every response" --dur 1.77 \
      --q "counting money" --q "hands counting cash" --q "rich money flex" [--target 9x8|9x16] \
      [--sources tenor,klipy,giphy,pexels,pixabay] [--top 10] [--out DIR] [--literal]
  python gif_find.py --plan gif_slots.json --out DIR      (batch: [{slot, words, dur, queries, target, literal}])

Sources (all free):
  tenor    tenor.com search pages (no key; the old Tenor API is gone since 2026-06-30). mp4 <= ~640 px.
  klipy    KLIPY API, Tenor-compatible v2   - needs KLIPY_API_KEY  (free key, klipy.com)
  giphy    GIPHY API, original mp4          - needs GIPHY_API_KEY  (free beta key, developers.giphy.com)
  pexels   Pexels stock video, HD/4K        - needs PEXELS_API_KEY (free key, pexels.com/api) - literal shots
  pixabay  Pixabay stock video, HD          - needs PIXABAY_API_KEY (free key, pixabay.com/api/docs)
Keys are read from the environment or from ~/.incomplete-motion/keys.env (KEY=value lines). Missing keys just
skip that source. Polite: one request per query per source, small pause between downloads.

Output (DIR/<slot>/): cand/NN_source_id.mp4, candidates.json, candidates.md (ranked, with QC flags),
overview_N.png (3 frames per candidate, 8 candidates per page) and sheets/NN.png (6 frames each).
Read the overview pages, then the sheets of your top 2-3, then process the pick with gif_process.py.
"""
import argparse, json, math, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit as rk
import gif_qc

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0 Safari/537.36")
TARGETS = {"9x8": 1080 / 960, "9x16": 1080 / 1920, "16x9": 16 / 9, "1x1": 1.0}

CARTOON = ["cartoon", "animated", "animation", "anime", "drawing", "drawn", "illustration", "sticker", "emoji",
           "pixel", "3d", "cgi", "clipart", "clip art", "doodle", "bugs bunny", "looney", "spongebob", "simpsons",
           "family guy", "pokemon", "minecraft", "roblox", "peppa", "mickey", "disney", "pixar", "pepe", "kawaii",
           "chibi", "line art", "vector", "text that says", "the word", "words ", "letters", "logo", "says ``",
           "neon sign", "banner", "screenshot of", "a sign that"]
ANIMAL = ["cat", "kitten", "dog", "puppy", "frog", "monkey", "parrot", "hamster", "bird", "duck", "goat"]
PERSON = ["man", "woman", "person", "people", "guy", "girl", "boy", "kid", "child", "men", "women", "crowd",
          "hand", "hands", "actor", "actress", "player", "couple", "businessman", "lady", "gentleman", "baby",
          "his", "her", "he ", "she ", "face", "smiling", "laughing", "suit", "shirt"]


# ---------------------------------------------------------------- keys & http
def load_keys():
    p = os.path.join(os.path.expanduser("~"), ".incomplete-motion", "keys.env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def http(url, headers=None, timeout=30, binary=False, retries=2):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    h.update(headers or {})
    err = None
    for k in range(retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                data = r.read()
                return data if binary else data.decode("utf-8", "replace")
        except Exception as e:
            err = e
            time.sleep(1.0 + k)
    raise RuntimeError(f"GET failed: {url[:90]}: {err}")


# ---------------------------------------------------------------- sources
def tenor_web(q, limit=50):
    slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
    html = http(f"https://tenor.com/search/{urllib.parse.quote(slug)}-gifs")
    m = re.search(r'<script[^>]*id="store-cache"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    found = []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("media_formats"), dict) and "id" in o:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(data)  # search results sit under "universal"; stickers and stills are dropped below
    out, seen = [], set()
    for r in found:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        flags = r.get("flags") or []
        if "static" in flags or "sticker" in flags:
            continue
        mp4 = r["media_formats"].get("mp4") or r["media_formats"].get("loopedmp4") or {}
        if not mp4.get("url"):
            continue
        w, h = (mp4.get("dims") or [0, 0])[:2]
        out.append({"source": "tenor", "id": str(r["id"]), "url": mp4["url"], "w": w, "h": h,
                    "dur": float(mp4.get("duration") or 0), "size": mp4.get("size") or 0,
                    "desc": r.get("content_description") or "", "title": r.get("long_title") or r.get("h1_title") or "",
                    "tags": r.get("tags") or [], "page": r.get("itemurl") or "", "pop": int(r.get("shares") or 0)})
        if len(out) >= limit:
            break
    return out


def klipy(q, limit=30):
    key = os.environ.get("KLIPY_API_KEY")
    if not key:
        return []
    p = urllib.parse.urlencode({"q": q, "key": key, "limit": limit, "contentfilter": "medium",
                                "media_filter": "mp4,gif,mediumgif"})
    j = json.loads(http(f"https://api.klipy.com/v2/search?{p}"))
    out = []
    for r in j.get("results", []):
        mf = r.get("media_formats") or {}
        mp4 = mf.get("mp4") or mf.get("gif") or mf.get("mediumgif") or {}
        if not mp4.get("url"):
            continue
        w, h = (mp4.get("dims") or [0, 0])[:2]
        out.append({"source": "klipy", "id": str(r.get("id")), "url": mp4["url"], "w": w, "h": h,
                    "dur": float(mp4.get("duration") or 0), "desc": r.get("content_description") or "",
                    "title": r.get("title") or "", "tags": r.get("tags") or [], "page": r.get("itemurl") or "",
                    "pop": 0})
    return out


def giphy(q, limit=30):
    key = os.environ.get("GIPHY_API_KEY")
    if not key:
        return []
    p = urllib.parse.urlencode({"api_key": key, "q": q, "limit": limit, "rating": "pg-13", "lang": "en"})
    j = json.loads(http(f"https://api.giphy.com/v1/gifs/search?{p}"))
    out = []
    for r in j.get("data", []):
        o = (r.get("images") or {}).get("original") or {}
        url = o.get("mp4") or o.get("url")
        if not url:
            continue
        frames = int(o.get("frames") or 0)
        out.append({"source": "giphy", "id": str(r.get("id")), "url": url, "w": int(o.get("width") or 0),
                    "h": int(o.get("height") or 0), "dur": frames / 15.0 if frames else 0,
                    "desc": r.get("alt_text") or "", "title": r.get("title") or "", "tags": [],
                    "page": r.get("url") or "", "pop": 0})
    return out


def pexels(q, limit=15, portrait=False):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    params = {"query": q, "per_page": limit, "size": "medium"}
    if portrait:
        params["orientation"] = "portrait"
    j = json.loads(http("https://api.pexels.com/videos/search?" + urllib.parse.urlencode(params),
                        headers={"Authorization": key}))
    out = []
    for v in j.get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("link") and f.get("width")]
        if not files:
            continue
        # smallest file whose short side is >= 1080, else the largest
        def short(f):
            return min(f["width"], f["height"])
        ok = sorted([f for f in files if short(f) >= 1080], key=lambda f: f["width"] * f["height"])
        f = ok[0] if ok else max(files, key=lambda f: f["width"] * f["height"])
        slug = re.sub(r"[-/]+", " ", re.sub(r"^.*/video/|\d+/?$", "", v.get("url") or "")).strip()
        out.append({"source": "pexels", "id": str(v["id"]), "url": f["link"], "w": f["width"], "h": f["height"],
                    "dur": float(v.get("duration") or 0), "desc": slug, "title": slug, "tags": [],
                    "page": v.get("url") or "", "pop": 0})
    return out


def pixabay(q, limit=15):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    p = urllib.parse.urlencode({"key": key, "q": q, "per_page": max(3, limit), "safesearch": "true"})
    j = json.loads(http(f"https://pixabay.com/api/videos/?{p}"))
    out = []
    for v in j.get("hits", []):
        vids = v.get("videos") or {}
        f = next((vids[k] for k in ("large", "medium", "small") if (vids.get(k) or {}).get("url")), None)
        if not f:
            continue
        out.append({"source": "pixabay", "id": str(v["id"]), "url": f["url"], "w": f.get("width", 0),
                    "h": f.get("height", 0), "dur": float(v.get("duration") or 0), "desc": v.get("tags") or "",
                    "title": v.get("tags") or "", "tags": (v.get("tags") or "").split(", "),
                    "page": v.get("pageURL") or "", "pop": 0})
    return out


SOURCES = {"tenor": tenor_web, "klipy": klipy, "giphy": giphy, "pexels": pexels, "pixabay": pixabay}


# ---------------------------------------------------------------- scoring
def pre_score(c, slot_words, queries, target_ar, need, literal):
    slug = re.sub(r"https?://[^/]+/(view/|video/|gifs/)?|[-_/]+|\d{6,}|\bgif\b", " ", c.get("page") or "")
    text = " ".join([c.get("desc", ""), c.get("title", ""), " ".join(c.get("tags") or []), slug]).lower()
    want = set(rk.content_words(" ".join(queries)))
    have = set(rk.content_words(text))
    match = len(want & have) / max(1, len(want))
    words_hit = len(set(rk.content_words(slot_words)) & have)
    real = 0.0
    if any(k in text for k in CARTOON):
        real -= 2.0
    if any(re.search(rf"\b{re.escape(k.strip())}\b", text) for k in ANIMAL):
        real -= 0.6
    if any(re.search(rf"\b{re.escape(k.strip())}\b", text) for k in PERSON):
        real += 0.8
    if c["source"] in ("pexels", "pixabay"):
        real += 1.0
    w, h = c.get("w") or 0, c.get("h") or 0
    if target_ar >= 1:   # crop width for 9:8 / 1:1 / 16:9 targets
        eff = min(w, h * target_ar)
        res = max(0.0, min(1.0, (eff - 360) / 360))
    else:                # crop height for 9:16 targets
        eff = min(h, w / target_ar)
        res = max(0.0, min(1.0, (eff - 560) / 720))
    d = c.get("dur") or 0
    dscore = 0.5 if d == 0 else (1.0 if d >= need + 0.3 else 0.3 + 0.5 * min(1.0, d / max(need, 0.1)))
    pop = min(1.0, math.log10(1 + c.get("pop", 0)) / 6)
    lit = 0.4 if (literal and c["source"] in ("pexels", "pixabay")) else 0.0
    s = 2.2 * match + 0.4 * words_hit + 1.3 * real + 1.6 * res + 0.5 * dscore + 0.4 * pop + lit
    return round(s, 3), int(eff)


# ---------------------------------------------------------------- sheets
def strip(path, dur, label, out, cell=220):
    items = [{"path": path, "t": dur * f, "label": (label if k == 0 else f"{dur * f:.1f}s")}
             for k, f in enumerate((0.15, 0.5, 0.85))]
    return rk.grid(items, out, cols=3, cell_w=cell, cell_h=cell, pad=2, bg="black", label_size=13)


def overview(strips, out):
    if not strips:
        return
    ins, fl = [], []
    for i, p in enumerate(strips):
        ins += ["-i", p]
    n = len(strips)
    cols = 2
    W0 = 3 * 220 + 4
    H0 = 220
    lay = "|".join(f"{(i % cols) * (W0 + 10)}_{(i // cols) * (H0 + 10)}" for i in range(n))
    if n == 1:
        rk.run([rk.FFMPEG, "-y", "-v", "error", "-i", strips[0], out])
        return
    rk.run([rk.FFMPEG, "-y", "-v", "error", *ins, "-filter_complex",
            "".join(f"[{i}:v]" for i in range(n)) + f"xstack=inputs={n}:layout={lay}:fill=white[o]",
            "-map", "[o]", "-frames:v", "1", out])


# ---------------------------------------------------------------- main flow
def run_slot(slot, words, dur, queries, target, sources, top, outdir, literal=False):
    ar = TARGETS.get(target) or (lambda w, h: float(w) / float(h))(*target.split(":"))
    sd = os.path.join(outdir, slot)
    os.makedirs(os.path.join(sd, "cand"), exist_ok=True)
    os.makedirs(os.path.join(sd, "sheets"), exist_ok=True)
    pool, seen = [], set()
    for q in queries:
        for src in sources:
            fn = SOURCES.get(src)
            if not fn:
                continue
            try:
                res = fn(q, portrait=(ar < 1)) if src == "pexels" else fn(q)
            except Exception as e:
                print(f"  [{src}] '{q}': {str(e)[:120]}")
                continue
            for c in res:
                key = (c["source"], c["id"])
                if key in seen:
                    continue
                seen.add(key)
                c["query"] = q
                pool.append(c)
            time.sleep(0.4)
    if not pool:
        print(f"[{slot}] no results")
        return []
    for c in pool:
        c["pre"], c["eff"] = pre_score(c, words, queries, ar, dur, literal)
    min_eff = 420 if ar >= 1 else 560
    good = [c for c in pool if c["eff"] >= min_eff] or pool
    good.sort(key=lambda c: -c["pre"])
    # keep variety: at most 4 picks from one query in the shortlist
    pick, per_q = [], {}
    for c in good:
        if per_q.get(c["query"], 0) >= max(4, top // 2):
            continue
        pick.append(c)
        per_q[c["query"]] = per_q.get(c["query"], 0) + 1
        if len(pick) >= top:
            break
    print(f"[{slot}] {len(pool)} results, {len(good)} big enough, downloading {len(pick)}")
    strips = []
    for k, c in enumerate(pick, 1):
        fn = os.path.join(sd, "cand", f"{k:02d}_{c['source']}_{c['id'][-10:]}.mp4")
        try:
            if not os.path.exists(fn):
                open(fn, "wb").write(http(c["url"], binary=True, timeout=60))
                time.sleep(0.3)
            c["file"] = fn
            r = gif_qc.qc(fn, need_dur=dur, target_ar=ar)
            c["qc"] = {k2: r[k2] for k2 in r if k2 != "path"}
            c["score"] = round(c["pre"] + r["qc_adjust"], 3)
            lab = f"#{k:02d} {c['source']} {r['w']}x{r['h']} {r['dur']}s {' '.join(r['flags'])[:34]}"
            strips.append(strip(fn, r["dur"] or 1, lab, os.path.join(sd, "sheets", f"strip_{k:02d}.png")))
            rk.sheet(fn, os.path.join(sd, "sheets", f"{k:02d}.png"), n=6, cols=3, cell_w=300,
                     title=f"#{k:02d} {c['source']}")
            c["n"] = k
        except Exception as e:
            print(f"  #{k:02d} failed: {str(e)[:140]}")
    done = [c for c in pick if c.get("file") and c.get("qc")]
    for p in range(0, len(strips), 8):
        overview([s for s in strips[p:p + 8] if s], os.path.join(sd, f"overview_{p // 8 + 1}.png"))
    done.sort(key=lambda c: -c["score"])
    json.dump({"slot": slot, "words": words, "dur": dur, "target": target, "queries": queries,
               "candidates": done}, open(os.path.join(sd, "candidates.json"), "w", encoding="utf-8"), indent=1)
    rows = [f"# {slot}: \"{words}\" ({dur:.2f}s, {target})", "", "queries: " + " | ".join(queries), "",
            "| # | score | source | size | crop | dur | sharp | flags | description | page |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for c in done:
        q = c["qc"]
        rows.append(f"| {c['n']:02d} | {c['score']:.2f} | {c['source']} | {q['w']}x{q['h']} | {q['crop_w']}x{q['crop_h']} "
                    f"| {q['dur']} | {q.get('sharpness')} | {' '.join(q['flags'])} | {(c.get('desc') or c.get('title'))[:70]} "
                    f"| {c.get('page', '')} |")
    open(os.path.join(sd, "candidates.md"), "w", encoding="utf-8").write("\n".join(rows) + "\n")
    print("\n".join(rows[4:]))
    print(f"-> {sd}  (overview_*.png, sheets/NN.png)")
    return done


def main():
    load_keys()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slot")
    ap.add_argument("--words", default="")
    ap.add_argument("--dur", type=float, default=2.0)
    ap.add_argument("--q", action="append", default=[])
    ap.add_argument("--target", default="9x8")
    ap.add_argument("--sources", default="tenor,klipy,giphy,pexels,pixabay")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--out", default="gif_candidates")
    ap.add_argument("--literal", action="store_true", help="prefer stock (Pexels/Pixabay) for literal shots")
    ap.add_argument("--plan")
    a = ap.parse_args()
    sources = [s.strip() for s in a.sources.split(",") if s.strip()]
    have = [s for s in sources if s == "tenor" or os.environ.get(f"{s.upper()}_API_KEY")]
    print("sources:", ", ".join(have), "| no key:", ", ".join(s for s in sources if s not in have) or "-")
    if a.plan:
        for it in json.load(open(a.plan, encoding="utf-8-sig")):
            run_slot(it["slot"], it.get("words", ""), float(it.get("dur", 2.0)), it["queries"],
                     it.get("target", a.target), have, int(it.get("top", a.top)), a.out, bool(it.get("literal")))
    else:
        if not (a.slot and a.q):
            ap.error("give --slot and at least one --q (or --plan)")
        run_slot(a.slot, a.words, a.dur, a.q, a.target, have, a.top, a.out, a.literal)


if __name__ == "__main__":
    main()
