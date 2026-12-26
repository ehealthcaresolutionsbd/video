"""Drawing core: themes, text shaping, sprites, compositing. No browser, no network."""
import json, math, functools, os, sys
from pathlib import Path

for _o in (sys.stdout, sys.stderr):             # Bangla in a Windows console
    if hasattr(_o, "reconfigure"): _o.reconfigure(encoding="utf-8", errors="replace")
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, features

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parent.parent
FONTS, ICONS = ROOT / "assets/fonts", ROOT / "assets/icons"
cv2.setNumThreads(1)


def hexc(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


# a1/a2 = accent gradient (top/bottom), d1/d2 = dark panel gradient, tint = light-background tint
THEMES = {k: {n: hexc(c) for n, c in v.items()} for k, v in {
    "yellow": dict(a1="FFD060", a2="F79E05", d1="2A2006", d2="0C0901", tint="FBE9CF"),
    "lime":   dict(a1="DDFF62", a2="B4F000", d1="1E2C0B", d2="050B02", tint="E4F9B4"),
    "green":  dict(a1="6DF5AE", a2="10C46C", d1="08281A", d2="020C07", tint="CDF5DF"),
    "blue":   dict(a1="86CCFF", a2="2C8DFF", d1="0B1F3A", d2="030915", tint="D3E7FF"),
    "orange": dict(a1="FFB070", a2="FF6A1A", d1="2E1608", d2="0E0501", tint="FFE0CB"),
    "pink":   dict(a1="FFA6CD", a2="FF4C8F", d1="300D20", d2="0F0308", tint="FFDCE9"),
}.items()}
def brand(col):
    """A full theme from one brand colour, lightened if it would be unreadable on the dark panels."""
    try: c = np.array(hexc(col), float); assert len(col.lstrip("#")) == 6
    except (ValueError, AssertionError): raise SystemExit(f"accent '{col}' should look like #1FA2FF")
    lum = lambda v: float(np.dot((v / 255) ** 2.2, (.2126, .7152, .0722)))
    if lum(c) < .20: c = c * min(255 / max(c.max(), 1), (.20 / max(lum(c), 1e-4)) ** (1 / 2.2))      # brighter first, so it keeps its hue
    while lum(c) < .20: c = c + (255 - c) * .06
    mix = lambda a, b, p: tuple(int(x) for x in a * (1 - p) + np.array(b, float) * p)
    base = np.array(hexc(col), float)
    return dict(a1=mix(c, (255,) * 3, .34), a2=mix(c, (0,) * 3, 0), d1=mix(base, (8, 8, 10), .82), d2=mix(base, (4, 4, 6), .95), tint=mix(c, (255,) * 3, .74))


NEG = (hexc("FF7A85"), hexc("F5304A"))
WHITE, INK = (255, 255, 255), (18, 20, 14)

# ---------- easing ----------
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def out3(p): p = clamp(p); return 1 - (1 - p) ** 3
def out5(p): p = clamp(p); return 1 - (1 - p) ** 5
def inout(p): p = clamp(p); return p * p * (3 - 2 * p)
def back(p, k=1.5): p = clamp(p) - 1; return 1 + (k + 1) * p ** 3 + k * p * p
def lerp(a, b, p): return a + (b - a) * p

# ---------- fonts ----------
RAQM = features.check("raqm") and not os.environ.get("BANGLA_REEL_HB")      # Windows and macOS builds of Pillow usually lack it

class HBFont:
    """Bangla shaping with HarfBuzz and outlines drawn by resvg: the same result wherever Pillow cannot shape text."""
    def __init__(self, path, size, axes=None):
        try: import uharfbuzz as hb, resvg_py                      # noqa: F401
        except ImportError: raise SystemExit("Bangla text needs uharfbuzz and resvg-py: run scripts/setup.sh")
        self.hb, self.size = hb, size; self.face = hb.Face(hb.Blob.from_file_path(str(path))); self.f = hb.Font(self.face); self.k = size / self.face.upem
        if axes: self.f.set_variations(axes)
    def shape(self, text):
        b = self.hb.Buffer(); b.add_str(text); b.guess_segment_properties(); self.hb.shape(self.f, b); x, o = 0, []
        for i, p in zip(b.glyph_infos, b.glyph_positions): o.append((i.codepoint, x + p.x_offset, p.y_offset)); x += p.x_advance
        return o, x
    def getlength(self, text): return self.shape(text)[1] * self.k
    def getbbox(self, text, anchor="ls", stroke_width=0):
        g, _ = self.shape(text); X, Y = [], []
        for c, x, y in g:
            e = self.f.get_glyph_extents(c)
            if e and e.width: X += [x + e.x_bearing, x + e.x_bearing + e.width]; Y += [-(y + e.y_bearing), -(y + e.y_bearing + e.height)]
        if not X: return 0, 0, 0, 0
        return math.floor(min(X) * self.k) - stroke_width, math.floor(min(Y) * self.k) - stroke_width, math.ceil(max(X) * self.k) + stroke_width, math.ceil(max(Y) * self.k) + stroke_width
    def mask(self, text, w, h, ox, oy, stroke_width=0):
        import resvg_py
        d = []; fn = self.hb.DrawFuncs(); at = [0, 0]; P = lambda x, y: f"{ox + (at[0] + x) * self.k:.2f} {oy - (at[1] + y) * self.k:.2f}"
        fn.set_move_to_func(lambda x, y, u: d.append("M" + P(x, y))); fn.set_line_to_func(lambda x, y, u: d.append("L" + P(x, y))); fn.set_close_path_func(lambda u: d.append("Z"))
        fn.set_quadratic_to_func(lambda a, b, x, y, u: d.append(f"Q{P(a, b)} {P(x, y)}")); fn.set_cubic_to_func(lambda a, b, c, e, x, y, u: d.append(f"C{P(a, b)} {P(c, e)} {P(x, y)}"))
        for c, x, y in self.shape(text)[0]: at[:] = x, y; self.f.draw_glyph(c, fn, None)
        st = f' stroke="#fff" stroke-width="{2 * stroke_width}" stroke-linejoin="round"' if stroke_width else ""
        png = resvg_py.svg_to_bytes(svg_string=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><path fill="#fff"{st} d="%s"/></svg>' % "".join(d), skip_system_fonts=True)
        return cv2.imdecode(np.frombuffer(bytes(png), np.uint8), cv2.IMREAD_UNCHANGED)[..., 3]


HERO_FONT = "anek"
DESIGNS, BACKGROUNDS = ("glow", "solid", "outline", "offset", "soft"), ("wash", "plain", "grid", "dots", "rays", "waves", "rings")
ICON_STYLES, MOTIONS = ("fill", "line", "thin", "duotone"), ("flip", "rise", "pop", "swing", "drop")
LOOK = dict(design="glow", background="wash", icon_style="fill", motion="flip")
ASSETS = Path(".")          # the job folder: where a plan's own drawings live

@functools.lru_cache(512)
def font(kind, size):
    """kind: light | regular | bold | hero | icon"""
    size = int(round(size))
    if kind == "icon":
        return ImageFont.truetype(str(ICONS / {"fill": "Phosphor-Fill.ttf", "line": "Phosphor-Bold.ttf", "thin": "Phosphor.ttf", "duotone": "Phosphor-Duotone.ttf"}[LOOK["icon_style"]]), size)
    if kind == "hero":
        name, axes = {"anek": ("AnekBangla.ttf", {b"wght": 800, b"wdth": 100}),
                      "baloo": ("BalooDa2.ttf", {b"wght": 800}),
                      "hind": ("HindSiliguri-Bold.ttf", None)}[HERO_FONT]
        if not RAQM: return HBFont(FONTS / name, size, axes and {k.decode(): v for k, v in axes.items()})
        f = ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.RAQM)
        if axes:
            vals = []
            for ax in f.get_variation_axes():
                n = ax["name"]; n = n if isinstance(n, bytes) else n.encode()
                vals.append(axes[b"wdth"] if b"idth" in n else axes[b"wght"])
            f.set_variation_by_axes(vals)
        return f
    fn = {"light": "Light", "regular": "Regular", "bold": "Bold", "semi": "SemiBold"}[kind]
    if not RAQM: return HBFont(FONTS / f"HindSiliguri-{fn}.ttf", size)
    return ImageFont.truetype(str(FONTS / f"HindSiliguri-{fn}.ttf"), size, layout_engine=ImageFont.Layout.RAQM)

ICON_CODES = json.loads((ICONS / "icons.json").read_text(encoding="utf-8")); DUO = json.loads((ICONS / "duotone.json").read_text(encoding="utf-8"))

# ---------- sprites ----------
class Sprite:
    """Premultiplied RGBA uint8 image; (ox, oy) is the anchor inside it."""
    __slots__ = ("im", "ox", "oy", "_b")
    def __init__(self, im, ox, oy): self.im, self.ox, self.oy, self._b = im, ox, oy, {}
    def blurred(self, s):
        k = round(s)
        if k < 1: return self.im
        if k not in self._b: self._b[k] = cv2.GaussianBlur(self.im, (0, 0), k)
        return self._b[k]


def premul(rgb, a):
    """rgb: colour tuple or HxWx3 uint8; a: HxW float 0..1"""
    out = np.empty(a.shape + (4,), np.uint8)
    out[..., :3] = (np.asarray(rgb, np.float32) * a[..., None]).astype(np.uint8)
    out[..., 3] = (a * 255).astype(np.uint8)
    return out


def over(dst, src, alpha=1.0):
    """src-over on two same-size arrays (dst RGB or premultiplied RGBA), in place."""
    if alpha <= 0.003: return
    if alpha < 0.997: src = cv2.convertScaleAbs(src, alpha=alpha)
    a = src[:, :, 3]
    n = dst.shape[2]
    inv = cv2.merge([255 - a] * n)
    dst[:] = cv2.add(cv2.multiply(dst, inv, scale=1 / 255), src[:, :, :n])


def paste(dst, im, x, y, alpha=1.0):
    h, w = im.shape[:2]; X, Y = dst.shape[1], dst.shape[0]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, X), min(y + h, Y)
    if x1 > x0 and y1 > y0:
        over(dst[y0:y1, x0:x1], im[y0 - y:y1 - y, x0 - x:x1 - x], alpha)


def draw(dst, spr, x, y, s=1.0, alpha=1.0, blur=0.0, rot=0.0, rx=0.0, ry=0.0):
    """Place a sprite's anchor at x,y. rx/ry tilt in 3D (degrees)."""
    if alpha <= 0.003 or s <= 0.01: return
    im = spr.blurred(blur)
    if s == 1 and not (rot or rx or ry) and abs(x - round(x)) < .02 and abs(y - round(y)) < .02:
        return paste(dst, im, int(round(x - spr.ox)), int(round(y - spr.oy)), alpha)
    h, w = im.shape[:2]
    c = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32) - (spr.ox, spr.oy)
    r, a, b = map(math.radians, (rot, rx, ry))
    X, Y = c[:, 0] * s, c[:, 1] * s
    X, Y = X * math.cos(r) - Y * math.sin(r), X * math.sin(r) + Y * math.cos(r)
    Z = Y * math.sin(a); Y = Y * math.cos(a)
    Z = Z + X * math.sin(b); X = X * math.cos(b)
    k = 1700 / (1700 + Z)
    q = np.stack([X * k + x, Y * k + y], 1).astype(np.float32)
    x0, y0 = np.floor(q.min(0)).astype(int) - 1; x1, y1 = np.ceil(q.max(0)).astype(int) + 1
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, dst.shape[1]), min(y1, dst.shape[0])
    if x1 <= x0 or y1 <= y0: return
    src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    q -= (x0, y0)
    interp = cv2.INTER_AREA if s < .5 else cv2.INTER_LINEAR
    if rx or ry:
        o = cv2.warpPerspective(im, cv2.getPerspectiveTransform(src, q), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    else:
        o = cv2.warpAffine(im, cv2.getAffineTransform(src[:3], q[:3]), (x1 - x0, y1 - y0), flags=interp)
    over(dst[y0:y1, x0:x1], o, alpha)


def rr_mask(w, h, r, pad=0):
    """Antialiased rounded-rectangle coverage, exact from its distance field."""
    ys, xs = np.mgrid[0:h + 2 * pad, 0:w + 2 * pad].astype(np.float32)
    qx = np.abs(xs + .5 - pad - w / 2) - (w / 2 - r); qy = np.abs(ys + .5 - pad - h / 2) - (h / 2 - r)
    d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    return np.clip(.5 - d, 0, 1), d


def vgrad(h, w, c1, c2):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    return np.broadcast_to(np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t, (h, w, 3)).copy()


@functools.lru_cache(256)
def box(w, h, r, c1, c2=None, border=None, bw=2, shadow=.35, glow=None):
    """Rounded panel with soft drop shadow; anchor = centre."""
    w, h = int(w), int(h); r = min(r, w / 2, h / 2)
    pad = 70 if shadow else 4
    m, d = rr_mask(w, h, r, pad)
    col = vgrad(h + 2 * pad, w + 2 * pad, c1, c2 or c1)
    if glow:                                    # accent light inside the panel
        ys, xs = np.mgrid[0:col.shape[0], 0:col.shape[1]].astype(np.float32)
        g = np.exp(-(((xs - pad - w * .5) / (w * .42)) ** 2 + ((ys - pad - h * .52) / (h * .42)) ** 2))
        col += np.array(glow, np.float32) * (g * .30)[..., None]
    if border:
        b = np.clip(bw - np.abs(d + bw / 2) + .5 - bw / 2, 0, 1)[..., None]
        col = col * (1 - b) + np.array(border, np.float32) * b
    im = premul(np.clip(col, 0, 255), m)
    if shadow:
        sh = cv2.GaussianBlur(np.roll(m, 22, 0), (0, 0), 20) * shadow
        out = premul((0, 0, 0), sh); over(out, im); im = out
    return Sprite(im, pad + w / 2, pad + h / 2)


@functools.lru_cache(2048)
def word(text, kind, size, c1, c2=None, shadow=0.0, stroke=0):
    """One shaped word. Anchor = baseline-left, so words line up by advance width."""
    f = font(kind, size); pad = 46
    x0, y0, x1, y1 = f.getbbox(text, anchor="ls", stroke_width=stroke)
    w, h = int(math.ceil(x1 - x0)) + 2 * pad, int(math.ceil(y1 - y0)) + 2 * pad
    ox, oy = pad - math.floor(x0), pad - math.floor(y0)
    if isinstance(f, HBFont): L = f.mask(text, w, h, ox, oy, stroke)
    else: L = Image.new("L", (w, h)); ImageDraw.Draw(L).text((ox, oy), text, font=f, fill=255, anchor="ls", stroke_width=stroke)
    a = np.asarray(L, np.float32) / 255
    if c2:
        t = np.clip((np.arange(h, dtype=np.float32) - (oy - .72 * size)) / (.8 * size), 0, 1)[:, None, None]
        col = np.broadcast_to(np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t, (h, w, 3))
    else: col = c1
    im = premul(col, a)
    if shadow:
        sh = np.clip(cv2.GaussianBlur(np.roll(a, 4, 0), (0, 0), 9) * 1.5, 0, 1) * shadow
        out = premul((0, 0, 0), sh); over(out, im); im = out
    return Sprite(im, ox, oy)


@functools.lru_cache(256)
def icon(name, size, c1, c2=None, glow=0.0):
    """Filled icon, anchor = centre."""
    if name.endswith(".svg"): return svg(name, size, c1, c2 or c1, glow)
    f = font("icon", size); pad = int(size * .35) if glow else 6; under = None
    if LOOK["icon_style"] == "duotone" and len(DUO.get(name, [])) == 2: under, g = map(chr, DUO[name])
    else: g = chr(DUO[name][-1] if LOOK["icon_style"] == "duotone" and name in DUO else ICON_CODES[name])
    x0, y0, x1, y1 = f.getbbox(g)
    w, h = int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad
    L = Image.new("L", (w, h)); ImageDraw.Draw(L).text((pad - x0, pad - y0), g, font=f, fill=255)
    a = np.asarray(L, np.float32) / 255
    if under:
        U = Image.new("L", (w, h)); ImageDraw.Draw(U).text((pad - x0, pad - y0), under, font=f, fill=255); a = np.maximum(a, np.asarray(U, np.float32) / 255 * .32)
    im = premul(np.clip(vgrad(h, w, c1, c2 or c1), 0, 255), a)
    if glow:
        out = premul(c2 or c1, np.clip(cv2.GaussianBlur(a, (0, 0), size * .11) * glow, 0, 1)); over(out, im); im = out
    return Sprite(im, w / 2, h / 2)


@functools.lru_cache(256)
def svg(src, size, c1=(255, 255, 255), c2=None, glow=0.0, pivot="center"):
    """A drawing made for this video: an .svg file in the job folder, or inline markup. `size` = width in pixels.
    Colours a1 a2 dark light neg can be written {{a1}} and follow the theme."""
    try: import resvg_py
    except ImportError: raise SystemExit("Own drawings need resvg: pip install resvg-py")
    if src.lstrip().startswith("<"): t = src
    else:
        p = Path(src) if Path(src).is_absolute() else ASSETS / src
        if not p.exists(): raise SystemExit(f"drawing not found: {p}")
        t = p.read_text(encoding="utf-8")
    hx = lambda c: "#%02x%02x%02x" % tuple(int(v) for v in c)
    for k, v in dict(a1=c1, a2=c2 or c1, dark=INK, light=WHITE, neg=NEG[1]).items(): t = t.replace("{{%s}}" % k, hx(v))
    try: png = resvg_py.svg_to_bytes(svg_string=t.replace("currentColor", hx(c1)), width=int(size), skip_system_fonts=True)
    except Exception as e: raise SystemExit(f"bad SVG {src[:60]}: {e}")
    im = cv2.imdecode(np.frombuffer(bytes(png), np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or im.ndim != 3 or im.shape[2] != 4: raise SystemExit(f"bad SVG {src[:60]}: nothing drawn")
    pad = int(size * .3) if glow else 4; im = cv2.copyMakeBorder(cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA), pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    a = im[..., 3].astype(np.float32) / 255; im = premul(im[..., :3], a)
    if glow: o = premul(c2 or c1, np.clip(cv2.GaussianBlur(a, (0, 0), size * .09) * glow * .7, 0, 1)); over(o, im); im = o
    h, w = im.shape[:2]; px, py = dict(center=(.5, .5), top=(.5, 0), bottom=(.5, 1), left=(0, .5), right=(1, .5))[pivot]
    return Sprite(im, pad + (w - 2 * pad) * px, pad + (h - 2 * pad) * py)


def panel(th, w, h, r=46):
    """Dark content panel in the video's own design."""
    w, h = int(w), int(h); d = LOOK["design"]; edge = tuple(int(c * 1.5 + 8) for c in th["d1"])
    if d == "solid": return box(w, h, min(r, 20), th["d1"], None, None, 2, .5)
    if d == "outline": return box(w, h, min(r, 12), th["d2"], None, th["a2"], 5, .3)
    if d == "soft": return box(w, h, int(r * 1.9), tuple(int(a * .78 + b * .22) for a, b in zip(th["d1"], th["a2"])), th["d1"], None, 2, .35)
    if d == "offset": return offset_box(w, h, min(r, 14), th["d1"], th["a2"])
    return box(w, h, r, th["d1"], th["d2"], edge, 2, .42)


@functools.lru_cache(64)
def offset_box(w, h, r, fill, acc, off=16):
    """Flat card with a hard coloured edge behind it."""
    a, b = box(w, h, r, acc, None, None, 2, 0), box(w, h, r, fill, None, None, 2, 0); H0, W0 = a.im.shape[:2]
    im = np.zeros((H0 + off, W0 + off, 4), np.uint8); im[off:, off:] = a.im; over(im[:H0, :W0], b.im); return Sprite(im, b.ox, b.oy)


def pattern(img, col, k, dark):
    """Quiet background pattern, blended into a full frame."""
    m = np.zeros((H, W), np.uint8); L = cv2.LINE_AA
    if k == "grid":
        for x in range(0, W + 1, 90): cv2.line(m, (x, 0), (x, H), 255, 2)
        for y in range(0, H + 1, 90): cv2.line(m, (0, y), (W, y), 255, 2)
    elif k == "dots":
        for y in range(36, H, 72):
            for x in range(36, W, 72): cv2.circle(m, (x, y), 5, 255, -1, L)
    elif k == "rays":
        for i in range(0, 360, 20): cv2.fillPoly(m, [np.int32([(W / 2, H * .46)] + [(W / 2 + 2400 * math.cos(math.radians(i + d)), H * .46 + 2400 * math.sin(math.radians(i + d))) for d in (0, 10)])], 150, L)
    elif k == "waves":
        x = np.arange(0, W + 20, 20)
        for j in range(-1, 30): cv2.polylines(m, [np.int32(np.stack([x, j * 70 + 26 * np.sin(x / 150 + j * .55)], 1))], False, 255, 3, L)
    elif k == "rings":
        for r in range(140, 1700, 130): cv2.circle(m, (W, 0), r, 255, 3, L)
    else: return img
    f = (.13 if dark else .20) * (m.astype(np.float32) / 255)[..., None]; return np.clip(img * (1 - f) + np.array(col, np.float32) * f, 0, 255).astype(np.uint8)


def image_sprite(rgba_or_rgb, w, h, r, border=None, bw=5, shadow=.35, contain=False):
    """Picture cropped to cover w×h with rounded corners; anchor = centre."""
    a = rgba_or_rgb; ih, iw = a.shape[:2]
    if contain:
        k = min(w / iw, h / ih); a = cv2.resize(a, (int(iw * k), int(ih * k)), interpolation=cv2.INTER_AREA)
        al = a[..., 3].astype(np.float32) / 255 if a.shape[2] == 4 else np.ones(a.shape[:2], np.float32)
        return Sprite(premul(a[..., :3], al), a.shape[1] / 2, a.shape[0] / 2)
    k = max(w / iw, h / ih); a = cv2.resize(a, (math.ceil(iw * k), math.ceil(ih * k)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    y, x = (a.shape[0] - h) // 2, (a.shape[1] - w) // 2
    return framed(w, h, r, border, bw, shadow)(a[y:y + h, x:x + w, :3])


@functools.lru_cache(32)
def framed(w, h, r, border=None, bw=5, shadow=.35):
    """Returns f(rgb w×h) -> Sprite. Mask, border and shadow are built once, so it is cheap for live video."""
    base = box(w, h, r, (0, 0, 0), None, border, bw, shadow)
    pad = int(base.ox - w / 2)
    m, d = rr_mask(w, h, r)
    if border: m = m * np.clip(-(d + bw) + .5, 0, 1)
    m3 = cv2.merge([(m * 255).astype(np.uint8)] * 3); inv = 255 - m3
    under = cv2.multiply(base.im[pad:pad + h, pad:pad + w, :3], inv, scale=1 / 255)
    def f(rgb):
        im = base.im.copy()
        im[pad:pad + h, pad:pad + w, :3] = cv2.add(under, cv2.multiply(rgb, m3, scale=1 / 255))
        return Sprite(im, base.ox, base.oy)
    return f


@functools.lru_cache(8)
def light_bg(tint):
    ys, xs = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32); xs /= W / 4; ys /= H / 4
    g = np.exp(-((xs / .9) ** 2 + (ys / .32) ** 2)) * .95 + np.exp(-(((ys - 1.02) / .30) ** 2)) * .75
    g = np.clip(g, 0, 1)[..., None]
    c = np.array((254, 254, 251), np.float32) * (1 - g) + np.array(tint, np.float32) * g
    c = cv2.resize(c, (W, H), interpolation=cv2.INTER_CUBIC)
    c += np.random.default_rng(1).normal(0, .8, (H, W, 1)).astype(np.float32)      # dither: no banding
    return np.clip(c, 0, 255).astype(np.uint8)


@functools.lru_cache(8)
def backdrop(tint, d1, d2, acc, dark):
    b = dark_bg(d1, d2) if dark else light_bg(tint)
    if not dark and LOOK["background"] != "wash": b = np.full((H, W, 3), tuple(int(v * .45 + 254 * .55) for v in tint), np.uint8)
    return pattern(b, acc, LOOK["background"], dark)


@functools.lru_cache(8)
def dark_bg(d1, d2):
    c = vgrad(H, W, d1, d2) + np.random.default_rng(1).normal(0, .8, (H, W, 1)).astype(np.float32)
    return np.clip(c, 0, 255).astype(np.uint8)


def zoom(img, s, cx, cy, dx=0, dy=0):
    """Scale a full frame about cx,cy, never showing an edge when s>=1 and dx=dy=0."""
    if abs(s - 1) < 1e-4 and not dx and not dy: return img.copy()
    M = np.float32([[s, 0, cx * (1 - s) + dx], [0, s, cy * (1 - s) + dy]])
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def polyline(dst, pts, col, th=3, p=1.0, dash=0):
    """Antialiased path drawn up to fraction p of its length."""
    pts = np.asarray(pts, np.float32)
    if p <= 0 or len(pts) < 2: return pts[0] if len(pts) else None
    seg = np.hypot(*np.diff(pts, axis=0).T); cum = np.r_[0, np.cumsum(seg)]; L = cum[-1] * clamp(p)
    at = lambda s: np.array([np.interp(s, cum, pts[:, 0]), np.interp(s, cum, pts[:, 1])])
    def stroke(a, b):
        q = np.array([at(a)] + [pts[i] for i in range(len(pts)) if a < cum[i] < b] + [at(b)])
        cv2.polylines(dst, [np.round(q * 16).astype(np.int32)], False, col, th, cv2.LINE_AA, 4)
    if dash:
        s = 0
        while s < L: stroke(s, min(s + dash, L)); s += dash * 2
    else: stroke(0, L)
    return at(L)


def disc(dst, x, y, r, col, th=-1):
    cv2.circle(dst, (int(round(x * 16)), int(round(y * 16))), int(round(r * 16)), col, th, cv2.LINE_AA, 4)


def tick(dst, x, y, s, yes, col):
    """Hand-drawn check or cross, s = half size."""
    if s < 1: return
    L = [[(-.85, .05), (-.25, .62), (.85, -.6)]] if yes else [[(-.65, -.65), (.65, .65)], [(.65, -.65), (-.65, .65)]]
    for l in L: polyline(dst, [(x + a * s, y + b * s) for a, b in l], col, max(2, int(s * .42)))


def bn_digits(s): return str(s).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
