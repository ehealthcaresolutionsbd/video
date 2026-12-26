# Scene reference

## Top level

| Field | Values |
|---|---|
| `theme` | `yellow` (default, the house gold) `lime` `green` `blue` `orange` `pink` |
| `accent` | a brand colour, `"#1FA2FF"`; replaces `theme` |
| `design` `background` `icon_style` `motion` `anim` | the look of this video, see art.md |
| `font` | `anek` (default, heavy modern) `baloo` (rounded, friendly) `hind` (plain) |
| `sfx` | 0-1.5, default 1 |
| `music`, `music_volume`, `music_start` | file path; default 0.5 (any track is evened out first), ducks under the voice; seconds into the track to begin |
| `clean_voice` | `true` (default, light noise reduction), `"studio"` (EQ, de-esser, compression, full treatment), `false` |
| `grade` | `"cinematic"` (default: teal shadows, warm skin) `"warm"` `"moody"`; or `{"look":"cinematic","until":49.7}` to leave a logo outro untouched. `false` = off. Applied equally to the speaker, B-roll and pictures |
| `sounds` | real recordings placed on the timeline: `[{"src","from","at","dur","volume":-12,"fade_in","fade_out","lowpass","highpass","echo"}]`; `src` may be a video, to use its own sound |
| `fx` | built-in hits placed by hand: `[{"at":13.7,"name":"boom","gain":0.6}]`. Also `heart` `drone` `riser` `shimmer` `whoosh` `ding` |

## Every scene

`type`, `start` (seconds). `end` defaults to the next scene's start. `transition` into the scene: `auto` (default) `cut` `blur` `zoom` `push` `whip` `iris` `flare`. `bg`: `light` (default) or `dark` on graphic scenes. Words appear when spoken; no timing needed.

`anim` (talk, panel, split): `blur` (default) `pop` `slide` `drop` `zoom` `fade`. `hero_anim` (talk): the same choices, for the hero only.

## Types

**talk**: full-screen speaker. `text`; `text2` second block at the other end; `pos` `auto|top|bottom`; `align` `left|center`; `behind` (hero tucks behind the head, default true); `y` exact top of the text; `zoom` `[1.0, 1.1]`; `icons` `[{"name":"clock","at":12.4,"x":880,"y":420}]`. No `text` = plain footage.

**artwork**: a scene made of your own animated drawings. `art` (layers, see art.md), `text`, `pos`, `align`, `bg`. `art` layers can also be added to any other scene type.

**broll**: full-screen extra footage or a still. `src`, `from` (seconds into it), `box` `[x,y,w]` = the 9:16 window in source pixels, `speed`, `exposure`, `zoom`, `text`, `pos`. Choose the window so no caption, ticker or channel logo from the source shows.

**panel**: dark card with text. `text`, `icon`, `align`.

**split**: framed video above, text below. `text`, `focus`.

**circle**: speaker in a circle, up to 3 cards, closing line. `items`, `text`, `focus`.

**cards**: 1-4 cards arriving in turn. `items` `[{"icon","label","mark":"yes|no"}]`; `result` text panel they all lead to. Labels: 1-2 words.

**timeline**: up to 5 steps. `items` `[{"text":"মধু *পাড়ছি*","icon","mark"}]`.

**chart**: stacks of icons under a curve. `title`, `box` (highlighted phrase), `label`, `icon`, `columns` `[1,2,3,4]`, `negative` true for red. It illustrates a direction, not data: never present it as real figures.

**bars**: real numbers side by side. `title`, `bars` `[{"label":"ভিয়েতনাম","value":43},{"label":"বাংলাদেশ","value":10,"highlight":true}]`, `suffix`. Every value must be spoken somewhere in the video.

**people**: "6 of 10 people". `total` (up to 20), `value`, `text`, `negative`, `at` (when the picking-out starts).

**stat**: number counting up. `value` (must be spoken; words like চৌষট্টি count), `prefix`, `suffix`, `text`, `ring` true for a percentage, `bangla_digits`, `bg`, `at`.

**compare**: `left` and `right`, each `{"title","items":[...]}`. Left is red crosses, right is ticks; override with `mark`.

**chat**: `name`, `messages` `[{"from":"them|me","text"}]`, up to 6. For a dialogue the speaker acts out, not as evidence of a real chat.

**device**: `device` `phone|laptop`, `text`, `src` picture (default: the speaker's video), `focus`.

**image**: `src` picture path, or `"frame@12.5:x,y,w,h"` to cut a product close-up from the video (1080x1920 pixels); `text`; `fit` `cover`, or `contain` for a transparent PNG.

**cta**: closing card. `text`, `button`, `icon`.

`focus` = `[centre x, centre y, width]` in 1080x1920 pixels, when the automatic head crop is wrong.

## Length guide

Hero up to 14 letters stays at full size; longer shrinks, then splits in two. Small lines: up to about 26 letters. Give `cards`/`timeline` at least 0.7 s per item, and `chart`, `stat`, `compare` at least 2 s.
