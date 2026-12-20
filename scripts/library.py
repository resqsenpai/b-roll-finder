"""Search and grow the user's own B-roll library before searching online.

  python -I library.py search "graphics card" "gpu"        # ranked matches by file name (any word counts)
  python -I library.py search shocked --probe              # also show size, length and fps (ffprobe)
  python -I library.py list                                # every clip, grouped by its "<what it fits>" part
  python -I library.py add CLIP.mp4 --fits "graphics card" --shows "RTX 5090 unboxing dark setup" \
        --aspect 9x8 --source "ig DRAIBkzDews"               # copy in under the house naming

Library folders (in search order):
  1. D:/1Sillrocket/brolls clips              the main library: memes, reactions, devices, official promos
  2. D:/my_drive_E/Editing stuff/MEME         crude Hindi memes: searched only with --all (use only if the user asks)
Plain-named clips (e.g. "crazy par.mp4") are found by meaning through references/library-tags.json; add a line
there when you learn what one shows.
Extra folders: --dir PATH (repeatable) or B_ROLL_LIBRARY="path1;path2".

House naming for new clips: "<what it fits> - <what it shows> <aspect> <dur>s (<source>).mp4",
e.g. "graphics card - RTX 3080 pulled out of PC 9x8.mp4". Save both the cut used and the clean full source.
"""
import argparse, json, os, re, shutil, subprocess, sys

TAGS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "library-tags.json")


def load_tags():
    try:
        with open(TAGS_FILE, encoding="utf-8") as f:
            return {k.lower(): v for k, v in json.load(f).items() if not k.startswith("_")}
    except (OSError, ValueError):
        return {}

MAIN = ["D:/1Sillrocket/brolls clips"]
EXTRA = ["D:/my_drive_E/Editing stuff/MEME"]
MEDIA = {".mp4", ".mov", ".webm", ".mkv", ".gif", ".m4v"}
STOP = {"the", "a", "an", "of", "and", "on", "in", "to", "with", "for", "it", "is", "mp4", "hd", "clean", "full"}


def folders(args):
    out = list(MAIN)
    env = os.environ.get("B_ROLL_LIBRARY")
    if env:
        out += [p for p in env.split(";") if p.strip()]
    out += args.dir or []
    if getattr(args, "all", False):
        out += EXTRA
    return [f for f in out if os.path.isdir(f)]


def clips(args):
    for root in folders(args):
        for dp, _, fs in os.walk(root):
            for f in fs:
                if os.path.splitext(f)[1].lower() in MEDIA:
                    yield os.path.join(dp, f)


def words(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]


def probe(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,avg_frame_rate:format=duration", "-of", "json", path],
                           capture_output=True, text=True, timeout=20)
        j = json.loads(r.stdout)
        s = j["streams"][0]
        n, d = map(float, s.get("avg_frame_rate", "0/1").split("/"))
        return f'{s["width"]}x{s["height"]} {float(j["format"]["duration"]):.1f}s {n / d if d else 0:.0f}fps'
    except Exception:
        return "?"


def cmd_search(args):
    q = [w for t in args.terms for w in words(t)]
    if not q:
        sys.exit("give at least one search word")
    hits = []
    tags = load_tags()
    for p in clips(args):
        name = os.path.basename(p)
        nw = words(name) + words(tags.get(name.lower(), ""))
        fits = words(name.split(" - ")[0]) if " - " in name else []
        score = 0
        for w in q:
            if w in fits:
                score += 3
            elif w in nw:
                score += 2
            elif any(w in x or x in w or (len(x) > 4 and len(w) > 4 and x[:5] == w[:5]) for x in nw if len(x) > 3 and len(w) > 3):
                score += 1
        if score:
            hits.append((score, p))
    hits.sort(key=lambda h: (-h[0], h[1]))
    if not hits:
        print("no library match: search online next (Instagram -> Pinterest -> YouTube)")
        return
    for s, p in hits[: args.top]:
        extra = f"  [{probe(p)}]" if args.probe else ""
        tag = tags.get(os.path.basename(p).lower())
        print(f"{s:2d}  {p}{extra}" + (f"\n      = {tag}" if tag else ""))


def cmd_list(args):
    groups = {}
    for p in clips(args):
        name = os.path.basename(p)
        key = name.split(" - ")[0].strip() if " - " in name else "(unnamed: " + os.path.dirname(p) + ")"
        groups.setdefault(key, []).append(name)
    for k in sorted(groups, key=str.lower):
        print(f"{k}: {len(groups[k])}")
        if args.files:
            for n in sorted(groups[k]):
                print("    " + n)


def cmd_add(args):
    if not os.path.isfile(args.clip):
        sys.exit(f"not a file: {args.clip}")
    ext = os.path.splitext(args.clip)[1].lower() or ".mp4"
    parts = [args.shows]
    if args.aspect:
        parts.append(args.aspect)
    if args.dur:
        parts.append(f"{args.dur:g}s")
    name = f"{args.fits} - {' '.join(parts)}"
    if args.source:
        name += f" ({args.source})"
    name = re.sub(r'[<>:"/\\|?*]', "-", name).strip() + ext
    dst = os.path.join(args.to or MAIN[0], name)
    if os.path.exists(dst) and not args.force:
        sys.exit(f"already in the library: {dst}")
    shutil.copy2(args.clip, dst)
    print("->", dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("terms", nargs="+")
    s.add_argument("--top", type=int, default=15)
    s.add_argument("--probe", action="store_true")
    l = sub.add_parser("list")
    l.add_argument("--files", action="store_true")
    a = sub.add_parser("add")
    a.add_argument("clip")
    a.add_argument("--fits", required=True, help='the words it fits, e.g. "graphics card"')
    a.add_argument("--shows", required=True, help='what it shows, e.g. "RTX 5090 unboxing dark setup"')
    a.add_argument("--aspect", help="9x8, 9x16, 16x9")
    a.add_argument("--dur", type=float)
    a.add_argument("--source", help='e.g. "ig DRAIBkzDews", "yt XCNLlT2uhEA CC BY", "pinterest"')
    a.add_argument("--to", help="library folder (default: the main one)")
    a.add_argument("--force", action="store_true")
    for p in (s, l):
        p.add_argument("--dir", action="append")
        p.add_argument("--all", action="store_true", help="also search the crude Hindi meme folder")
    args = ap.parse_args()
    {"search": cmd_search, "list": cmd_list, "add": cmd_add}[args.cmd](args)


if __name__ == "__main__":
    main()
