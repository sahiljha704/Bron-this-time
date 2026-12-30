---
name: born-this-time
description: Create narrated 2D animated vertical documentary videos (Shorts, Reels, TikTok) about real incidents and disasters, told in second person ("Where will you be born this time?"), with a spinning-globe opening, inked cut-out characters, word-synced captions, sound effects, score and a phone-search ending. Use whenever the user asks for a video about an incident, accident, disaster or historical event in this style, e.g. "create a video on the Goiânia accident", or gives their own story to animate this way.
---

# born-this-time

You write ONE file, `story.json`. The bundled engine does all drawing, animation, voice, sound and editing. **Never write animation code or edit the engine to make a video.** Everything runs locally for free.

Paths below are relative to this skill folder. Use `python3` or `python`, whichever exists (3.10 to 3.13).

## Workflow (follow in order)

1. **Install once.** `python scripts/bt.py doctor`. If anything fails or is missing: `python scripts/bt.py setup` (downloads about 340 MB of voice model the first time).
2. **Research** the incident with your web search. Get at least 2 reliable sources. Note date, place, coordinates, cause, sequence, numbers, aftermath. If you cannot browse, ask the user for the facts. Never invent a fact or number.
3. **Read** `references/storytelling.md` (story formula and safety rules) and `references/story-format.md` (every field). Open `examples/goiania.json` as the quality bar.
4. **Create** the story: `python scripts/bt.py new "Chernobyl disaster" --place "Pripyat, Ukraine"`, then run `python scripts/bt.py globe "City, Country"` (add `--lat --lon` if the place is not in the offline list), **open the image** and confirm the pin is on the right spot. Then fill `stories/chernobyl-disaster/story.json`. Run `python scripts/bt.py catalog` for every valid set, prop, effect, sound and pose.
5. **Check:** `python scripts/bt.py check <story.json>`. Fix every error; consider each warning.
6. **Preview:** `python scripts/bt.py preview <story.json>`. **Open and look at every `preview_*.jpg`.** Fix anything wrong (see review list), then preview again.
7. **Render:** `python scripts/bt.py render <story.json> --max-seconds 250`. Default is HD 1080x1920. For 4K add `--quality 4k` (2160x3840, about 3-4 times slower, more memory); use it when the user asks for 4K. **Exit code 3 means "not finished": run the same command again** until it prints `DONE`. Set `--max-seconds` safely below your tool's time limit and give the call a timeout longer than it. Without a limit, omit the flag.
8. **Deliver** `output/<title>.mp4`, plus the sources, and tell the user which facts you could not verify. You cannot judge sound from files alone, so ask them to listen once.

## Location rules (the globe must stop on the exact place)
- Put the city or town of the incident in `place.city` and its country (modern name) in `place.country`. You may leave out `lat`/`lon`: they are filled from an offline city list.
- If you give coordinates, `check` compares them with that list and rejects wrong ones. For sites not in the list (ghost towns, ships, mountains) give researched `lat`/`lon`.

## Sound
Effects, ambience, score and transition sounds are automatic. Add `sfx` only for story moments. To use real recordings, put `assets/sfx/<sound name>.wav` (or mp3/ogg/flac) in this folder; it replaces the built-in sound. Use only audio the user has the right to use.

## Review list for previews
- Does each picture show what that line says? A viewer with sound off should follow.
- Nothing important behind the captions (they sit around y=1330) and titles do not collide with them (put titles at y<600 or y>1500).
- Heads not cut off; characters not stacked on each other (use different `x` slots).
- Never the same set and same framing for more than 2 shots in a row.
- Numbers and dates on screen match your sources.

## Making it look good
- A new shot every 1.5 to 3 seconds: give long lines 2 shots and use `"at": "<word>"` to cut on the key word.
- Alternate wide (`full`, `mid`) and close (`closeup`, `eyes`). Reactions use `expr` then `expr_to`.
- One `accent` colour stands for the danger (gas green, radiation cyan, fire orange, water blue). Keep everything else monochrome.
- Use motion in every shot: `move`, prop `anim`, or `fx`. Save `shake`, `flash_cut`, `alarm` for 2 or 3 peak moments.
- Need an object that is not in the catalog? Add it in `custom_props` (see story-format.md).

## Problems
Read `references/troubleshooting.md`. Quick test without the voice model: `preview --estimate`. Fast low-resolution render: `render --quality draft`. If `check` says place lookup is unavailable, run `setup` again.
