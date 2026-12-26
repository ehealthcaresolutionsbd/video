---
name: bangla-reel
description: Edits a raw talking-head video into a premium vertical Bangla reel (1080x1920 MP4) with word-by-word kinetic Bangla text, motion graphics, text behind the speaker, transitions and sound effects. Use whenever someone gives a video and wants a reel, short, TikTok, captions or "video edit", in Bangla, Banglish or English (e.g. "ei video ta edit kore dao", "রিল বানিয়ে দাও").
---

# Bangla Reel

Raw video + SRT in, finished reel out. You are the editor: you decide what each moment looks like by writing a `plan.json`; the scripts time every word to the voice and render it. Everything runs locally with Python and ffmpeg. No API key, no paid service.

Reply in the language the person writes in. Don't explain the machinery to them.

## 0. What you need

- **The video.** Any size; vertical 1080p is best.
- **An SRT** (or its text pasted in chat; save it as `script.srt`).

No SRT? Do not guess the words from lip movement or invent them. Local speech models misspell Bangla badly. Their word times are usable, but take the spelling only from a script the person wrote. With no SRT and no script, ask the person to get one: upload the audio to Google Gemini with this prompt, check it by ear, and paste the result here:

> এই অডিওতে যা বলা হয়েছে হুবহু SRT আকারে লিখুন। প্রতিটি সাবটাইটেল ২–৩ সেকেন্ডের। কোনো শব্দ যোগ, বাদ বা ঠিক করবেন না। টাইম ফরম্যাট 00:00:00,000 --> 00:00:02,500। SRT ছাড়া আর কিছু লিখবেন না।

Style is optional. If not given, choose it yourself as in step 2, and carry on.

## Optional: tighten the cut

If the person asks to remove pauses, mistakes or repeats, or the footage plainly drags, do this before step 1:

```bash
python3 S/scripts/cut.py raw.mp4 script.srt cut --dry
python3 S/scripts/cut.py raw.mp4 script.srt cut --drop 12.3-15.1 --keep 40-46
```

`--dry` lists the cuts without making them. Pauses over 0.7 s go (`--pause` to change, 0 = off). `--drop` removes a bad take: find repeats and false starts in the SRT, keep the last good one, and tell the person which lines you removed. `--keep` protects a silent demonstration. Then use `cut/cut.mp4` and `cut/cut.srt` below. The original is untouched.

## 1. Prepare

`S` is this skill's folder. Work in a separate folder with a plain English path; never write into `S`.

```bash
bash S/scripts/setup.sh
python3 S/scripts/prepare.py raw.mp4 script.srt job
```

`setup.sh` ends with `ready. python: PATH`. Use that Python wherever this file says `python3`. If it prints `MISSING`, show the person the one command and wait for their yes before installing.

`prepare.py` prints each word with the second it is spoken, and where the speaker's head is. **Look at `job/source_sheet.jpg`** before planning: what is in frame, what is held up, how much room is above the head. A wide video is cropped to 9:16 around the speaker; if they fill the frame, the background is extended upward to make room for text (`--layout crop|extend`, `--crop-x 0.0-1.0` to override).

## 2. Give this video its own look

**Colour stays the same in every video**: gold on near-black and cream (`theme` yellow) with the `cinematic` grade on all footage. Both are the defaults, so leave them out of the plan. Change them only if the person asks for another colour or has a brand colour.

**Everything else changes.** Never reuse the last video's icons, card design or animations. Do this for every video, before planning scenes:

1. `python3 S/scripts/design.py suggest "main subject words"` prints three looks that fit the subject and differ from recent videos. Choose one, put its settings at the top level of the plan, and adjust it to the footage.
2. Read `references/art.md`. Draw 3-6 SVGs of the exact things this speaker talks about and save them in `job/`. Use them instead of stock icons in cards and timelines, and animate them in one or two `artwork` scenes, moving the way the real thing moves.
3. `python3 S/scripts/render.py job plan.json --art` shows all drawings on one sheet. Look, and redraw any that is not clear at small size.

A logo animation at the end must keep its own colours: `"grade": {"look": "cinematic", "until": SECOND_IT_STARTS}`. Footage that is already graded: `"grade": false`.

Skip drawing only when the reel has no graphic scenes (all `talk` and `broll`).

## 3. Plan

Read `references/scenes.md` (all scene types and fields), then write `plan.json`:

```json
{"design": "soft", "background": "waves", "icon_style": "duotone", "motion": "swing", "anim": "drop", "font": "baloo", "scenes": [
  {"type": "talk", "start": 0, "text": "কেউ যদি | *আজকে* | বলে"},
  {"type": "panel", "start": 2.4, "text": "তুই আজকে এই | *কাজটা করবি*"},
  {"type": "cards", "start": 5.1, "items": [{"icon": "leaf", "label": "অর্গানিক"}, {"icon": "tree", "label": "জঙ্গল"}], "result": "*জংলি মধু*"}
]}
```

Text markup: `|` new line · `*hero*` big accent word · `!negative!` big red word · `[label]` small pill · `*accent*` inside a longer line = coloured word.

Edit like this:

1. **Only spoken words.** Text must come from the SRT, in order. You may leave words out, not add any. (`button`, `name` and `prefix` are the exceptions. A price, number or offer nobody said is never OK.)
2. **Cut on meaning**, at the start of a phrase, every 1.5-4 s. Set `start` to the time of the scene's first word.
3. **One hero per scene**: the word that carries the point, 1-3 words. Small line, hero, small line is the signature look.
4. **Alternate**: about half `talk`, half graphics. No more than two `talk` in a row, and avoid the same graphic twice running.
5. **Match graphic to meaning**: a thing or place being described → `artwork`; a list → `cards`/`timeline`; before/after → `compare`; growth or loss → `chart`; a number → `stat`; compared numbers → `bars`; "X of 10 people" → `people`; a dialogue → `chat`; a product → `image`; phone/online/website → `device`; "you, me, us" → `split`/`circle`; a strong claim → `panel`.
6. **First 2 seconds are the hook**: start on `talk` with a strong hero, never on a logo or blank.
7. Leave a beat of plain footage (a `talk` with no text) when the person shows or demonstrates something.
8. Use `!red!` and `"mark": "no"` only for real negatives.
9. End with `cta` only if the speaker says a closing line; else end on `talk`.

Stock icons, for small supporting spots only: `python3 S/scripts/icons.py money truck phone` (search in English, 1,500 names). Use each at most once per video.

**A reference reel or a brand?** If the person gives a reel they like, make a contact sheet of it with ffmpeg (`fps=2,scale=200:-1,tile=10x5`) and look: scene length, where text sits, colour, how often graphics replace the speaker. Follow that rhythm with the scene types here; never copy its logo, footage or wording. For a brand, set `"accent"` to its colour. When they like a result, give them its top-level settings (theme or accent, font, sfx, anim) in one line to paste next time.

**Extra footage?** Make a contact sheet of each clip first. Use short shots (under about 8 s) that show exactly what is being said, and cut on the word. Take only footage the person supplied or that is openly licensed. If it is someone else's, tell them once that short length does not by itself make it free to use, and give them a credit line to post. Avoid children's and private people's faces.

**A calm, film-like cut?** Set `"clean_voice": "studio"`, keep `sfx` near 0.4, use mostly `talk` and `broll`, set `"bg": "dark"` on any graphic scene, and change the speaker's framing with `zoom` (for example `[1.16, 1.22]`) at each cut. Under speech, placed sounds should sit 10 dB or more below the voice; let them come up in the pauses.

**No text wanted?** Leave `text` out of every scene; use `talk` and `broll` only.

## 4. Check and preview

```bash
python3 S/scripts/render.py job plan.json --check --sheet
```

Fix every `ERROR`, and act on warnings about repeated icons or looks. **Look at the sheets**, three frames per scene. Check that text is not over the face or the product being shown, nothing touches the frame edge, conjuncts are right, and each icon fits. `--still 5.2` gives a full-size frame. `--scenes 3,4 --sheet` previews some scenes. Fix the plan and preview again before rendering. If the person asked to approve the plan first, send the sheet with a few lines (theme, hook, main graphics, what was cut) and wait.

## 5. Render

```bash
python3 S/scripts/render.py job plan.json --out reel.mp4 --budget 90
```

About 1-2 minutes per minute of video on two cores. If it prints `PAUSED`, run the same command again; finished scenes are kept. Raise `--budget` if your shell allows longer commands.

Then check the result: duration equals the source, and pull 3-4 frames from the MP4 to look at. Send the MP4 with one line on what you made, and mention anything you were unsure of (an unclear word in the SRT, low resolution).

## Changes

Edit only what was asked in `plan.json` and render again: only changed scenes are redone.

| They say | Do |
|---|---|
| lekha mukh theke niche namao | `"pos": "bottom"` or `"y": 1200` on that scene |
| lekha pore/age ano | fix that cue's time in the SRT, run `prepare.py` again |
| banan thik koro | fix the SRT **and** the plan, run `prepare.py` again |
| sound komao | `"sfx": 0.5` at the top level (0 = off) |
| onno rokom design / icon dao | new `design.py suggest`, redraw the SVGs |
| cinematic color bad dao | `"grade": false` |
| rong bodlao | `"theme"`, or `"accent": "#1FA2FF"` for a brand colour |
| pause / bhul kete dao | `cut.py`, then prepare and plan again |
| gaan dao | `"music": "/path/song.mp3"`, a file they supply |
| lekha pechone jeno na jay | `"behind": false` |

## If something fails

- *speaker found in under 50%*: no cut-out is used; text still works. Keep text at the bottom.
- *NOT SPOKEN*: the word is not in the SRT within that scene. Fix its spelling to match, or move the scene's `start`.
- *no room above the head*: normal, the text went to the bottom.
