# Sources and search

Order: **library → the product's own media → Instagram → Pinterest → YouTube → GIF finder (reactions only)**. Stop at the first source that gives a clean, sharp, word-matched pick. One best pick per line.

## 1. The user's library

`python -I <skill>/scripts/library.py search <words…> [--probe]`. File names start with what the clip fits (`graphics card - …`, `former mckinsey consultant - …`, `no internet - …`), so search with the line's key noun or feeling. Files with plain names (`crazy par.mp4`, `here insae.mp4`, `ball fall.mp4`) are reaction memes: `library.py list --files` shows them all. Look at a sheet before using one. Skip any with a channel watermark (e.g. `smaller .mp4` has a "nick" logo). These are the user's own clips: convert to 30 fps and crop to the slot, never re-grade.

Full movies in the library (A Hard Day, Black Box, The Avengers, Weathering With You, Ehrengard) are sources to cut scenes from.

## 2. The product's own media (tool and repo videos)

- GitHub README images, GIFs and demo videos; docs screenshots; releases.
- The Hugging Face model page or Space; the official site; the official promo or launch video (its own YouTube/Instagram).
- **Screen recordings** with Playwright of the real site, repo page or demo: scrolling, typing a prompt, clicking. Crop out player bars and blank frames; fill 9:8; add a slow push-in so it never holds still.
- If the VO names a feature whose sample exists at the source, show that sample.
- For a logo card, use the real logo file (README header, brand assets; check an SVG holds only paths). Never draw one from memory.
- For a named brand's logged-in UI, rebuild it in HTML with mainstream content the user names and real covers from public pages (e.g. open.spotify.com search pages, element screenshots). Never copy the user's own account screen.

## 3. Instagram (premium creator and brand clips)

- Keyword search: `https://www.instagram.com/explore/search/keyword/?q=<query>`. Mobile-style results work best.
- Sign-in: first check the built-in browser pane (a profile link in the sidebar means signed in). If not, use **Claude in Chrome** if its tools are there and Chrome is signed in. Only if neither works, ask the user once to sign in themselves in the pane, or to import cookies for **instagram.com only** from the pane's Browser settings menu. Never ask for, store or type a password; never sign out or clear cookies.
- Download public reels with `yt-dlp` (no login needed): `yt-dlp -f "bv*[height<=1920]+ba/b" -o "reel/dl/<slot>/%(id)s.%(ext)s" <reel url>`.
- Reject reels with burned captions or watermarks, unless a clean stretch (no text) covers the slot; then cut only that stretch.
- Query in English, verb + object: "rtx 5090 unboxing", "iphone dynamic island close up", "macbook aesthetic desk".

## 4. Pinterest, then YouTube

- **Pinterest** only if Instagram has nothing good. Never log in for the user. `yt-dlp` handles most pin videos; `pin.it` short links resolve to the pin.
- **YouTube** last: official brand channels, movie-clip channels (for scenes), CC BY clips (record the licence). `yt-dlp -f "bv*[height<=1080]" --no-playlist`, then cut.

## 5. Movie scenes and GIFs (feelings, reactions, metaphors)

The user wants **real movie scenes** (short live-action film clips at full frame rate) over GIFs, because GIFs stutter. Live action only: no cartoon, anime, sports, news, YouTuber, vlog, stock or meme-of-a-real-person footage. Put movie words in every query (`movie scene`, `film`, a title or actor).

GIF finder, the last resort:

```
python -I <skill>/scripts/gif_find.py --slot 05-free --words "and it's absolutely free" --dur 1.6 \
    --q "burning money movie scene" --q "throwing money in the air film" --q "man celebrating excited movie" --out reel/gifs
python -I <skill>/scripts/gif_find.py --plan reel/gif_slots.json --out reel/gifs   # [{slot, words, dur, queries, target, literal}]
```

| source | key | gives | notes |
|---|---|---|---|
| `tenor` | none | movie/TV/reaction GIFs as MP4, up to ~640 px | the Tenor API died 2026-06-30; the script reads tenor.com's search page, one page per query, politely |
| `klipy` | `KLIPY_API_KEY` (free) | large GIF library, MP4/WebM | Tenor-compatible v2 API |
| `giphy` | `GIPHY_API_KEY` (free beta) | original MP4 renditions | rate-limited |
| `pexels` / `pixabay` | free keys | HD/4K stock video | for literal things with no people (`--literal`) |

Ranking: word match counts most (title, tags, slug), then real footage (cartoon/anime/sticker lose heavily), usable resolution after the crop, covering the slot, popularity a little; each QC flag subtracts. Outputs per slot: `candidates.md/json` (each with its page URL), `overview_N.png` (3 frames × 8 candidates), `sheets/NN.png` (6 frames each).

QC flags (`gif_qc.py`, a pre-filter): `logo?` (static corner detail), `text-band?`, OCR `watermark-text` / `caption-text` / `scene-text` (scene text like signs is usually fine), `static`, `blurry`, `low-fps` (<12), `choppy` (<20), `low-res`. Bars are cropped automatically.

**Your eyes decide.** Reject a candidate if any frame has a logo, watermark, URL, @handle or caption you can't erase cleanly; cartoon or animation; a subject that doesn't match the words; a crop that cuts the head; blur, blocks or letterboxing that leaves too little picture.

## The search ladder (write 3–5 queries per shot, from different rungs)

Each query describes **what the camera sees**, not the abstract word.

1. **Literal:** the noun or verb as a visible action. "paying" → "paying with credit card".
2. **Scene:** a situation that shows the phrase. "experts in a room" → "boardroom meeting executives".
3. **Reaction:** a face feeling the line. "and it's free" → "man celebrating excited", "mind blown reaction".
4. **Pop culture:** a famous live-action film or TV moment with the same meaning (burning money, slow clap, jaw drop).

Tips: verb + object + who ("woman typing on laptop at night"); add emotion words; swap abstract words ("privacy") for filmable ones ("locking a door"). Never search for footage of a product name (none exists): that line gets its logo card or real UI.

## Rights and credits

Most GIFs and movie clips belong to others; posting them is the user's call. The user credits creators in the description, so list every external source in `footage credits.txt` (page URL, creator, licence). Pexels, Pixabay and CC BY clips keep their licence line.
