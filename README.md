# B-roll Finder

A Claude Code skill that finds, judges and prepares real B-roll for 9:16 talking-head reels, word by word.

It plans which kind of B-roll each spoken line needs (real logo card, real app screen, device clip, reaction meme, live-action movie scene, or a blank 50-50 slot), searches a local B-roll library first, then the product's own media, then Instagram, Pinterest and YouTube, and uses GIF sources (Tenor, KLIPY, GIPHY, Pexels, Pixabay) only as a last resort. Each pick is cut to its words at 30 fps, checked for watermarks, captions, blur and freezes, cleaned of burned-in text and upscaled when soft. It keeps a credits file and saves new finds back to the library.

Rule of the opening: real B-roll only until the voice says the topic's name ("It's called X"); motion graphics start from that line.

## Install

Clone into your Claude Code skills folder:

```
git clone <this repo URL> ~/.claude/skills/b-roll-finder
```

Then ask Claude for B-roll ("find B-roll for this script", "बी-रोल ढूंढो"). The full instructions are in [SKILL.md](SKILL.md).

## Setup

- ffmpeg, ffprobe and yt-dlp on PATH
- `pip install numpy opencv-python-headless faster-whisper playwright onnxruntime`
- OCR: `pip install --no-deps rapidocr_onnxruntime` then `pip install onnxruntime pyclipper shapely six pyyaml pillow tqdm`
- Upscale model (once): `curl -L --create-dirs -o ~/.incomplete-motion/esr/model.onnx https://huggingface.co/tamnvcc/Real-ESRGAN-General-x4v3_float/resolve/main/onnx/model.onnx`
- Text-erase model: a LaMa ONNX file (`lama.onnx`, from OpenCV Zoo), passed to `detext.py --model` or placed at `~/.incomplete-motion/lama/lama.onnx`
- Optional free API keys in `~/.incomplete-motion/keys.env`: `KLIPY_API_KEY`, `GIPHY_API_KEY`, `PEXELS_API_KEY`, `PIXABAY_API_KEY`

The library folders in `scripts/library.py` (`MAIN`, `EXTRA`) point to the author's own drive. Change them, or set `B_ROLL_LIBRARY="path1;path2"`.

## Layout

```
SKILL.md                      the skill: rules, sources, workflow
references/
  sources-and-search.md       where to search and how to query
  shot-planning.md            words -> shots, layouts, the switch point
  processing.md               cutting, text erase, upscaling, checks
  library-tags.json           what plainly named library clips show
scripts/
  library.py                  search / list / add to the B-roll library
  words.py                    word timings from SRT or audio
  gif_find.py                 GIF and stock candidates, ranked, with sheets
  gif_qc.py                   watermark, caption, blur and fps checks
  gif_process.py              pick -> slot-exact 30 fps clip
  detext.py                   erase text from a clip (OCR + LaMa)
  gif_upscale.py              Real-ESRGAN upscale for soft shots
  reelkit.py                  shared helpers
```

## Credits

See [CREDITS.md](CREDITS.md). Clips found with this skill belong to their owners; check the rights before posting.
