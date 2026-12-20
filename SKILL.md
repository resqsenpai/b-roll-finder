---
name: b-roll-finder
description: "B-roll Finder: finds, judges and prepares the real B-roll and assets for the user's 9:16 talking-head reels, word by word, in the user's own taste. Checks the user's downloaded B-roll library first (D:\\1Sillrocket\\brolls clips: memes, reactions, devices, official promos), then the product's own media and screen recordings, then Instagram -> Pinterest -> YouTube, and live-action movie scenes or GIFs (Tenor, KLIPY, GIPHY, Pexels, Pixabay) only where they fit. Decides per line: real logo card, real app UI, real device clip, reaction meme or movie scene, or a 50-50 gap for the user. Then cuts each pick to its words at 30 fps, checks it for watermarks, captions, blur and freezes, erases GIF text, upscales soft GIFs, saves new finds to the library and keeps footage credits. Extracted and merged from faster-motion and incomplete-motion (newest rules kept). Use for \"find B-roll\", \"B-roll for this script\", \"assets for this video\", \"GIF/movie scene for this line\", \"fill the gaps\", \"which clip goes where\", or Hindi/Hinglish like \"बी-रोल ढूंढो\", \"B-roll लगाओ\", \"GIF ढूँढो\", \"assets निकालो\"."
---

# B-roll Finder

This skill is the asset and B-roll finder that lived inside **faster-motion** and **incomplete-motion**, pulled out as its own skill. The two skills shared the same finder files byte for byte (`gif_find`, `gif_qc`, `gif_process`, `gif_upscale`, `words`, `gif-sourcing.md`, `shot-planning.md`), so the duplicates were dropped and one copy kept. Where an older rule and a newer user decision disagreed, **the newer decision is the one written here** (the "Newest wins" table at the end lists each one).

It also carries what the user has taught about their B-roll taste across many videos (Hidden GitHub Gems, Hyperframe client reels, ACE Music, Locally Uncensored, Wepocket, Hire-your-mck). Those rules are below.

`<skill>` = this folder. Run scripts as `python -I <skill>/scripts/NAME.py`; each `--help` explains it in full. The faster-motion and incomplete-motion skills are unchanged and still have their own copies of these tools.

## What the user's videos are (so the B-roll fits)

- **Format:** 9:16 reels, 1080x1920, 30 fps. Usually a talking head (A-roll) on the bottom half and B-roll on the top half (**50-50**, B-roll at 1080x960). A few important moments go full screen. Some videos have **no A-roll at all**, so every line needs its own B-roll.
- **Topics:** AI tools, GitHub repos, models and apps ("Hidden GitHub Gems", tool explainers, client product reels), explained to **normal, non-technical people**. One thing on screen at a time; simple, but premium.
- **What B-roll is for:** to make the viewer *see* the spoken thing in one glance, and to make the video feel like real effort went in, not "Claude-generated MG pasted in".
- **The A-roll and the opening hook belong to the user.** Never search for, download or generate talking-head footage. Never source or build the opening hook (the first ~3 s): leave that line as a 50-50 `gap` and say in its `look` what would fit.

## The opening is B-roll only, until the name is said (user rule, 2026-12-19)

The user's videos have a fixed shape: **an opening told with real B-roll, then motion graphics once the topic is named.** Plan every video this way first, before choosing any single clip.

- **Videos that name the topic** (most of them): from the start up to the line where the voice says the topic's name, use **only real B-roll**: no motion graphics, logo cards, UI rebuilds or mascot. The name line itself ("It's called Stardive") is where the motion graphics start (the product intro lockup), and the rest of the video follows the normal B-roll/MG mix below.
  - Example (Stardive): *"Someone just reverse engineered ChatGPT's Skydive and made it run on your phone. It taps, types and swipes through apps using your voice."* → all real B-roll (ChatGPT/Skydive official clips, a phone being used by voice, apps being tapped and swiped). *"It's called Stardive."* → motion graphics from here.
  - The hook rule still holds inside this opening: the very first hook line stays the user's 50-50 `gap`, and you find real B-roll for the remaining opening lines. Brand names said in the opening get real footage of them (their official clip or real UI recording), not a logo card, because logo cards are motion graphics.
  - If no clean real clip exists for an opening line, look harder (library, product media, Instagram, Pinterest, YouTube) or leave it as a `gap` with search terms. Don't fill it with MG.
- **Videos that never say the topic's name** (the viewer isn't told what it is): use only real B-roll for the opening setup, then switch to motion graphics where the explanation starts. The switch point is the first line that starts describing the thing itself: what it does, how it works, its steps, features or numbers. Everything before that (the situation, the problem, the tease) is B-roll only.
- Mark the switch point in `broll_plan.md` ("B-roll only until line N, name said at t = …") so the builder knows where MG begins.

## What kind of B-roll goes where (the user's taste)

Decide this per line, from the words actually spoken. Write the decision down before searching.

| the voice says… | the B-roll is… | never |
|---|---|---|
| **a brand or tool name** (ChatGPT, Midjourney, Kling, Claude Code, Photoshop) | its **real logo**, on a clean dark logo card (big, centred, rising out of a slight blur, soft brand-colour glow, slow push-in). When the line is about *using* the app, its **real interface** (logged in, with mainstream content, e.g. Spotify with The Weeknd, never the user's own library). | a logo drawn from memory, a pixelated redraw, a generic stand-in app, the brand's promo clip as filler |
| **the product the video is about** | its **own media**: README images, demo GIFs/videos, docs screenshots, Hugging Face page or Space, official site, official promo; and **screen recordings** of the real site, repo or demo (scrolling, typing, clicking), cropped to fill 9:8 with a slow push-in so it never freezes | stock clips "about" the topic |
| **an obvious device** (iPhone, iPad, MacBook, graphics card, RAM, phone) | a **real, aesthetic clip of that exact device**, as-is, the object big and obvious (Instagram search "iPhone", "MacBook"…). Do this unasked. | MG only, mood shots where the object is small |
| **a thing or idea** (AI agent, "free and open source", no internet, thousands of photos) | **real premium B-roll that shows that thing clearly**: use the part of the clip where the object is big | a clip that needs explaining |
| **a feeling or reaction** ("that's crazy", "panicking", "talking to a wall") | a **reaction meme or live-action movie scene** with one clear face, first from the user's library | cartoon, anime, sports, news, vlog, YouTuber footage |
| **a claim or metaphor** ("absolutely free", "game changer") | a famous **live-action movie moment** that means it (burning money, slow clap, jaw drop) | literal stock |
| **a number, price, comparison, a "fits your PC" check** | nothing real fits: leave it to motion graphics (say so in the plan) | invented numbers |

More taste rules:
- **Real clips first.** If the real thing exists as footage (an official clip, a product demo, the sample of a feature the VO names), use it; never rebuild it in MG. MG is only for what has no real footage.
- **No people in tool B-roll.** For tool, model and app videos, no stock clips of people (studio musicians, hands on laptops, hackers, stage shots), even when the line mentions them. Reaction memes and movie scenes from the user's library are the exception, and so are named brands' real UI.
- **A B-roll clip fills the top half on its own.** No cards, chips, mascot or MG on top of or inside it.
- **One best pick per line.** Only assets that will actually appear: no backups, no "for completeness" stills, no extra candidates kept "just in case".
- **Clean picture.** No captions, watermarks, channel logos, @handles or URLs in any frame, and no people talking to camera. Prefer text-free sources; erase text from a GIF only when the GIF is otherwise the best pick (see processing).
- **Sharp and smooth.** No blurry, tiny, letterboxed or blocky sources. Real B-roll must never freeze mid-shot: the clip must be long enough for its slot.
- **Spacing.** Never two clips/GIFs back to back across lines: put at least one MG shot or logo card between them. In MG-heavy styles, clips get at most about a third of the B-roll time; library memes 1–2 per reel. In the "simple, for normal people" videos (the Hyperframe client reels), more real B-roll and fewer MG is the rule.
- **Same clip never twice** in one reel.
- **Remakes keep the user's IRL B-roll.** When a reel is remade, the user's own GIFs, movie clips and the Hidden Gems "part N" card stay at the same frames; only MG changes.

## Where to look, in this order

1. **The user's B-roll library first** (already downloaded, already approved):
   ```
   python -I <skill>/scripts/library.py search "graphics card" gpu
   python -I <skill>/scripts/library.py search shocked crazy --probe
   python -I <skill>/scripts/library.py list
   ```
   - Main library: **`D:\1Sillrocket\brolls clips`** (~100 clips): reaction memes ("Thats crazy Main", "here insae", "Talking To Brick Wall Meme", "Computer breaking Meme", "strugling guy", "shocking smile meme", "crazy par", Akira "ball fall"/"kaneda aki"), devices (graphics cards, RAM, Android, Windows/Mac/Linux, iPhone Dynamic Island, laptop), gym, instruments and speakers, official promos (ChatGPT, Claude Code, Cursor, Codex, Kling, Midjourney), full movies (A Hard Day, Black Box, The Avengers, Weathering With You, Iron Man 2 workshop) and hook ideas. Names follow `<what it fits> - <what it shows> <aspect> <dur>`, so the first part says which line it fits.
   - `D:\my_drive_E\Editing stuff\MEME` is a cruder Hindi meme folder: search it (`--all`) **only if the user asks**.
   - Plainly named memes ("crazy par", "here insae") are found by meaning through [references/library-tags.json](references/library-tags.json); add a line there whenever you learn what a clip shows.
   - The old library path `D:\1Sillrocket\Motion graphic references` no longer exists (checked 2026-12-19); its clips are in `brolls clips`.
2. **The product's own material** (tool videos): repo README media, Hugging Face, official site, official promo; then **Playwright screen recordings** of the real pages.
3. **Online, for real premium clips:** **Instagram → Pinterest → YouTube**, in that order, only these three. Details in [references/sources-and-search.md](references/sources-and-search.md).
   - **Instagram** first (premium creator and brand clips): keyword search `instagram.com/explore/search/keyword/?q=...` needs a signed-in browser. Check the built-in browser pane first (a profile link in the sidebar = signed in); if not, use **Claude in Chrome** if available and signed in; only if neither works, ask the user **once** to sign in themselves in the pane or import cookies for instagram.com only. **Never ask for, store or type their password.** Public reels download with `yt-dlp` without any login.
   - **Pinterest** only if Instagram has nothing good; **YouTube** only if Pinterest has nothing either (official channels, movie-clip channels, CC BY clips).
4. **Movie scenes and GIFs** (feelings, reactions, metaphors): the library first, then a YouTube movie-clip channel via `yt-dlp` (≤1080p, full frame rate), then the GIF finder as the last resort:
   ```
   python -I <skill>/scripts/gif_find.py --slot 07-room --words "in a room full of experts" --dur 1.84 \
       --q "boardroom meeting executives movie scene" --q "business meeting table film" --out reel/gifs
   ```
   Movies only, live action only, movie words in every query. See [references/sources-and-search.md](references/sources-and-search.md).
5. **Nothing real fits?** Say so and hand the line to motion graphics. Never use a random clip.

**Permission:** the user's standing OK covers downloading real clips and recording public pages for these reels (product media, Instagram/Pinterest/YouTube brand and device clips; the user credits creators in the description). Ask once before pulling generic outside media just to fill MG placeholders (Wikimedia, stock photos). **Free only:** no paid tool, subscription or trial; never sign up for anything for the user. The user's details never go into search queries or API calls.

## Workflow

1. **Words.** `python -I <skill>/scripts/words.py --srt VO.srt --out reel` (or `--audio VO.mp3` for local faster-whisper). It writes `words.json` and `phrases.md` with split hints for phrases over 2 s.
2. **Plan the B-roll per line** with the table above and [references/shot-planning.md](references/shot-planning.md): for each line its words, t0/t1 (frames = `round(t × 30)`), what kind of B-roll, what the viewer sees, where it comes from, and 2–3 search queries. Mark the hook and any line the user will fill as `gap`. Write it to `reel/broll_plan.md`.
3. **Library pass** for every line (`library.py search`). Take a library clip whenever it truly fits.
4. **Product media and screen recordings** for the product lines.
5. **Online pass** for what is left, in the source order above. One best pick per line. Every download goes into **its own new folder** (`reel/dl/<slot>/`), and any Python that reads it runs with `-I`.
6. **Judge with your eyes.** Look at one contact sheet per candidate set (`overview_*.png`, then `sheets/NN.png` of the best 2–3), not frame by frame. Reject anything with text, logos, blur, the wrong subject, a cut-off head or too little picture.
7. **Process each pick to its slot** ([references/processing.md](references/processing.md)): best part on its words, 30 fps, exact frames, cropped on the subject for 9:8 (or 9:16 when the shot goes full screen), text erased or upscaled if needed.
8. **Save new finds to the library** so the next video can reuse them, with the house name: `library.py add clip.mp4 --fits "graphics card" --shows "RTX 5090 unboxing dark setup" --aspect 9x8 --dur 2.1 --source "ig DRAIBkzDews"`. Save both the cut used and the clean full source. Check the library before downloading the same thing again.
9. **Credits.** Keep `footage credits.txt` in the delivery folder: source page, creator/author, licence, for every external clip; remove clips no longer used.
10. **Hand back** a table: line, time, frames, kind, file (or `gap`), source. For every `gap`, give its number, time, frames, words, what fits, and 2–3 search terms (movie-scene terms, e.g. "Home Alone Kevin scream scene").

**Gap-only mode.** When the user says "leave the GIF slots blank" (faster-motion's default), don't search or download: give every such slot `"kind": "gap"`, layout `split`, with `words`, `look` and `search`, and end with the gap list. Blank slots are **always 50-50**, never full screen.

## Hard rules for every clip (shared with faster-motion)

- **Length:** a GIF or movie-scene shot is **1.5–2.0 s, never longer**; cut a longer line at word boundaries into more shots, each matched to its own words. Real B-roll for a thing covers its words exactly.
- **Timing:** the picture leads the voice by **about 5 frames** (cut lands 4–6 frames before its word). Cut only between words.
- **Layout:** 50-50 by default (1080x960). Full screen (1080x1920) only at a few important moments, only with one centred subject, rendered from a portrait source; never a blurred-background fill, never all clips full.
- **Seams:** every join that touches a real clip is a **hard cut** (no fades, crossfades or pixel seams next to footage, and none at A-roll ↔ B-roll switches).
- **Audio:** strip clip audio. No sound effects unless the user asks.
- **User-supplied clips** go exactly on the words the user names, using their best part (split a two-part clip across the words). Reframe other aspect ratios with a moving crop, never stretch or blur-fill; trim black head/tail frames; 25 → 30 fps with `framerate=fps=30`; never re-graded or upscaled.
- **No subtitles** are ever burned in; the user adds captions.

## Scripts

| script | job |
|---|---|
| `library.py` | Search the user's B-roll library by words (`search`), list it by "what it fits" (`list`), and copy new finds in under the house naming (`add`). |
| `words.py` | Word timings from an SRT, or from audio with local faster-whisper; `phrases.md` with split hints. |
| `gif_find.py` | Word-matched movie/reaction GIF and stock candidates: Tenor (no key, via its search page), KLIPY, GIPHY, Pexels, Pixabay (free keys). Ranks them, runs QC, writes `candidates.md/json`, overview pages and 6-frame sheets. `--plan` for a batch, `--literal` for stock. |
| `gif_qc.py` | Pre-filter: letterbox bars, sharpness, real fps, cuts, corner logos, text bands, OCR watermarks and captions, stills. |
| `gif_process.py` | Pick → slot-exact clip: bars removed, subject-centred crop (`--xfrac/--yfrac/--crop/--zoom`), lanczos, sharpen, 30 fps, exact frames, `--start` on the peak, `--preview` crop box. Use `--smooth off` for GIFs (see processing). |
| `detext.py` | Erases captions, meme text, watermarks and logos from a GIF **without cropping it** (RapidOCR finds text, LaMa inpaints it; `--box` for small marks OCR misses; `--audit` lists text only). About 3.5 s per frame on the CPU. |
| `gif_upscale.py` | Real-ESRGAN x4v3 (ONNX, CPU, free) upscale for small or blocky GIF and stock shots only. |
| `reelkit.py` | Shared helpers (ffmpeg, frame math, SRT parsing, contact sheets). |

## Setup (once per machine)

- ffmpeg/ffprobe and `yt-dlp` on PATH; `pip install numpy opencv-python-headless faster-whisper playwright onnxruntime`.
- OCR (watermark/caption checks and `detext.py`): `pip install --no-deps rapidocr_onnxruntime` then `pip install onnxruntime pyclipper shapely six pyyaml pillow tqdm` (`--no-deps` stops pip installing a second OpenCV that breaks `cv2`).
- Upscale model, once: `curl -L --create-dirs -o ~/.incomplete-motion/esr/model.onnx https://huggingface.co/tamnvcc/Real-ESRGAN-General-x4v3_float/resolve/main/onnx/model.onnx`. Don't run downloaded `realesrgan-ncnn-vulkan.exe` builds.
- LaMa model for `detext.py`: already at `D:\Vegi\work\models\lama.onnx` (found automatically), or pass `--model`.
- Optional free keys in `~/.incomplete-motion/keys.env` (shared with faster-motion): `KLIPY_API_KEY`, `GIPHY_API_KEY`, `PEXELS_API_KEY`, `PIXABAY_API_KEY`. The user creates the accounts. With no keys, Tenor alone works.

## Newest wins (how the merge settled conflicts)

| topic | older rule (where) | kept rule (why) |
|---|---|---|
| GIF smoothing | interpolate choppy GIFs to 30 fps (`--smooth auto`, rule 11, 5–6 Dec) | **don't interpolate GIFs**; they play at their own rate (`--smooth off`). User reversed it on 12 Dec. Real video clips at 25 fps still convert with `framerate=fps=30`. |
| Text in GIFs | crop it out or reject | **erase it with `detext.py`, never crop to hide text**; prefer text-free GIFs (12 Dec) |
| Named brand | its promo clip as B-roll (15 Dec call) | **real logo card**; real UI when the line is about using the app (LU v7, 15 Dec, "excellent work") |
| Online sources | Pinterest never; GIF APIs first | **library → own media → Instagram → Pinterest → YouTube**; GIF APIs last, for reactions (15 Dec) |
| Instagram sign-in | "never ask again" (15 Dec) | **pane → Claude in Chrome → ask once** to sign in themselves; never a password (19 Dec) |
| Seams around footage | soft 6-frame crossfades between footage (15 Dec) | **hard cuts** next to every real clip (18 Dec) |
| Clips inside MG | a real clip inside an MG frame is fine (11 Dec) | **a B-roll clip fills the top half on its own**, nothing overlaid (15 Dec) |
| Library path | `D:\1Sillrocket\Motion graphic references` | **`D:\1Sillrocket\brolls clips`** (the old folder is gone) |
| People | no stock clips with people (14 Dec) | still true for tool B-roll; reaction memes and movie scenes from the library are fine (18 Dec) |
| Full screen | some GIFs full screen, ~2/3 full (reference) | **mostly 50-50**, full screen only at a few key moments (18 Dec) |
