"""Word-by-word Bangla text blocks, timed to the speaker."""
import re, difflib, unicodedata
from engine import *

def norm(w):
    w = unicodedata.normalize("NFC", w).lower()
    # letter+nukta and precomposed forms must compare equal
    w = w.replace("\u09af\u09bc", "\u09df").replace("\u09a1\u09bc", "\u09dc").replace("\u09a2\u09bc", "\u09dd")
    return re.sub(r"[^\w\u0980-\u09ff%]", "", w)

class Timer:
    """Finds when each displayed word is spoken. Consumes transcript words in order."""
    def __init__(self, words, start, end):
        self.w = [w for w in words if start - .35 <= w["t"] < end + .05]
        self.start, self.end, self.i, self.last = start, end, 0, start + .1
        self.missing = []
    def at(self, token):
        n = norm(token)
        if not n: return self.last
        best, bs = None, .74
        for j in range(self.i, len(self.w)):
            m = norm(self.w[j]["w"]); r = 1.0 if m == n else difflib.SequenceMatcher(None, m, n).ratio()
            if r > bs + (.0 if best is None else .15): best, bs = j, r
            if r == 1.0: break
        if best is None:
            self.missing.append(token); self.last = min(self.last + .16, self.end - .3)
        else:
            self.i = best + 1; self.last = self.w[best]["t"]
        # Keep every word on screen for a readable moment even if spoken at the very end of the scene.
        self.last = max(self.start + .06, min(self.last - .05, self.end - .30))
        return self.last

def parse(text):
    """'small | *hero* | !negative hero! | [pill] | plain with *accent* word' -> lines of (word, mark)"""
    lines = []
    for raw in text.split("|"):
        raw = raw.strip()
        if not raw: continue
        toks, mark = [], None
        for piece in re.split(r"(\*|!(?=\S)|(?<=\S)!|\[|\])", raw):
            if piece in ("*", "!"):
                mark = None if mark == piece else piece if mark is None else mark
            elif piece == "[": mark = "["
            elif piece == "]": mark = None
            elif piece and toks and not piece[0].isspace() and re.match(r"[?!.,।:;…]+(\s|$)", piece):   # '*ফ্রি*?' keeps its mark tight
                h, _, rest = piece.partition(" "); toks[-1] = (toks[-1][0] + h, toks[-1][1]); toks += [(w, mark) for w in rest.split()]
            elif piece: toks += [(w, mark) for w in piece.split()]
        marks = {m for _, m in toks}
        kind = "pill" if marks == {"["} else "hero" if len(marks) == 1 and marks <= {"*", "!"} else "small"
        if toks: lines.append((kind, toks))
    return lines

ENTER = ("blur", "pop", "slide", "drop", "zoom", "fade")

def enter(kind, p):
    """-> dx, dy, scale, alpha, blur for progress p 0..1"""
    e = out3(p); a = clamp(p * 1.8)
    if kind == "pop":   return 0, 0, lerp(.55, 1, back(p, 2.2)), a, 0
    if kind == "slide": return lerp(-90, 0, out5(p)), 0, 1, a, lerp(8, 0, e)
    if kind == "drop":  return 0, lerp(-90, 0, back(p, 1.6)), 1, a, lerp(5, 0, e)
    if kind == "zoom":  return 0, 0, lerp(1.7, 1, out5(p)), a, lerp(10, 0, e)
    if kind == "fade":  return 0, 0, 1, a, 0
    return 0, lerp(30, 0, e), 1, clamp(p * 1.5), lerp(13, 0, e)

class Kinetic:
    """Lays out marked-up text inside `width`, then draws each word as it is spoken."""
    def __init__(self, text, timer, th, width=900, small=72, hero=188, on="dark", align="left",
                 anim="blur", heroanim=None, shadow=0.0, plain="light", min_hero=112):
        min_hero = min(min_hero, hero * .62)
        self.anim, self.heroanim = anim, heroanim or anim
        fg = WHITE if on == "dark" else INK
        acc = (th["a1"], th["a2"]) if on == "dark" else (tuple(int(c * .82) for c in th["a2"]), tuple(int(c * .62) for c in th["a2"]))
        self.items, self.hero_times, y = [], [], 0.0
        L = []
        for kind, toks in parse(text):
            size = hero if kind == "hero" else small * .74 if kind == "pill" else small
            def meas(tk, sz):
                o, x = [], 0
                for w, m in tk:
                    k = "hero" if (kind == "hero" or m in ("*", "!")) else "bold" if kind == "pill" else plain
                    s2 = sz * 1.06 if (kind == "small" and k == "hero") else sz
                    adv = font(k, s2).getlength(w); o.append((w, m, k, round(s2), x)); x += adv + sz * (.2 if kind == "hero" else .27)
                return o, x - sz * (.2 if kind == "hero" else .27)
            groups = [toks]
            if kind == "hero":
                o, wd = meas(toks, size); s = size * min(1, width / wd)
                if s < min_hero and len(toks) > 1:           # too long for one big line: split evenly
                    cut = min(range(1, len(toks)), key=lambda c: max(meas(toks[:c], size)[1], meas(toks[c:], size)[1]))
                    groups = [toks[:cut], toks[cut:]]
                    s = size * min([1] + [width / meas(g, size)[1] for g in groups])
                size = s
            else:
                groups, cur = [], []
                for tk in toks:
                    if cur and meas(cur + [tk], size)[1] > width: groups.append(cur); cur = []
                    cur.append(tk)
                groups.append(cur)
                worst = max(meas(g, size)[1] for g in groups)
                if worst > width: size *= width / worst
            for g in groups: L.append((kind, size) + meas(g, size))
        self.w = max([l[3] for l in L] or [0]); seen_hero = False; prev = None
        for kind, size, o, wd in L:
            sp, tops, bots = [], [], []
            for w, m, k, s2, x in o:
                f = font(k, s2); b = f.getbbox(w, anchor="ls"); tops.append(b[1]); bots.append(b[3])
            gap = 0 if prev is None else size * .10 if kind == "hero" else (small * .22)
            if kind == "pill": gap += small * .25
            base = y + gap - min(tops)
            x0 = 0
            if align == "center": x0 = (self.w - wd) / 2
            elif kind == "small" and seen_hero and wd < self.w * .8: x0 = self.w - wd    # signature: trailing line hugs the right edge
            ts = []
            pill = None
            if kind == "pill":
                pad = small * .42; x0 += pad if align != "center" else 0
                pw, ph = wd + 2 * pad, size * 1.5
                mid = base + (min(tops) + max(bots)) / 2
                pill = (Sprite_pill(pw, ph, th), x0 + wd / 2, mid)
            for w, m, k, s2, x in o:
                t = timer.at(w); ts.append(t)
                if m == "!": c = NEG
                elif m == "*" or kind == "hero": c = acc
                elif kind == "pill": c = (INK, None)
                else: c = (fg, None)
                self.items.append((word(w, k, s2, c[0], c[1], shadow if kind != "pill" else 0), x0 + x, base, t, kind,
                                   font(k, s2).getlength(w)))
            if pill: self.items.insert(len(self.items) - len(o), (pill[0], pill[1], pill[2], ts[0] - .12, "bg", 0))
            if kind == "hero": seen_hero = True; self.hero_times.append(ts[0])
            y = base + max(bots) if kind != "pill" else pill[2] + size * .75
            prev = kind
        self.h = y
        self.last_kind = L[-1][0] if L else None
        self.times = [i[3] for i in self.items if i[4] != "bg"]
        self.t0 = min(self.times, default=timer.start)

    def draw(self, dst, x, y, t, fade=1.0, only=None, s=1.0):
        """x,y = top-left of the block. only: 'hero' or 'rest' (to slip heroes behind the speaker)."""
        for spr, wx, by, t0, kind, adv in self.items:
            if only and (kind == "hero") != (only == "hero"): continue
            if t < t0: continue
            if kind == "bg":
                p = (t - t0) / .28; draw(dst, spr, x + wx * s, y + by * s, s * lerp(.5, 1, back(p)), clamp(p * 2) * fade); continue
            p = (t - t0) / (.42 if kind == "hero" else .30)
            if p >= 1: draw(dst, spr, x + wx * s, y + by * s, s, fade); continue
            dx, dy, sc, a, bl = enter(self.heroanim if kind == "hero" else self.anim, p)
            # scale about the word's middle, not its left baseline
            cx, cy = adv * (1 - sc) / 2, -spr.oy * .28 * (1 - sc)
            draw(dst, spr, x + (wx + dx + cx) * s, y + (by + dy + cy) * s, s * sc, a * fade, bl)

def Sprite_pill(w, h, th):
    return box(int(w), int(h), int(h / 2), th["a1"], th["a2"], None, 2, 0)
