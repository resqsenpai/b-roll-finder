# Planning B-roll from the words

Do this yourself and write it to `reel/broll_plan.md` before searching. Don't send it for approval unless the user asks.

## 0. Find the switch point first

Before planning single shots, find where the opening ends (SKILL.md, "The opening is B-roll only"):
- the line where the voice first says the topic's name ("It's called Stardive"), or
- in videos that never name it, the first line that describes the thing itself (what it does, how it works, steps, features, numbers).

Every line before that point gets real B-roll only (the first hook line stays the user's `gap`). Motion graphics start at the switch point. Write it at the top of the plan: `B-roll only: lines 1–N (0.00–X.XX s); MG from line N+1 ("It's called …")`.

## 1. Slots from words

- `words.py` gives `words.json` (one entry per word) and `phrases.md` (phrases with start/end, frames and a split hint for phrases over 2 s).
- Frame = `round(t × 30)`. Cut only between words, never inside one.
- A shot starts about **5 frames before** the first word it illustrates (the picture leads the voice); a context-only shot may start up to 0.2 s earlier. Shots are contiguous.
- **GIF / movie-scene shots: 1.5–2.0 s, 2.0 s is the hard maximum.** Split a longer phrase at word boundaries into 2–3 shots, each with its own words.
- Real B-roll of a thing covers exactly the words that name it; use the part where the object is big.
- Nothing stays over ~3.5 s except the closing talking head.

## 2. Layout per shot

| layout | the 9:16 frame | use for |
|---|---|---|
| `split` (50-50) | B-roll 1080x960 on top, presenter 1080x960 below | **the default** for B-roll, and **always** for blank `gap` slots |
| `full` | B-roll over the whole 1080x1920 | only a few key moments: one centred subject (a face, one device, a hero object), from a portrait source |
| `talking` | presenter fills the frame | 1–2 key lines and the CTA |

- Without an A-roll, every line needs B-roll (full-bleed 9:16 reel: safe box x112–970, y185–1325).
- Every new shot changes something: subject, scale, light/dark. Never two similar shots side by side.

## 3. Which kind of B-roll

| the words are… | B-roll |
|---|---|
| a brand/tool name | real logo card; real UI if the line is about using it |
| the product the video is about | its own media or a screen recording of it |
| an obvious device | a real, aesthetic clip of that exact device |
| a thing or idea | real premium B-roll where the thing is big and obvious |
| a feeling or reaction | a reaction meme (library) or live-action movie scene with one face |
| a claim or metaphor | a famous live-action movie moment that means it |
| an action people do | a movie scene of it, or (no people, tool videos) a screen recording |
| a number, price, comparison, check | motion graphics, no B-roll |
| the opening hook | `gap`: the user makes it |

No invented numbers, claims or quotes. A good GIF that's too small or too wide to crop can be shown smaller inside an MG frame (faster-motion `templates/gif-in-frame.html`) only in MG styles that allow it; in simple B-roll reels, find a bigger source instead.

## 4. Spacing and share

- Never two clips/GIFs back to back across lines; a logo card or MG shot sits between them.
- MG-heavy styles: clips/GIFs at most ~1/3 of the B-roll time; library memes 1–2 per reel.
- Simple "for normal people" reels: more real B-roll, few MG; one thing on screen at a time.
- Never the same clip twice.

## 5. The plan file

`reel/broll_plan.md` as a table: `# | t0–t1 | frames | words | layout | kind (logo / ui / product / device / thing / reaction / movie / gap / mg) | what we see | source (library file, URL, or queries) | note`.

For `edit.json` (faster-motion), each row becomes a segment; a blank slot is:

```json
{"t0": 1.40, "t1": 2.90, "layout": "split", "kind": "gap", "words": "is panicking right now",
 "look": "a kid screaming in panic, hands on cheeks", "search": ["Home Alone Kevin scream scene", "panic scream movie scene"]}
```
