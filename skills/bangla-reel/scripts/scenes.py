"""Scene types. Each draws one 1080x1920 frame as a pure function of absolute time."""
from kinetic import *

SCENES = {}
def scene(cls): SCENES[cls.__name__.lower()] = cls; return cls

ACC2 = lambda th: (tuple(int(c * .5) for c in th["a2"]))

class Scene:
    video = False
    def __init__(self, spec, ctx):
        self.s, self.c, self.th = spec, ctx, ctx.th
        self.start, self.end = spec["start"], spec["end"]
        self.timer = Timer(ctx.words, self.start, self.end)
        self.ev = []                       # (time, sound, gain)
        self.warn = []
        s = self.s
        if self.c.anim and "anim" not in s: s = self.s = dict(s, anim=self.c.anim)
        self.build()
        self.art = Art(s["art"], self) if s.get("art") else None
    def render(self, t, fi, frame):
        img = self.draw(t, fi, frame)
        if self.art: self.art.draw(img, t)
        return img
    def build(self): pass
    def fade(self, t): return clamp((self.end - t) / .13) if t < self.end else 0.0
    def sfx(self, t, n, g=1.0): self.ev.append((t, n, g))
    def bg(self):
        return backdrop(self.th["tint"], self.th["d1"], self.th["d2"], self.th["a2"], self.s.get("bg") == "dark").copy()
    @property
    def on(self): return "dark" if self.s.get("bg") == "dark" else "light"
    def cam(self, img, t, amt=.03):
        """Slow push-in so graphic scenes never sit still."""
        return zoom(img, 1 + amt * inout((t - self.start) / max(self.end - self.start, .1)), W / 2, H / 2)
    def appear(self, t, t0, d=.5): return (t - t0) / d
    def icon_ok(self, n):
        if n in ICON_CODES or n.endswith(".svg"): return n
        near = difflib.get_close_matches(n, ICON_CODES, 4, .5)
        self.warn.append(f"icon '{n}' does not exist; close: {near or 'run: python scripts/icons.py WORD'}")
        return "star"
    def head_crop(self, w, h, scale=1.0):
        """Fixed crop box around the speaker's head for this scene, aspect w:h."""
        x, top, hh = self.c.head(self.start, self.end)
        f = self.s.get("focus")                    # [centre x, centre y, width] in 1080x1920 pixels
        if f: cx, cy, cw = f; ch = cw * h / w
        else:
            cw = clamp(hh * 2.05 * scale * max(1, w / h), 420, W); ch = cw * h / w
            y0 = top - hh * (.12 if w > h * 1.3 else .32); y0 = max(y0, min(top - 25, top + hh * 1.12 - ch)); cx, cy = x, y0 + ch / 2      # keep the chin in when the face is large
        if ch > H: ch, cw = H, H * w / h
        x0, y0 = clamp(cx - cw / 2, 0, W - cw), clamp(cy - ch / 2, 0, H - ch)
        return int(x0), int(y0), int(cw), int(ch)
    def crop(self, frame, bx, w, h):
        x, y, cw, ch = bx
        return cv2.resize(frame[y:y + ch, x:x + cw], (w, h), interpolation=cv2.INTER_AREA if cw > w else cv2.INTER_CUBIC)

class Art:
    """Drawings made for this video, moving on their own. See references/art.md."""
    def __init__(self, layers, sc):
        self.L, th = [], sc.th
        for n, l in enumerate(layers):
            src = l.get("svg") or l.get("icon") or sc.warn.append(f"art layer {n+1}: needs svg or icon") or "star"
            if "svg" not in l: src = sc.icon_ok(src)
            at = l.get("at", 0); at = sc.start + float(at) if isinstance(at, (int, float)) else sc.timer.at(at)      # seconds into the scene, or the spoken word it lands on
            sw = l.get("swarm"); c = NEG if l.get("negative") else (th["a1"], th["a2"]); rng = np.random.default_rng(l.get("seed", n + 1)); size = float(l.get("size", 400))
            mk = lambda z: svg(src, int(z), c[0], c[1], float(l.get("glow", 0)), l.get("pivot", "center")) if "svg" in l else icon(src, int(z), c[0], c[1], float(l.get("glow", 0)))
            if sw:
                x0, y0, x1, y1 = sw.get("area", [0, 0, W, H]); lo, hi = sw.get("size", [size * .5, size]); sz = [int(lo + (hi - lo) * i / 3) for i in range(4)]; sp = [mk(z) for z in sz]
                it = [(rng.uniform(x0, x1), rng.uniform(y0, y1), sp[k], sz[k] / max(hi, 1), rng.uniform(0, 6.28)) for k in rng.integers(0, 4, int(clamp(sw.get("n", 12), 1, 60)))]
            else: it = None
            self.L.append(dict(l, _at=at, _spr=None if sw else mk(size), _it=it, _z=size)); 
            if l.get("sfx", "pop") and l.get("sfx") != "none": sc.sfx(at, l.get("sfx", "pop"), .7)
    @staticmethod
    def keys(ks, t):
        """[{t, x, y, scale, rot, alpha}] eased between neighbours; a missing field keeps its last value."""
        o = {}
        for f in ("x", "y", "scale", "rot", "alpha"):
            v = [(float(k["t"]), float(k[f])) for k in ks if f in k]
            if not v: continue
            i = next((i for i, a in enumerate(v) if a[0] > t), len(v))
            o[f] = v[0][1] if i == 0 else v[-1][1] if i == len(v) else lerp(v[i - 1][1], v[i][1], inout((t - v[i - 1][0]) / max(v[i][0] - v[i - 1][0], 1e-3)))
        return o
    @staticmethod
    def loop(k, u, amp, ph=0.0):
        """-> dx, dy, scale, rot, rx, ry"""
        w = 2 * math.pi * u + ph
        return {"float": (0, 16 * amp * math.sin(w * .45), 1, 1.5 * amp * math.sin(w * .3), 0, 0), "swing": (0, 0, 1, 11 * amp * math.sin(w * .6), 0, 0), "spin": (0, 0, 1, 60 * amp * u, 0, 0),
                "pulse": (0, 0, 1 + .07 * amp * max(0, math.sin(w * 1.1)) ** 3, 0, 0, 0), "shake": (5 * amp * math.sin(w * 7.3), 4 * amp * math.sin(w * 9.1), 1, 1.6 * amp * math.sin(w * 8), 0, 0),
                "flap": (0, 0, 1, 0, 58 * math.sin(w * 2.6 * amp), 0), "turn": (0, 0, 1, 0, 0, 40 * amp * math.sin(w * .35)), "drift": (40 * amp * math.sin(w * .16), 14 * amp * math.sin(w * .27), 1, 0, 0, 0)}.get(k, (0, 0, 1, 0, 0, 0))
    def draw(self, img, t):
        for l in self.L:
            u = t - l["_at"]; 
            if u <= 0: continue
            q = u / .5; e = out5(q); en = l.get("enter", "pop"); al = clamp(q * 2.5) * float(l.get("alpha", 1)); 
            if "leave" in l: al *= 1 - inout((u - float(l["leave"])) / .35)
            sc, dx, dy, ro = {"pop": (lerp(.2, 1, back(q, 2.2)), 0, 0, 0), "rise": (1, 0, lerp(220, 0, e), 0), "drop": (1, 0, lerp(-320, 0, back(q, 1.4)), 0), "left": (1, lerp(-500, 0, e), 0, 0), "right": (1, lerp(500, 0, e), 0, 0),
                              "spin": (lerp(.2, 1, e), 0, 0, lerp(-200, 0, e)), "zoom": (lerp(2.2, 1, e), 0, 0, 0)}.get(en, (1, 0, 0, 0))
            k = self.keys(l.get("keys", []), u); x, y = k.get("x", l.get("x", W / 2)), k.get("y", l.get("y", H * .42)); sc *= k.get("scale", 1); ro += k.get("rot", l.get("rot", 0)); al *= k.get("alpha", 1); amp = float(l.get("amount", 1))
            if l["_it"]:
                sw = l["swarm"]; x0, y0, x1, y1 = sw.get("area", [0, 0, W, H]); vx, vy = sw.get("vx", 0), sw.get("vy", 0)
                for px, py, sp, z, ph in l["_it"]:
                    xx = (px + vx * z * u - x0) % max(x1 - x0, 1) + x0; yy = (py + vy * z * u - y0) % max(y1 - y0, 1) + y0; a, b, s2, r2, rx, ry = self.loop(l.get("loop"), u * (.8 + .4 * z), amp, ph)
                    edge = min(1.0, (xx - x0) / 60 if vx else 1, (x1 - xx) / 60 if vx else 1, (yy - y0) / 60 if vy else 1, (y1 - yy) / 60 if vy else 1)
                    draw(img, sp, xx + a, yy + b, s2 * min(sc, 1.2), al * max(edge, 0), rot=ro + r2 + (l.get("scatter", 0) * math.sin(ph * 3)), rx=rx, ry=ry)
                continue
            a, b, s2, r2, rx, ry = self.loop(l.get("loop"), u, amp); sp = l["_spr"]
            if en == "draw" and q < 2:                                     # wiped in from the left, like ink
                w = max(2, int(sp.im.shape[1] * inout(q / 2))); im = sp.im.copy(); im[:, w:] = 0; sp = Sprite(im, sp.ox, sp.oy); al = float(l.get("alpha", 1))
            draw(img, sp, x + dx + a, y + dy + b, sc * s2, al, blur=lerp(9, 0, e) if en == "zoom" and q < 1 else 0, rot=ro + r2, rx=rx, ry=ry)

@scene
class Artwork(Scene):
    """A scene built only from drawings made for this video (`art` layers), with optional text."""
    def build(self):
        s = self.s; self.k = None; self.sfx(self.start, "whoosh", .6)
        if s.get("text"):
            self.k = Kinetic(s["text"], self.timer, self.th, width=880, small=74, hero=176, on=self.on, align=s.get("align", "center"), anim=s.get("anim", "blur"), plain="semi")
            self.y = s.get("y", 200 if s.get("pos") == "top" else min(1230, 1540 - self.k.h))
            for t in self.k.hero_times: self.sfx(t, "hit", .5)
        if not s.get("art"): self.warn.append("artwork has no `art` layers")
    def draw(self, t, fi, frame):
        img = self.bg()
        if self.k: self.k.draw(img, (W - self.k.w) / 2 if self.s.get("align", "center") == "center" else 92, self.y, t)
        return img

@scene
class Talk(Scene):
    """Full-screen speaker with kinetic text. pos: auto | top | bottom. text2 = second block at the other end."""
    video = True
    def build(self):
        s = self.s; self.x, self.top, self.hh = self.c.head(self.start, self.end)
        self.z0, self.z1 = s.get("zoom", [1.0, 1.07] if self.c.index % 2 == 0 else [1.08, 1.02])
        mz = max(self.z0, self.z1); self.cy = self.top + self.hh * .6
        self.vis_top = self.cy + (self.top - self.cy) * mz           # highest the head gets on screen
        self.blocks = []
        for i, key in enumerate(("text", "text2")):
            if not s.get(key): continue
            k = dict(on="dark", shadow=.55, anim=s.get("anim", "blur"), heroanim=s.get("hero_anim"), align=s.get("align", "left"))
            b = Kinetic(s[key], self.timer, self.th, **k)
            room = self.vis_top + (38 if b.last_kind == "hero" else 0) - 110
            pos = s.get("pos", "auto") if i == 0 else ("bottom" if self.blocks[0][3] == "top" else "top")
            if pos in ("auto", "top") and b.h > room:                # try smaller before giving up on the top
                b2 = None
                if room > 190:
                    low = .45 if self.top + self.hh * 1.25 > 1180 else .62      # close-up: bottom text would cover the mouth
                    for q in np.arange(.95, low - .01, -.07) if i == 0 else ():      # the hero is width-limited, so step down until it fits
                        self.timer = Timer(self.c.words, self.start, self.end); b2 = Kinetic(s[key], self.timer, self.th, small=72 * max(.68, q), hero=188 * q, **k)
                        if b2.h <= room: break
                if b2 and b2.h <= room: b, pos = b2, "top"
                elif pos == "top": self.warn.append(f"no room above the head ({room:.0f}px): text moved to bottom"); pos = "bottom"
                else: pos = "bottom"
            elif pos == "auto": pos = "top"
            if pos == "top": y = self.vis_top + (38 if b.last_kind == "hero" else -14) - b.h; y = max(110, min(y, 330))
            else: y = min(max(1140, self.top + self.hh * 1.75), 1530 - b.h)
            if "y" in s and i == 0: y = s["y"]
            x = {"left": 92, "center": (W - b.w) / 2}[k["align"]]
            if s.get("align") is None and b.w < 620 and pos == "top" and self.x > 620: x = 92
            self.blocks.append((b, x, y, pos))
            for t in b.hero_times: self.sfx(t, "hit", .55)
            self.sfx(b.t0, "swish", .45)
        self.behind = s.get("behind", True) and self.c.has_matte
        self.icons = [(self.icon_ok(i["name"]), i) for i in s.get("icons", [])]
        for n, i in self.icons: self.sfx(i["at"], "pop")
    def shade(self, img, pos, p):
        g = self.c.shade(pos); return cv2.multiply(img, cv2.convertScaleAbs(255 - g, alpha=p, beta=255 * (1 - p)), scale=1 / 255)
    def draw(self, t, fi, frame):
        p = (t - self.start) / max(self.end - self.start, .1); z = lerp(self.z0, self.z1, inout(p))
        img = zoom(frame, z, self.x, self.cy); f = self.fade(t)
        tops = [b for b in self.blocks if b[3] == "top"]; bots = [b for b in self.blocks if b[3] != "top"]
        if tops:
            clean = img; q = max(out3((t - tops[0][0].t0 + .25) / .5), 0)
            img = self.shade(img, "top", q)
            if self.behind:
                for b, x, y, _ in tops: b.draw(img, x, y, t, f, "hero")
                y1 = min(H, int(max(self.c.shade_h, max(y + b.h + 60 for b, x, y, _ in tops))))
                m = zoom(self.c.matte(fi, frame), z, self.x, self.cy)[:y1]
                m3 = cv2.merge([m] * 3)
                img[:y1] = cv2.add(cv2.multiply(clean[:y1], m3, scale=1 / 255), cv2.multiply(img[:y1], 255 - m3, scale=1 / 255))
                for b, x, y, _ in tops: b.draw(img, x, y, t, f, "rest")
            else:
                for b, x, y, _ in tops: b.draw(img, x, y, t, f)
        for b, x, y, _ in bots:
            img = self.shade(img, "bottom", max(out3((t - b.t0 + .25) / .5), 0)); b.draw(img, x, y, t, f)
        for n, i in self.icons:
            q = (t - i["at"]) / .45
            if q > 0:
                tile = box(190, 190, 44, self.th["d1"], self.th["d2"], ACC2(self.th), 2, .4, self.th["a2"])
                sc = lerp(.3, 1, back(q, 2)); draw(img, tile, i["x"], i["y"], sc, clamp(q * 2) * f)
                draw(img, icon(n, 110, self.th["a1"], self.th["a2"], .8), i["x"], i["y"], sc, clamp(q * 2) * f, rot=4 * math.sin(t * 2.2))
        return img

@scene
class Broll(Scene):
    """Full-screen extra footage with optional text. src, from (seconds into it), box [x,y,w], speed, exposure"""
    def build(self):
        s = self.s; import grade
        self.path = grade.clip(self.c.wd, s["src"], float(s.get("from", 0)), self.end - self.start + .5, s.get("box"), float(s.get("speed", 1)), self.c.look, float(s.get("exposure", 1)))
        self.cap, self.i, self.im = None, -1, None; self.k = None; self.sfx(self.start, "whoosh", .7)
        if s.get("text"):
            self.k = Kinetic(s["text"], self.timer, self.th, on="dark", shadow=.6, anim=s.get("anim", "blur")); self.y = s.get("y", 330 if s.get("pos") == "top" else min(1180, 1530 - self.k.h))
            for t in self.k.hero_times: self.sfx(t, "hit", .55)
        self.z = s.get("zoom", [1.0, 1.08])
    def frame(self, i):
        i = max(0, i)
        if self.cap is None or i < self.i: self.cap = cv2.VideoCapture(str(self.path)); self.i = -1
        while self.i < i:
            ok, f = self.cap.read()
            if not ok: self.i = i; break
            self.i += 1
            if self.i == i or self.im is None: self.im = f[..., ::-1].copy()
        return self.im
    def draw(self, t, fi, frame):
        p = (t - self.start) / max(self.end - self.start, .1); img = zoom(self.frame(fi - round(self.start * FPS)), lerp(*self.z, inout(p)), W / 2, H * .45)
        if self.k:
            g = self.c.shade("top" if self.s.get("pos") == "top" else "bottom"); q = max(out3((t - self.k.t0 + .25) / .5), 0); img = cv2.multiply(img, cv2.convertScaleAbs(255 - g, alpha=q, beta=255 * (1 - q)), scale=1 / 255)
            self.k.draw(img, 92, self.y, t, self.fade(t))
        return img

def dark_panel(th, w, h, r=46): return panel(th, w, h, r)

@scene
class Panel(Scene):
    """Dark card on a light background with kinetic text. Optional icon."""
    def build(self):
        self.k = Kinetic(self.s["text"], self.timer, self.th, width=800, small=70, hero=176, align=self.s.get("align", "left"),
                         anim=self.s.get("anim", "blur"))
        self.ic = self.icon_ok(self.s["icon"]) if self.s.get("icon") else None
        self.ph = max(640, self.k.h + 260) + (190 if self.ic else 0)
        self.p = dark_panel(self.th, 1000, self.ph); self.sfx(self.start, "whoosh", .7)
        for t in self.k.hero_times: self.sfx(t, "hit", .5)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .5; e = out5(q); cy = H * .47
        draw(img, self.p, W / 2, cy + lerp(120, 0, e), lerp(.78, 1, e), clamp(q * 3), rx=lerp(-38, 0, e))
        if q > .5:
            for i in range(3): disc(img, 96 + i * 24, cy - self.ph / 2 + 56, 5, self.th["a1"] if i == int(t * 3) % 3 else ACC2(self.th))
        oy = 0
        if self.ic:
            oy = 190; z = (t - self.start - .2) / .45
            if z > 0: draw(img, icon(self.ic, 150, self.th["a1"], self.th["a2"], .9), W / 2 if self.s.get("align") == "center" else 215, cy - self.ph / 2 + 200, lerp(.4, 1, back(z, 2)), clamp(z * 2))
        x = 140 if self.s.get("align") != "center" else (W - self.k.w) / 2
        self.k.draw(img, x, cy - (self.k.h - oy) / 2, t)
        return self.cam(img, t)

@scene
class Split(Scene):
    """Framed speaker video over a light/dark split, text below."""
    video = True
    def build(self):
        self.k = Kinetic(self.s["text"], self.timer, self.th, width=860, small=68, hero=180, anim=self.s.get("anim", "blur"))
        self.bx = self.head_crop(860, 800, 1.15); self.f = framed(860, 800, 54, self.th["a2"], 5, .4)
        self.sfx(self.start, "whoosh", .8)
        for t in self.k.hero_times: self.sfx(t, "hit", .5)
    def draw(self, t, fi, frame):
        q = (t - self.start) / .55; e = out5(q); img = self.bg(); d = dark_bg(self.th["d1"], self.th["d2"])
        y0 = int(lerp(1180, 800, e)); img[y0:] = d[y0:]
        draw(img, self.f(self.crop(frame, self.bx, 860, 800)), W / 2, lerp(120, 640, e), 1, 1, blur=lerp(10, 0, e) if q < .5 else 0, rx=lerp(30, 0, e))
        r = inout((t - self.start - .35) / .6)
        if r > 0:
            a = np.linspace(-1.0, 1.0, 40); xs = 96 - 46 * np.cos(a * 1.4); ys = 1090 + 200 * a
            e2 = polyline(img, np.stack([xs, ys], 1), self.th["a2"], 3, r)
            if e2 is not None: disc(img, *e2, 8, self.th["a1"])
        self.k.draw(img, 130, 1130, t); return self.cam(img, t)

def icon_card(th, w, h): return panel(th, w, h, 40)

def arrive(e, q):
    """Card entrance of this video -> dx, dy, scale, rot, rx, ry"""
    m = LOOK["motion"]
    if m == "rise": return 0, lerp(170, 0, e), 1, 0, lerp(24, 0, e), 0
    if m == "pop": return 0, 0, lerp(.3, 1, back(q, 2.6)), 0, 0, 0
    if m == "swing": return 0, lerp(-60, 0, e), 1, 16 * math.exp(-4 * clamp(q)) * math.cos(9 * clamp(q)) * (1 - clamp(q)), 0, 0
    if m == "drop": return 0, lerp(-300, 0, back(q, 1.3)), 1, lerp(-9, 0, e), 0, 0
    return 0, 0, lerp(.7, 1, back(q)), 0, 0, lerp(55, 0, e)

class CardSet:
    """Icon cards with label and optional tick/cross badge, drawn at any scale."""
    CW, CH = 330, 400
    def __init__(self, sc, items):
        self.sc, th = sc, sc.th; self.items = []
        self.card = icon_card(th, self.CW, self.CH); d = LOOK["design"]
        self.tile = {"glow": lambda: box(self.CW - 48, 250, 30, th["d1"], th["d2"], ACC2(th), 2, 0, th["a2"]), "soft": lambda: box(232, 232, 116, tuple(int(a * .6 + b * .4) for a, b in zip(th["d1"], th["a2"])), None, None, 2, 0),
                     "solid": lambda: box(self.CW - 48, 250, 12, th["d2"], None, None, 2, 0)}.get(d, lambda: None)()
        for it in items:
            lab = it["label"]; size = 50; f = font("bold", size); wd = f.getlength(lab)
            if wd > self.CW - 40: size = max(30, int(size * (self.CW - 40) / wd)); wd = font("bold", size).getlength(lab)
            t = it["at"] if "at" in it else min(sc.timer.at(w) for w in lab.split())
            c = NEG if it.get("mark") == "no" else (th["a1"], th["a2"])
            self.items.append(dict(t=t, icon=icon(sc.icon_ok(it["icon"]), 168, c[0], c[1], .85), lab=word(lab, "bold", size, WHITE), wd=wd, mark=it.get("mark")))
            sc.sfx(t - .1, "pop", .8)
            if it.get("mark"): sc.sfx(t + .35, "ding" if it["mark"] == "yes" else "buzz", .6)
        # words may resolve out of order when a label is not in the transcript
        for a, b in zip(self.items, self.items[1:]): b["t"] = max(b["t"], a["t"] + .18)
    def draw(self, img, i, x, y, s, t, a=1.0):
        it = self.items[i]; q = (t - it["t"] + .15) / .5
        if q <= 0: return
        e = out5(q); dx, dy, k, ro, rx, ry = arrive(e, q); x, y = x + dx * s, y + dy * s; s2 = s * k; al = clamp(q * 2.5) * a
        draw(img, self.card, x, y, s2, al, rot=ro, rx=rx, ry=ry); ty = y - 51 * s2
        if self.tile: draw(img, self.tile, x, ty, s2, al, rot=ro, rx=rx, ry=ry)
        draw(img, it["icon"], x, ty, s2 * (1 + .025 * math.sin(t * 3 + i)), al, rot=lerp(-14, 0, e) + ro, rx=rx, ry=ry)
        l = (t - it["t"]) / .3
        if l > 0: draw(img, it["lab"], x - it["wd"] / 2 * s2, y + 152 * s2 + lerp(14, 0, out3(l)), s2, clamp(l * 1.5) * a, lerp(9, 0, out3(l)))
        m = (t - it["t"] - .35) / .35
        if it["mark"] and m > 0:
            bx, by, r = x + (self.CW / 2 - 14) * s2, y - (self.CH / 2 - 14) * s2, 40 * s2 * back(m, 2.4)
            disc(img, bx, by, r + 7 * s2, self.sc.th["d2"]); disc(img, bx, by, r, NEG[1] if it["mark"] == "no" else self.sc.th["a1"])
            tick(img, bx, by, r * .48, it["mark"] == "yes", WHITE if it["mark"] == "no" else INK)

@scene
class Cards(Scene):
    """1-4 icon cards arriving one by one; optional `result` text panel they all lead into."""
    def build(self):
        self.cs = CardSet(self, self.s["items"][:4]); self.n = len(self.cs.items)
        if len(self.s["items"]) > 4: self.warn.append("cards shows at most 4 items")
        self.r = None
        if self.s.get("result"):
            self.r = Kinetic(self.s["result"], self.timer, self.th, width=800, small=58, hero=138); self.rt = max(self.r.t0 - .35, self.cs.items[-1]["t"] + .35)
            self.sfx(self.rt, "whoosh", .7)
            for t in self.r.hero_times: self.sfx(t, "hit", .5)
        self.sfx(self.start, "swish", .4)
    def layout(self, k, res):
        """Card centres and scale once k cards are out."""
        cy = 560 if res else H * .46
        if self.n == 4 and k > 2:
            s = 1.12 if not res else .86; dx, dy = 205 * s, 235 * s; c = cy + (60 if res else 0)
            return [(W / 2 + (dx if i % 2 else -dx), c + (dy if i > 1 else -dy)) for i in range(4)], s
        if k == 1: return [(W / 2 + i * 640, cy) for i in range(self.n)], 1.55
        s = {2: 1.3, 3: .89}.get(k, .89); g = (CardSet.CW + 34) * s
        return [(W / 2 + (i - (k - 1) / 2) * g, cy) for i in range(self.n)], s
    def draw(self, t, fi, frame):
        img = self.bg(); pos, s = self.layout(1, False)
        marks = [(it["t"] - .2, i + 1, False) for i, it in enumerate(self.cs.items)][1:] + ([(self.rt - .1, self.n, True)] if self.r else [])
        for t0, k, res in marks:
            p = inout((t - t0) / .45)
            if p > 0:
                q, s2 = self.layout(k, res); pos = [(lerp(a[0], b[0], p), lerp(a[1], b[1], p)) for a, b in zip(pos, q)]; s = lerp(s, s2, p)
        lc = INK if self.on == "light" else WHITE
        if self.n in (2, 3):                                 # dotted arc joining the cards
            for i in range(self.n - 1):
                p = inout((t - self.cs.items[i + 1]["t"] - .1) / .6)
                if p > 0:
                    a, b = pos[i], pos[i + 1]; u = np.linspace(0, 1, 40); top = a[1] - CardSet.CH / 2 * s - 26
                    e = polyline(img, np.stack([lerp(a[0], b[0], u), top - 75 * np.sin(u * math.pi)], 1), lc, 3, p, 7)
                    disc(img, *e, 10, INK); disc(img, *e, 7, self.th["a1"])
        if self.r:
            p = (t - self.rt) / .5; ph = max(400, self.r.h + 170); py = 1230 + (120 if self.n == 4 else 0)
            if p > 0:
                for i in range(self.n if self.n < 4 else 2):
                    j = i if self.n < 4 else i + 2; x0, y0 = pos[j][0], pos[j][1] + CardSet.CH / 2 * s + 8; u = np.linspace(0, 1, 30); y1 = py - ph / 2 - 8
                    xe = W / 2 + (i - ((self.n if self.n < 4 else 2) - 1) / 2) * 34
                    polyline(img, np.stack([lerp(x0, xe, u * u * (3 - 2 * u)), lerp(y0, y1, u)], 1), lc, 3, inout(p * .9))
                e = out5(p); draw(img, dark_panel(self.th, 960, ph), W / 2, py + lerp(110, 0, e), lerp(.85, 1, e), clamp(p * 3), rx=lerp(-30, 0, e))
                self.r.draw(img, (W - self.r.w) / 2, py - self.r.h / 2, t)
        for i in range(self.n): self.cs.draw(img, i, *pos[i], s, t)
        return self.cam(img, t)

@scene
class Circle(Scene):
    """Speaker in an orbiting circle with a row of up to 3 icon cards and an optional closing line."""
    video = True
    def build(self):
        self.cs = CardSet(self, self.s["items"][:3]); self.k = None
        if self.s.get("text"): self.k = Kinetic(self.s["text"], self.timer, self.th, width=900, small=64, hero=120, on=self.on, align="center", plain="semi")
        self.bx = self.head_crop(720, 720, 1.1); self.f = framed(720, 720, 360, self.th["a2"], 6, .3); self.sfx(self.start, "whoosh", .8)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .55; e = out5(q); cx, cy = W / 2, 640
        ring = tuple(int(lerp(a, b, .45)) for a, b in zip(map(float, light_bg(self.th["tint"])[640, 60]), self.th["a2"])) if self.on == "light" else ACC2(self.th)
        for i in range(4): cv2.circle(img, (int(cx), int(cy)), int((392 + i * 26) * e), tuple(map(int, ring)), 1, cv2.LINE_AA)
        draw(img, self.f(self.crop(frame, self.bx, 720, 720)), cx, cy, lerp(.4, 1, back(q, 1.1)), clamp(q * 3))
        for i in range(3):
            a = t * .7 + i * 2.1; r = (430 + i * 18) * e; x, y = cx + r * math.cos(a), cy + r * math.sin(a); disc(img, x, y, 11, INK); disc(img, x, y, 8, self.th["a1"])
        n = len(self.cs.items); g = 340 if n == 3 else 380
        for i in range(n): self.cs.draw(img, i, cx + (i - (n - 1) / 2) * g, 1310, .94 if n == 3 else 1.04, t)
        if self.k: self.k.draw(img, (W - self.k.w) / 2, 1550, t)
        return self.cam(img, t, .02)

@scene
class Timeline(Scene):
    """Up to 5 steps on a dotted line. Item: text (with *accent*), icon?, mark? yes/no"""
    def build(self):
        self.it = []; its = self.s["items"][:5]
        for i in its:
            k = Kinetic(i["text"], self.timer, self.th, width=560 if i.get("icon") else 700, small=62, hero=84, min_hero=60)
            h = max(150, k.h + 84); self.it.append(dict(k=k, h=h, t=max(k.t0 - .18, self.start + .02), icon=self.icon_ok(i["icon"]) if i.get("icon") else None, mark=i.get("mark")))
            self.sfx(self.it[-1]["t"], "pop", .8)
        for a, b in zip(self.it, self.it[1:]): b["t"] = max(b["t"], a["t"] + .2)
    def draw(self, t, fi, frame):
        img = self.bg(); G = 58; lc = INK if self.on == "light" else WHITE
        tot = lambda n: sum(i["h"] for i in self.it[:n]) + G * (n - 1)
        top = H * .46 - tot(1) / 2
        for n in range(2, len(self.it) + 1):
            p = inout((t - self.it[n - 1]["t"] + .1) / .45)
            if p > 0: top = lerp(top, H * .46 - tot(n) / 2, p)
        y = top; mids = []
        for i in self.it: mids.append(y + i["h"] / 2); y += i["h"] + G
        for n in range(1, len(self.it)):
            p = inout((t - self.it[n]["t"]) / .35); polyline(img, [(118, mids[n - 1] + 36), (118, mids[n] - 36)], lc, 4, p, 11)
        for i, m in zip(self.it, mids):
            q = (t - i["t"]) / .45
            if q <= 0: continue
            e = out5(q); al = clamp(q * 2.5); r = back(q, 2.2)
            c = NEG[1] if i["mark"] == "no" else self.th["a1"]
            pulse = clamp((t - i["t"]) / .9); 
            if pulse < 1: cv2.circle(img, (118, int(m)), int(34 + 50 * pulse), c, 2, cv2.LINE_AA)
            disc(img, 118, m, 32 * r, INK); disc(img, 118, m, 28 * r, WHITE); disc(img, 118, m, 20 * r, INK); disc(img, 118, m, 17 * r, c)
            draw(img, panel(self.th, 820, int(i["h"]), 38), 610 + lerp(140, 0, e), m, lerp(.9, 1, e), al)
            i["k"].draw(img, 250, m - i["k"].h / 2, t)
            if i["icon"]:
                z = (t - i["t"] - .2) / .4
                if z > 0:
                    draw(img, box(128, 128, 28, self.th["d1"], self.th["d2"], ACC2(self.th), 2, 0, self.th["a2"]), 925, m, lerp(.5, 1, back(z)), clamp(z * 2))
                    draw(img, icon(i["icon"], 78, *(NEG if i["mark"] == "no" else (self.th["a1"], self.th["a2"])), .8), 925, m, lerp(.4, 1, back(z, 2)), clamp(z * 2))
        return self.cam(img, t, .02)

@scene
class Chart(Scene):
    """Icon stacks growing (or falling) under a curve. columns e.g. [1,2,3,4]"""
    def build(self):
        s = self.s; self.k = Kinetic(s["title"], self.timer, self.th, width=900, small=100, hero=120, on="light" if self.on == "light" else "dark", plain="bold")
        self.k2 = Kinetic(s["box"], self.timer, self.th, width=820, small=92, hero=104) if s.get("box") else None
        self.cols = [int(clamp(c, 0, 6)) for c in s.get("columns", [1, 2, 3, 4])][:6]; c = NEG if s.get("negative") else (self.th["a1"], self.th["a2"])
        self.col = c; self.R = 5 if max(self.cols) > 4 else 4; self.u = 480 / max(max(self.cols), 4)
        self.ic = icon(self.icon_ok(s.get("icon", "coin")), int(self.u * .92), *c, .35)
        self.lab = Kinetic(s["label"], self.timer, self.th, width=800, small=54) if s.get("label") else None
        self.t0 = self.start + .35; self.step = min(.12, (self.end - self.start - 1.2) / max(sum(self.cols), 1))
        self.step = max(self.step, .03); self.sfx(self.start, "whoosh", .7)
        k = 0
        for n in self.cols:
            for _ in range(n): self.sfx(self.t0 + k * self.step + .12, "tick", .5); k += 1
        self.done = self.t0 + k * self.step + .1; self.sfx(self.done, "buzz" if s.get("negative") else "ding", .6)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .5; e = out5(q); py, ph = 1090, 800
        top = 360 if self.k2 else 470; self.k.draw(img, 70, top - self.k.h / 2 - 20, t)
        if self.k2:
            z = (t - self.k2.t0 + .18) / .4
            if z > 0:
                bw, bh = self.k2.w + 96, self.k2.h + 72; draw(img, dark_panel(self.th, bw, bh, 26), 70 + bw / 2, top + self.k.h / 2 + 20 + bh / 2, lerp(.8, 1, back(z)), clamp(z * 2))
                self.k2.draw(img, 118, top + self.k.h / 2 + 56, t)
        draw(img, dark_panel(self.th, 1000, ph), W / 2, py + lerp(130, 0, e), lerp(.85, 1, e), clamp(q * 3), rx=lerp(-34, 0, e))
        if self.lab: self.lab.draw(img, 90, py - ph / 2 + 46, t)
        base = py + ph / 2 - 50; n = len(self.cols); gx = 880 / n; xs = [100 + gx * (i + .5) for i in range(n)]
        g = inout((t - self.t0) / max(self.done - self.t0, .2))
        cv2.line(img, (90, int(base)), (990, int(base)), ACC2(self.th), 2, cv2.LINE_AA)
        if g > 0:
            ys = [base - c * self.u - 62 for c in self.cols]; u = np.linspace(0, 1, 90) * (n - 1); i0 = np.minimum(u.astype(int), n - 2) if n > 1 else u.astype(int)
            fr = u - i0; fr = fr * fr * (3 - 2 * fr); X = np.interp(u, range(n), xs); Y = np.array([lerp(ys[i], ys[min(i + 1, n - 1)], f) for i, f in zip(i0, fr)])
            m = max(2, int(90 * g)); poly = np.r_[np.stack([X[:m], Y[:m]], 1), [[X[m - 1], base], [X[0], base]]]
            a = np.zeros((ph, W), np.uint8); y0 = int(py - ph / 2); cv2.fillPoly(a, [np.int32((poly - (0, y0)) * 16)], 255, cv2.LINE_AA, 4)
            a = (a * np.linspace(.42, .04, ph, dtype=np.float32)[:, None]).astype(np.uint8); over(img[y0:y0 + ph], premul(self.col[1], a.astype(np.float32) / 255))
            polyline(img, np.stack([X, Y], 1), self.col[0], 5, m / 90)
            for i in range(n):
                if X[m - 1] >= xs[i] - 1: disc(img, xs[i], ys[i], 11, self.col[0]); disc(img, xs[i], ys[i], 6, self.th["d2"])
            if t > self.done: r = 1 + .3 * math.sin(t * 6); disc(img, X[-1], Y[-1], 22 * r, self.col[0], 2); disc(img, X[-1], Y[-1], 13, self.col[0])
        k = 0
        for i, c in enumerate(self.cols):
            for j in range(c):
                p = (t - self.t0 - k * self.step) / .32; k += 1
                if p > 0: draw(img, self.ic, xs[i], base - self.u * (j + .5) - lerp(260, 0, out3(p)), 1, clamp(p * 2), lerp(8, 0, out3(p)))
        return self.cam(img, t, .02)

@scene
class People(Scene):
    """"6 of 10 people": a crowd of figures with some picked out. total, value, text, negative"""
    def build(self):
        s = self.s; self.k = Kinetic(s["text"], self.timer, self.th, width=900, small=76, hero=150, on=self.on, align="center", plain="semi")
        self.n, self.v = int(clamp(s.get("total", 10), 2, 20)), int(s["value"]); self.c1 = NEG if s.get("negative") else (self.th["a1"], self.th["a2"])
        self.cols = 5 if self.n in (5, 10, 15, 20) else math.ceil(math.sqrt(self.n * 1.4)); self.sz = min(168, 860 / self.cols * .95)
        self.off, self.hot = icon("user", int(self.sz), (96, 100, 92), (60, 63, 58)), icon("user", int(self.sz), *self.c1, .7)
        self.t0 = self.start + .2; self.t1 = s.get("at", self.start + min(1.5, (self.end - self.start) * .42)); self.sfx(self.start, "whoosh", .7)
        for i in range(self.n): self.sfx(self.t0 + i * .05, "tick", .5)
        for i in range(self.v): self.sfx(self.t1 + i * .11, "pop", .5)
        self.sfx(self.t1 + self.v * .11 + .1, "buzz" if s.get("negative") else "ding", .5)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .5; e = out5(q); rows = math.ceil(self.n / self.cols); gx, gy = 880 / self.cols, self.sz * 1.22; ph = rows * gy + 120; py = 900 - ph / 2 + 100
        draw(img, dark_panel(self.th, 1000, ph), W / 2, py + lerp(120, 0, e), lerp(.85, 1, e), clamp(q * 3), rx=lerp(-34, 0, e))
        for i in range(self.n):
            p = (t - self.t0 - i * .05) / .3; x = W / 2 + (i % self.cols - (self.cols - 1) / 2) * gx; y = py + (i // self.cols - (rows - 1) / 2) * gy
            if p <= 0: continue
            h = (t - self.t1 - i * .11) / .3 if i < self.v else -1; draw(img, self.hot if h > 0 else self.off, x, y, lerp(.4, 1, back(p, 2)) * (1 + .22 * math.sin(math.pi * clamp(h))), clamp(p * 2))
        self.k.draw(img, (W - self.k.w) / 2, py + ph / 2 + 90, t); return self.cam(img, t)

@scene
class Bars(Scene):
    """Real numbers side by side. bars: [{label, value, highlight?, at?}], suffix, title"""
    def build(self):
        s = self.s; self.k = Kinetic(s["title"], self.timer, self.th, width=900, small=76, hero=132, on=self.on, align="center", plain="semi") if s.get("title") else None
        self.b = s["bars"][:5]; self.m = max(float(b["value"]) for b in self.b) or 1; self.sfx(self.start, "whoosh", .7); d = min(.7, (self.end - self.start - 1.2) / len(self.b))
        for i, b in enumerate(self.b): b["at"] = b.get("at", self.start + .35 + i * max(d, .15)); self.sfx(b["at"], "swish", .8); self.sfx(b["at"] + .65, "ding" if b.get("highlight") else "tick", .6)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .5; e = out5(q); n = len(self.b); ph = 860; py = 1060; base = py + ph / 2 - 130; full = ph - 330; gx = 880 / n; bw = min(230, gx * .62)
        if self.k: self.k.draw(img, (W - self.k.w) / 2, max(170, 560 - self.k.h), t)
        draw(img, dark_panel(self.th, 1000, ph), W / 2, py + lerp(130, 0, e), lerp(.85, 1, e), clamp(q * 3), rx=lerp(-34, 0, e)); hot = any(b.get("highlight") for b in self.b)
        for i, b in enumerate(self.b):
            p = (t - b["at"]) / .75
            if p <= 0: continue
            v = float(b["value"]); g = out3(p); h = max(10, full * v / self.m * g); x = W / 2 + (i - (n - 1) / 2) * gx; lit = b.get("highlight") or not hot; c = (self.th["a1"], self.th["a2"]) if lit else ((150, 156, 145), (84, 89, 80))
            y0 = int(base - h); m, _ = rr_mask(int(bw), int(h) + 24, 22); col = premul(np.clip(vgrad(int(h) + 24, int(bw), *c), 0, 255), m)[:int(h)]; paste(img, col, int(x - bw / 2), y0)
            shown = v * g if p < 1 else v; txt = f"{shown:.{len(str(b['value']).split('.')[1]) if '.' in str(b['value']) else 0}f}"; txt = (bn_digits(txt) if self.s.get("bangla_digits", True) else txt) + self.s.get("suffix", "")
            sz = min(104, int(gx * .36)); w = font("hero", sz).getlength(txt); draw(img, word(txt, "hero", sz, c[0], c[1]), x - w / 2, y0 - 26, 1, clamp(p * 3))
            ls = 54; lw = font("bold", ls).getlength(b["label"]); ls = min(ls, int(ls * gx * .92 / lw)); lw = font("bold", ls).getlength(b["label"]); draw(img, word(b["label"], "bold", ls, WHITE), x - lw / 2, base + 76, 1, clamp(p * 3))
        cv2.line(img, (100, int(base)), (980, int(base)), ACC2(self.th), 3, cv2.LINE_AA) if q > .6 else None
        return self.cam(img, t, .03)

@scene
class Stat(Scene):
    """Big number counting up. value, prefix, suffix, text; ring=true draws a percentage ring."""
    def build(self):
        s = self.s; self.k = Kinetic(s["text"], self.timer, self.th, width=880, small=74, hero=130, align="center", plain="semi")
        self.v = float(s["value"]); self.t0 = s.get("at", self.start + .25); self.d = min(1.1, max(.5, (self.end - self.start) * .4))
        self.sfx(self.start, "whoosh", .6); self.sfx(self.t0, "riser", .6); self.sfx(self.t0 + self.d, "ding", .8)
        self.fsize = 300
        full = self.fmt(self.v); self.fsize = int(min(300, 300 * (520 if s.get("ring") else 860) / font("hero", 300).getlength(full)))
        self.dec = 0
    def fmt(self, v):
        dec = len(str(self.s["value"]).split(".")[1]) if "." in str(self.s["value"]) and not str(self.s["value"]).endswith(".0") else 0
        n = f"{v:.{dec}f}"; i, _, d = n.partition(".")
        if len(i) > 3 and self.s.get("group", True):          # South Asian grouping 12,34,567
            h, i = i[:-3], i[-3:]
            while h: i = h[-2:] + "," + i; h = h[:-2]
        n = i + ("." + d if d else "")
        return self.s.get("prefix", "") + (bn_digits(n) if self.s.get("bangla_digits", True) else n) + self.s.get("suffix", "")
    def draw(self, t, fi, frame):
        img = dark_bg(self.th["d1"], self.th["d2"]).copy() if self.s.get("bg", "dark") == "dark" else self.bg()
        on_dark = self.s.get("bg", "dark") == "dark"
        p = out3((t - self.t0) / self.d); cy = 800; q = (t - self.start) / .45
        if not on_dark: draw(img, dark_panel(self.th, 1000, 1240, 60), W / 2, 930, lerp(.85, 1, out5(q)), clamp(q * 3))
        if self.s.get("ring"):
            cv2.ellipse(img, (W // 2, cy), (370, 370), 0, 0, 360, ACC2(self.th), 26, cv2.LINE_AA)
            if p > .003: cv2.ellipse(img, (W // 2, cy), (370, 370), -90, 0, 360 * p * clamp(self.v / 100), self.th["a2"], 34, cv2.LINE_AA)
        txt = self.fmt(self.v * p if p < 1 else self.v); f = font("hero", self.fsize)
        pop = 1 + .10 * math.sin(math.pi * clamp((t - self.t0 - self.d) / .3))
        wd = f.getlength(txt); draw(img, word(txt, "hero", self.fsize, self.th["a1"], self.th["a2"]), W / 2 - wd / 2 * pop, cy + self.fsize * .30 * pop, pop, clamp(q * 2))
        self.k.draw(img, (W - self.k.w) / 2, cy + (450 if self.s.get("ring") else 230), t); return self.cam(img, t, .04)

@scene
class Device(Scene):
    """Speaker video or a picture playing on a phone or laptop, text above. device: phone|laptop, src: optional picture"""
    video = True
    def build(self):
        self.lap = self.s.get("device", "phone") == "laptop"; self.sw, self.sh = (820, 512) if self.lap else (500, 960)
        self.k = Kinetic(self.s["text"], self.timer, self.th, width=880, small=68, hero=150 if self.lap else 130, on=self.on, plain="semi", align="center")
        self.pic = self.c.picture(self.s["src"], self.warn) if self.s.get("src") else None; self.bx = self.head_crop(self.sw, self.sh, 1.1)
        self.f = framed(self.sw, self.sh, 22 if self.lap else 62, None, 0, 0); self.body = box(self.sw + 36, self.sh + 36, 38 if self.lap else 78, (54, 56, 60), (12, 12, 14), (120, 122, 128), 2, .45)
        self.cy = 1090 if self.lap else 1170; self.sfx(self.start, "whoosh", .8)
        for t in self.k.hero_times: self.sfx(t, "hit", .5)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .6; e = out5(q); y = self.cy + lerp(420, 0, e) + 5 * math.sin(t * 1.6); r = lerp(-26, 0, e); a = clamp(q * 3)
        draw(img, self.body, W / 2, y, 1, a, rx=r); im = self.crop(frame, self.bx, self.sw, self.sh) if self.pic is None else None
        draw(img, self.f(im) if im is not None else image_sprite(self.pic, self.sw, self.sh, 22 if self.lap else 62, shadow=0), W / 2, y, 1, a, rx=r)
        if self.lap:
            draw(img, box(1010, 34, 17, (214, 216, 220), (120, 122, 128), None, 2, .4), W / 2, y + self.sh / 2 + 34, 1, a); draw(img, box(170, 12, 6, (150, 152, 158), None, None, 2, 0), W / 2, y + self.sh / 2 + 23, 1, a)
        else: draw(img, box(140, 34, 17, (8, 8, 10), None, None, 2, 0), W / 2, y - self.sh / 2 + 36, 1, a)
        top = (self.cy - self.sh / 2 - 70); self.k.draw(img, (W - self.k.w) / 2, max(130, top - self.k.h - 20), t); return self.cam(img, t, .02)

@scene
class Chat(Scene):
    """Messenger-style phone. messages: [{from: me|them, text}], name"""
    def build(self):
        self.m = []; y = 0
        for m in self.s["messages"][:6]:
            me = m["from"] == "me"; k = Kinetic(m["text"], self.timer, self.th, width=500, small=48, hero=60, min_hero=48, on="light" if me else "dark", plain="semi")
            if me: k = Kinetic(re.sub(r"[*!]", "", m["text"]), _Fixed(k.times), self.th, width=500, small=48, on="light", plain="semi")
            h = k.h + 52; t = max(k.t0 - .2, self.start + .1); self.m.append((me, k, y, h, t)); self.sfx(t, "message", .7); y += h + 26
        self.tot = y; self.name = self.s.get("name", ""); self.sfx(self.start, "whoosh", .5)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .55; e = out5(q); dy = lerp(500, 0, e); th = self.th; cy = 930 + dy; w, h = 860, 1290
        draw(img, box(w + 36, h + 36, 98, (54, 56, 60), (12, 12, 14), (120, 122, 128), 2, .45), W / 2, cy); draw(img, box(w, h, 80, th["d1"], th["d2"], None, 2, 0), W / 2, cy)
        top = cy - h / 2; disc(img, 210, top + 120, 46, th["a2"]); draw(img, icon("user", 58, INK), 210, top + 120)
        draw(img, word(self.name, "bold", 48, WHITE), 278, top + 118); disc(img, 288, top + 152, 9, th["a1"]); draw(img, word("অনলাইন", "regular", 32, (190, 195, 185)), 306, top + 163)
        cv2.line(img, (130, int(top + 198)), (950, int(top + 198)), ACC2(th), 2)
        view = h - 290; shown = 0
        for me, k, y, bh, t0 in self.m: shown = lerp(shown, max(0, y + bh - view), inout((t - t0) / .35)) if t > t0 else shown
        y0 = int(clamp(top + 200, 0, H)); y1 = int(clamp(cy + h / 2 - 20, 0, H)); 
        if y1 > y0:
            sub = img[y0:y1]
            for me, k, y, bh, t0 in self.m:
                p = (t - t0) / .32
                if p <= 0: continue
                bw = k.w + 72; x = 940 - bw / 2 if me else 140 + bw / 2; yy = top + 232 + y - shown + bh / 2 - y0
                b = box(int(bw), int(bh), 36, th["a1"], th["a2"], None, 2, 0) if me else box(int(bw), int(bh), 36, tuple(int(c * 1.4 + 22) for c in th["d1"]), None, None, 2, 0)
                draw(sub, b, x, yy, lerp(.6, 1, back(p)), clamp(p * 2)); k.draw(sub, x - k.w / 2, yy - k.h / 2, t)
        return self.cam(img, t, .02)

class _Fixed:
    """Replays times already resolved."""
    def __init__(self, ts): self.t, self.start, self.i = list(ts), ts[0] if ts else 0, -1
    def at(self, _): self.i += 1; return self.t[min(self.i, len(self.t) - 1)]

@scene
class Compare(Scene):
    """Two columns. left / right: {title, items[], mark: no|yes}"""
    def build(self):
        self.col = []
        for side, d in ((0, "no"), (1, "yes")):
            c = self.s["left" if side == 0 else "right"]; mark = c.get("mark", d); neg = mark == "no"
            k = Kinetic(("!%s!" if neg else "*%s*") % c["title"], self.timer, self.th, width=400, hero=92, min_hero=54, align="center")
            its = []
            for i in c["items"][:5]: kk = Kinetic(i, self.timer, self.th, width=330, small=50, plain="regular", hero=60, min_hero=44); its.append(kk); self.sfx(kk.t0, "buzz" if neg else "ding", .35)
            t = max(self.start, k.t0 - .25); self.sfx(t, "whoosh", .5); self.col.append((k, its, neg, t))
        self.h = max(230 + sum(max(i.h, 56) + 44 for i in c[1]) for c in self.col) + 40
    def draw(self, t, fi, frame):
        img = self.bg(); cy = H * .46
        for n, (k, its, neg, t0) in enumerate(self.col):
            q = (t - t0) / .5; e = out5(q); x = 286 if n == 0 else 794
            if q <= 0: continue
            draw(img, box(484, int(self.h), 44, self.th["d1"], self.th["d2"], NEG[1] if neg else self.th["a2"], 3, .4), x + lerp(-160 if n == 0 else 160, 0, e), cy, 1, clamp(q * 3), ry=lerp(40 if n else -40, 0, e))
            y = cy - self.h / 2 + 60; k.draw(img, x - k.w / 2, y, t); y += 150
            for i in its:
                h = max(i.h, 56); p = (t - i.t0 + .1) / .3
                if p > 0: r = 23 * back(p, 2); disc(img, x - 196, y + h / 2, r, NEG[1] if neg else self.th["a1"]); tick(img, x - 196, y + h / 2, r * .48, not neg, WHITE if neg else INK)
                i.draw(img, x - 154, y + h / 2 - i.h / 2, t); y += h + 44
        return self.cam(img, t, .02)

@scene
class Image_(Scene):
    """A picture (file, or 'frame@SECONDS:x,y,w,h' from the video) with text. fit: cover|contain"""
    def build(self):
        self.k = Kinetic(self.s["text"], self.timer, self.th, width=880, small=68, hero=170); self.pic = self.c.picture(self.s["src"], self.warn)
        cut = self.s.get("fit") == "contain"; self.cut = cut; self.sp = image_sprite(self.pic, 900, 820, 54, self.th["a2"], 5, .4, cut); self.sfx(self.start, "whoosh", .8)
        for t in self.k.hero_times: self.sfx(t, "hit", .5)
    def draw(self, t, fi, frame):
        img = self.bg(); q = (t - self.start) / .55; e = out5(q); d = dark_bg(self.th["d1"], self.th["d2"]); y0 = int(lerp(1180, 860, e)); img[y0:] = d[y0:]
        if self.cut: disc(img, W / 2, 660, 390 * back(q, 1.4), self.th["a2"])
        draw(img, self.sp, W / 2, lerp(100, 650, e) + (7 * math.sin(t * 1.8) if self.cut else 0), lerp(1.1, 1, e), clamp(q * 3), rx=lerp(26, 0, e), rot=2 * math.sin(t * 1.3) if self.cut else 0)
        self.k.draw(img, 100, 1160, t); return self.cam(img, t, .04)
SCENES["image"] = SCENES.pop("image_")

@scene
class Cta(Scene):
    """Closing card. text, button, icon"""
    def build(self):
        self.k = Kinetic(self.s["text"], self.timer, self.th, width=900, small=78, hero=190, align="center"); self.ic = self.icon_ok(self.s.get("icon", "heart"))
        b = self.s.get("button"); self.b = word(b, "bold", 68, INK) if b else None; self.bw = font("bold", 68).getlength(b) + 130 if b else 0
        self.t0 = max(self.k.times[-1] + .25 if self.k.times else 0, self.start + .5); self.t0 = min(self.t0, self.end - .5); self.sfx(self.start, "whoosh", .7)
        if self.b: self.sfx(self.t0, "pop"); self.sfx(self.t0 + .45, "click")
        for t in self.k.hero_times: self.sfx(t, "hit", .5)
    def draw(self, t, fi, frame):
        img = dark_bg(self.th["d1"], self.th["d2"]).copy(); q = (t - self.start) / .5; y = 480
        draw(img, box(250, 250, 64, self.th["d1"], self.th["d2"], self.th["a2"], 3, .5, self.th["a2"]), W / 2, y, lerp(.3, 1, back(q, 2)), clamp(q * 2)); draw(img, icon(self.ic, 150, self.th["a1"], self.th["a2"], 1.0), W / 2, y, lerp(.3, 1, back(q, 2)) * (1 + .05 * math.sin(t * 5)), clamp(q * 2))
        self.k.draw(img, (W - self.k.w) / 2, 700, t); by = 700 + self.k.h + 170; p = (t - self.t0) / .45
        if self.b and p > 0:
            s = lerp(.5, 1, back(p, 2)) * (1 - .07 * math.sin(math.pi * clamp((t - self.t0 - .45) / .22))); draw(img, box(int(self.bw), 140, 70, self.th["a1"], self.th["a2"], None, 2, .5), W / 2, by, s, clamp(p * 2)); draw(img, self.b, W / 2 - (self.bw - 130) / 2 * s, by + 23 * s, s, clamp(p * 2))
            z = out3((t - self.t0 - .1) / .4); draw(img, icon("cursor", 100, WHITE, None, 0), W / 2 + self.bw * .3 + lerp(170, 0, z), by + 70 + lerp(190, 0, z), 1, clamp(z * 2))
        return self.cam(img, t, .03)
