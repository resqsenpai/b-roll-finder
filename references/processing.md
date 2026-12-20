# Processing a pick into a slot-exact clip

All outputs: H.264, 30 fps, exactly `round(dur × 30)` frames, no audio, 1080x960 (split) or 1080x1920 (full).

## Real video clips (Instagram, YouTube, library, product media, screen recordings)

```
ffmpeg -ss <start> -i SRC.mp4 -t <dur> -an -vf "framerate=fps=30,crop=<w>:<h>:<x>:<y>,scale=1080:960:flags=lanczos" -c:v libx264 -crf 15 -pix_fmt yuv420p reel/clips/07_9x8.mp4
```

- Pick the stretch where the object is big and clear and the key moment lands on its word; trim black or empty head/tail frames.
- 25 → 30 fps with `framerate=fps=30` (frame blending). Never `minterpolate` on real footage: it smears text and thin shapes.
- Crop on the subject; never stretch, never a blurred fill. A clip of another shape is reframed with a moving crop that keeps the key content in view.
- Crop out player bars, corner logos and any caption band, as long as the subject stays whole.
- Check the clip is long enough: real B-roll must never freeze or hold its last frame mid-shot.
- `gif_process.py` also works on short clips (`--smooth off` keeps the source motion untouched apart from the fps change).

## GIFs and short movie-scene clips: `gif_process.py`

```
python -I <skill>/scripts/gif_process.py SRC.mp4 reel/clips/05_9x8.mp4 --dur 1.60 --start 0.4 --smooth off --preview reel/clips/05_crop.png
python -I <skill>/scripts/gif_process.py SRC.mp4 reel/clips/05_9x16.mp4 --dur 1.60 --target 9x16 --yfrac 0.35 --smooth off
```

One pass: bars removed → crop at the target aspect, centred on the subject (`auto` = motion + saliency, pulled gently to centre) → lanczos + sharpen (`--sharpen 0.7`) → 30 fps → exact frames from `--start` (a short source holds its last frame, and the script says so) → x264 crf 15.

- **Always read the `--preview` image** (3 source frames with the yellow crop box). Steer with `--xfrac` / `--yfrac` (0 = left/top, 1 = right/bottom), `--crop X:Y:W:H`, or `--zoom 1.2`.
- `--start` so the action's peak lands on the key word; `--speed 0.85` slows a fast GIF.
- **`--smooth off` for GIFs** (the user's newest rule: no frame interpolation, GIFs keep their own motion). If a GIF is so choppy it reads as lag, pick another one instead of interpolating.
- `xN upscale will look soft` (N > 2.6): find a bigger source (KLIPY/GIPHY originals, Pexels, Pixabay, Instagram), keep it in split instead of full, or upscale.
- If the user dislikes a GIF, replace it with a different, sharper word-matched one; don't re-crop the same one.

## Erasing text: `detext.py`

Never crop a GIF just to hide its text. Prefer a text-free GIF; replace one whose text *is* the meme ("not stonks", a Subscribe button). Otherwise erase the text:

```
python -I <skill>/scripts/detext.py SRC.mp4 --audit                          # list the text OCR finds
python -I <skill>/scripts/detext.py SRC.mp4 --t0 0.4 --t1 2.0 --out reel/clean/05.mp4
python -I <skill>/scripts/detext.py LONG.mp4 --t0 16.2 --t1 18.2 --cut --out reel/clean/05.mp4   # long clips: decode and write only that stretch
python -I <skill>/scripts/detext.py SRC.mp4 --box 590,20,110,40 --out reel/clean/05.mp4   # a small watermark OCR misses
```

RapidOCR finds the text, LaMa (ONNX, CPU) inpaints it, and only masked pixels change; the frame stays full size. `--t0/--t1` limit the work to the part used. About 3.5 s per frame on the CPU (DirectML fails on LaMa's FFT layer), so run it in the background. `--nobox` ignores scene text you want to keep. If the user says to stop early ("keep the rest as they are"), use what's cleaned. Then process the clean file with `gif_process.py`.

## Upscaling soft shots: `gif_upscale.py`

```
python -I <skill>/scripts/gif_upscale.py reel/clips/07_9x16.mp4 reel/hq/07.mp4 --pre 360x640 --out 1080x1920 --blend reel/clips/07_9x16.mp4
python -I <skill>/scripts/gif_upscale.py reel/clips/07_9x8.mp4 reel/hq/07.mp4 --pre 540x480 --out 1080x960 --blend reel/clips/07_9x8.mp4
```

Real-ESRGAN General x4v3: downscale to `--pre`, 4x, lanczos to `--out`, 20% of the original texture mixed back, light sharpening. 3–5 s per frame on the CPU: run it in the background. Compare one frame before and after and keep it only if cleaner; if it still smears, find a sharper source. **Only GIF and stock shots**: never the user's own clips, never the whole edit.

## Before handing back

- One contact sheet per clip (`ffmpeg -i clip.mp4 -vf "select='not(mod(n\,6))',scale=320:-2,tile=6x2" -frames:v 1 sheet.png`): no text, logo, freeze, black frame or cut-off subject.
- Frame count = `round(dur × 30)`, 30 fps, no audio stream.
- Save the cut and the clean full source to the library (`library.py add`), and add the source to `footage credits.txt`.
