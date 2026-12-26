# Drawing for this video

Every video gets its own drawings. Stock icons are for small supporting spots only. Two videos should never look like the same template with new words.

## How to decide what to draw

1. List the 3-6 concrete things the speaker names (honey, jungle, Vietnam, exam, a hurt bird).
2. For each, draw **that** thing, in the state the sentence describes: not "a bird" but "a bird startled into flight".
3. Decide how the real thing moves, and move it that way. Honey drips; a wing flaps; a queue shuffles forward; a price tag swings.
4. Keep one drawing style for the whole video: same line weight, same corner softness, same 3-4 colours.

`python3 scripts/design.py suggest "subject words"` gives three looks that suit the subject and differ from recent videos, with ideas to draw. Use one as a start, not a rule.

## Writing the SVG

Save each as a file in the job folder, for example `job/bee.svg`.

- Square `viewBox="0 0 200 200"`, drawing filling about 85% of it.
- Colours: write `{{a1}}` (light accent), `{{a2}}` (main accent), `{{dark}}`, `{{light}}`, `{{neg}}`; they follow the theme. Real colours are fine where the thing needs them (a green leaf).
- Build from 5-15 simple shapes: a clear silhouette first, then one shade side, one highlight, one small telling detail. Check it still reads at 150 px.
- Cards and panels are dark: a drawing used there needs light or bright parts, or it disappears.
- Anything that moves separately is its own file or its own layer: body and wing, bank and coin, van and wheels.
- No text inside drawings. No `<image>`, scripts or CSS animation: motion comes from the plan.
- Original drawings only: no brand logos, no known characters, no real person's likeness.

Preview all of them on one sheet before using them: `python3 scripts/render.py job --art`.

## Using them

Anywhere an `icon` is accepted: `{"icon": "bee.svg", "label": "মৌমাছি"}`.

As moving layers with `art`, on an `artwork` scene, or over any other scene:

```json
{"type": "artwork", "start": 6.0, "text": "জঙ্গলের *খাঁটি মধু*", "art": [
  {"svg": "jar.svg", "x": 540, "y": 760, "size": 460, "enter": "drop"},
  {"svg": "drip.svg", "x": 540, "size": 60, "at": 0.8, "enter": "none",
   "keys": [{"t": 0, "y": 420, "scale": 0.3}, {"t": 0.7, "y": 640, "scale": 1}, {"t": 0.9, "alpha": 0}]},
  {"svg": "bee.svg", "size": 130, "at": "মধু", "loop": "float",
   "keys": [{"t": 0, "x": -80, "y": 500, "rot": -10}, {"t": 1.6, "x": 780, "y": 560, "rot": 8}]}
]}
```

| Field | Meaning |
|---|---|
| `svg` or `icon` | a drawing file (or inline markup), or a stock icon name |
| `x` `y` `size` `rot` `alpha` | place in 1080x1920; size = width in pixels |
| `at` | seconds into the scene, or the spoken word it lands on |
| `leave` | seconds after `at` when it fades out |
| `enter` | `pop` `rise` `drop` `left` `right` `spin` `zoom` `draw` (wiped on like ink) `none` |
| `loop`, `amount` | `float` `swing` `spin` `pulse` `shake` `flap` `turn` `drift`; amount 0.3-2 |
| `pivot` | `center` `top` `bottom` `left` `right`: hinge point. A hanging lamp swings from `top`, a wing flaps from `bottom` |
| `keys` | movement: `[{"t","x","y","scale","rot","alpha"}]`, seconds after `at`, eased |
| `swarm` | many copies: `{"n": 14, "area": [x0,y0,x1,y1], "vx": 200, "vy": -60, "size": [40, 110]}`; pixels per second. Add `scatter` (degrees) to vary their angle |
| `glow` `negative` `seed` `sfx` | 0-1; red colours; different random layout; sound name or `"none"` |

Layers draw in order, last on top. Two to five layers is plenty. On `talk` and `broll`, keep them off the face: beside the head or at chest height.

## Whole-video look (top level of the plan)

| Field | Values |
|---|---|
| `design` | cards and panels: `glow` `solid` `outline` `offset` `soft` |
| `background` | graphic scenes: `wash` `plain` `grid` `dots` `rays` `waves` `rings` |
| `icon_style` | stock icons: `fill` `line` `thin` `duotone` |
| `motion` | how cards arrive: `flip` `rise` `pop` `swing` `drop` |
| `anim` | how words arrive: `blur` `pop` `slide` `drop` `zoom` `fade` |

`render.py` remembers the look, icons and scenes of recent videos on this computer, and `--check` warns when a new plan repeats them.
