"""Step 2. Check, preview and render a plan.
   python render.py WORKDIR PLAN.json --check              text, timing and icon problems
   python render.py WORKDIR PLAN.json --sheet              contact sheet (fast)
   python render.py WORKDIR PLAN.json --still 5.2          one full-size frame
   python render.py WORKDIR PLAN.json --out reel.mp4       final video (unchanged scenes are reused)"""
import argparse, hashlib, json, os, re, subprocess, sys, time, wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2, numpy as np
import engine
from engine import *
import design, grade, kinetic, scenes, sfx
from scenes import SCENES

TRANS = ("cut", "flare", "blur", "zoom", "push", "whip", "iris"); TD = .30

class Ctx:
    def __init__(self, wd, plan):
        self.wd = Path(wd); a = json.loads((self.wd / "analysis.json").read_text(encoding="utf-8")); self.a, self.n, self.dur, self.words = a, a["frames"], a["dur"], a["words"]
        self.track = np.array(a["track"]); self.th = brand(plan["accent"]) if plan.get("accent") else THEMES.get(plan.get("theme", "yellow"), THEMES["yellow"]); self.has_matte = a["matte"]; self.mm = np.load(self.wd / "matte.npy", mmap_mode="r") if self.has_matte else None
        g = plan.get("grade", "cinematic"); g = {"look": g} if isinstance(g, str) else g or {}; self.look = g.get("look")
        if self.look and self.look not in grade.LOOKS: sys.exit(f"grade must be one of {', '.join(grade.LOOKS)}")
        self.base = grade.base(self.wd, self.look, g.get("until")) if self.look else self.wd / "base.mp4"
        self.index = 0; self.shade_h = 900; self._sh = {}; self._m = (None, None)
    def head(self, s, e):
        d = self.track[int(s * FPS):max(int(e * FPS), int(s * FPS) + 1)]; d = d if len(d) else self.track[-1:]
        return float(np.median(d[:, 1])), float(np.percentile(d[:, 0], 5)), float(np.median(d[:, 2]))
    def matte(self, i, frame):
        """Full-size matte, edges snapped to the picture with a guided filter."""
        i = min(i, self.n - 1)
        if self._m[0] == i: return self._m[1]
        w, h = W // 4, H // 4; I = cv2.cvtColor(cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        p = cv2.resize(self.mm[i], (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255; k = (13, 13); B = lambda x: cv2.blur(x, k)
        mi, mp = B(I), B(p); A = (B(I * p) - mi * mp) / (B(I * I) - mi * mi + 4e-4); b = mp - A * mi
        q = B(A) * I + B(b); q = np.clip((q - .45) / .45, 0, 1); q = (cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR) * 255).astype(np.uint8); self._m = (i, q); return q
    def shade(self, pos):
        if pos not in self._sh:
            y = np.arange(H, dtype=np.float32); g = 1 - np.clip((y - 330) / 570, 0, 1) if pos == "top" else np.clip((y - 900) / 380, 0, 1)
            g = g * g * (3 - 2 * g) * (.80 if pos == "top" else .82); self._sh[pos] = np.broadcast_to((g * 255).astype(np.uint8)[:, None, None], (H, W, 3)).copy()
        return self._sh[pos]
    def picture(self, src, warn):
        if src.startswith("frame@"):
            t, _, box_ = src[6:].partition(":"); cap = cv2.VideoCapture(str(self.base)); cap.set(cv2.CAP_PROP_POS_FRAMES, min(int(float(t) * FPS), self.n - 1)); ok, f = cap.read(); f = f[..., ::-1].copy()
            if box_: x, y, w, h = map(int, box_.split(",")); f = f[y:y + h, x:x + w].copy()
            return f
        p = Path(src) if Path(src).is_absolute() else self.wd / src
        if not p.exists(): warn.append(f"picture not found: {src}"); return np.full((800, 800, 3), 60, np.uint8)
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(p)); im = np.array(im.convert("RGBA" if "A" in im.getbands() else "RGB")); return grade.picture(im, self.look) if self.look else im

def build(wd, plan, only=None):
    engine.HERO_FONT = plan.get("font", "anek"); engine.ASSETS = Path(wd)
    for k, ok in dict(design=engine.DESIGNS, background=engine.BACKGROUNDS, icon_style=engine.ICON_STYLES, motion=engine.MOTIONS).items():
        v = plan.get(k, engine.LOOK[k]); engine.LOOK[k] = v if v in ok else sys.exit(f"{k} must be one of {', '.join(ok)}")
    c = Ctx(wd, plan); c.anim = plan.get("anim"); out = []; sc = plan["scenes"]
    for i, s in enumerate(sc):
        s["end"] = s.get("end", sc[i + 1]["start"] if i + 1 < len(sc) else c.dur)
        if only is not None and i not in only: out.append(None); continue
        c.index = i
        try: out.append(SCENES[s["type"]](s, c))
        except KeyError as e: sys.exit(f"scene {i+1} ({s.get('type')} at {s.get('start')}s): missing or unknown {e}. Types: {', '.join(SCENES)}")
    return c, out

def check(c, out, plan):
    bad, warn = [], []
    if plan.get("theme", "yellow") not in THEMES: bad.append(f"theme must be one of {', '.join(THEMES)}")
    sc = plan["scenes"]
    if sc[0]["start"] > .01: bad.append("first scene must start at 0")
    for i, s in enumerate(out):
        n = f"scene {i+1} {sc[i]['type']} {s.start:.2f}-{s.end:.2f}s"; d = s.end - s.start
        if d <= 0: bad.append(f"{n}: ends before it starts"); continue
        if i and abs(sc[i]["start"] - out[i - 1].end) > .02: bad.append(f"{n}: gap or overlap with the previous scene")
        if d < 1.1: warn.append(f"{n}: only {d:.1f}s, hard to read")
        if d > 6.5: warn.append(f"{n}: {d:.1f}s is long, consider splitting")
        if s.timer.missing: bad.append(f"{n}: NOT SPOKEN in this scene: {' '.join(dict.fromkeys(s.timer.missing))}")
        if sc[i].get("transition", "auto") not in TRANS + ("auto",): bad.append(f"{n}: transition must be one of {', '.join(TRANS)}")
        warn += [f"{n}: {w}" for w in s.warn]
    return bad, warn + design.repeats(plan, str(c.wd.resolve()))

def transition(i, plan):
    s = plan["scenes"]; t = s[i].get("transition", "auto")
    if i == 0: return "cut"
    if t != "auto": return t
    a, b = s[i - 1]["type"], s[i]["type"]
    if a == b == "talk": return "flare" if i % 5 == 4 else "cut"
    return ("zoom", "push", "blur", "iris")[i % 4]

def blend(kind, A, B, p, th):
    e = inout(p)
    if kind == "blur":
        k = 1 + 26 * math.sin(math.pi * p); f = lambda x: cv2.resize(cv2.GaussianBlur(cv2.resize(x, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), k / 4 + .1), (W, H)); return cv2.addWeighted(f(A), 1 - e, f(B), e, 0)
    if kind == "zoom": return cv2.addWeighted(zoom(A, 1 + .5 * e, W / 2, H / 2), 1 - e, zoom(B, 1.25 - .25 * out3(p), W / 2, H / 2), e, 0)
    if kind in ("push", "whip"):
        ax = 0 if kind == "push" else 1; L = (H, W)[ax]; d = int(L * inout(p)); o = np.empty_like(A)
        if ax == 0: o[:H - d], o[H - d:] = A[d:], B[:d]
        else: o[:, :W - d], o[:, W - d:] = A[:, d:], B[:, :d]
        k = int(110 * math.sin(math.pi * p)) | 1
        return cv2.blur(o, (1, k) if ax == 0 else (k, 1)) if k > 2 else o
    if kind == "iris":
        r = out3(p) * 1180; m = np.zeros((H, W), np.uint8); disc(m, W / 2, H / 2, r, 255); m3 = cv2.merge([m] * 3); o = cv2.add(cv2.multiply(B, m3, scale=1 / 255), cv2.multiply(A, 255 - m3, scale=1 / 255)); disc(o, W / 2, H / 2, r, th["a1"], 14); return o
    if kind == "flare":
        base = (A if p < .5 else B).copy(); g = math.sin(math.pi * p); ys, xs = np.mgrid[0:H // 8, 0:W // 8].astype(np.float32); cx, cy = lerp(150, 0 - 10, p), lerp(130, 60, p); r = np.hypot(xs - cx, ys - cy)
        l = np.exp(-(r / 55) ** 2) * 1.5 + np.exp(-((r - 72) / 2.2) ** 2) * .7 + .15; L = np.array(th["a2"], np.float32) * l[..., None] + 255 * np.exp(-(r / 20) ** 2)[..., None]
        return cv2.add(base, np.clip(cv2.resize(L, (W, H)) * g, 0, 255).astype(np.uint8))
    return B

class Reader:
    """Sequential RGB frames from base.mp4."""
    def __init__(self, path, first):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(first - .5, 0) / FPS:.5f}", "-i", str(path), "-vf", "scale=in_color_matrix=bt709:in_range=tv:flags=bilinear", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=W * H * 3); self.last = None
    def next(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: self.last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        if self.last is None: raise RuntimeError("could not read base.mp4")
        return self.last
    def close(self): self.p.stdout.close(); self.p.kill(); self.p.wait()

def frame_at(c, out, plan, i, fi, frame):
    t = fi / FPS; img = out[i].render(t, fi, frame); k = transition(i, plan); p = (t - out[i].start) / TD
    if k != "cut" and p < 1: img = blend(k, out[i - 1].render(t, fi, frame), img, clamp(p + .02), c.th)
    return img

def drawings(wd, *scenes):
    """Contents of the .svg files a scene uses, so editing a drawing re-renders only the scenes that show it."""
    names = sorted(set(re.findall(r'"([^"<>]+\.svg)"', json.dumps(scenes, ensure_ascii=False)))); ps = [Path(n) if Path(n).is_absolute() else Path(wd) / n for n in names]
    return [hashlib.sha1(p.read_bytes()).hexdigest() for p in ps if p.exists()]

def span(s, c, last): return round(s["start"] * FPS), (c.n if last else round(s["end"] * FPS))

def segment(a):
    wd, plan, i, path = a; c, out = build(wd, plan, {i, i - 1}); f0, f1 = span(plan["scenes"][i], c, i == len(out) - 1); r = Reader(c.base, f0); tmp = str(path) + ".tmp.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "16M", "-bufsize", "32M", "-threads", "2", "-video_track_timescale", "15360", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", tmp], stdin=subprocess.PIPE)
    for fi in range(f0, f1): enc.stdin.write(np.ascontiguousarray(frame_at(c, out, plan, i, fi, r.next())).data)
    enc.stdin.close(); r.close()
    if enc.wait(): raise RuntimeError("encoder failed")
    os.replace(tmp, path); return i

def grab(c, out, plan, ts):
    """Full-size frames at the given times, in one pass each."""
    cap = cv2.VideoCapture(str(c.base))
    for t in ts:
        fi = min(int(t * FPS), c.n - 1); cap.set(cv2.CAP_PROP_POS_FRAMES, fi); ok, f = cap.read(); i = max(k for k, s in enumerate(out) if round(s.start * FPS) <= fi); yield t, i, frame_at(c, out, plan, i, fi, f[..., ::-1].copy())

def sheet(c, out, plan, path, which):
    ts = [(s.start + (s.end - s.start) * q) for i, s in enumerate(out) if not which or i + 1 in which for q in (.08, .5, .97)]; tiles = []
    for t, i, im in grab(c, out, plan, ts):
        im = cv2.resize(im, (270, 480), interpolation=cv2.INTER_AREA); im = cv2.copyMakeBorder(im, 26, 4, 3, 3, cv2.BORDER_CONSTANT, value=(255, 255, 255)); cv2.putText(im, f"#{i+1} {plan['scenes'][i]['type']} {t:.2f}s", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 0, 0), 1, cv2.LINE_AA); tiles.append(im)
    n = 9; tiles += [np.full_like(tiles[0], 255)] * (-len(tiles) % n); rows = [np.hstack(tiles[k:k + n]) for k in range(0, len(tiles), n)]; paths = []
    for k in range(0, len(rows), 4): p = Path(path).with_name(f"{Path(path).stem}_{k // 4 + 1}.jpg"); cv2.imwrite(str(p), np.vstack(rows[k:k + 4])[..., ::-1]); paths.append(str(p))
    print("sheets:", *paths)

def art_sheet(wd, plan):
    """Every drawing in the job folder, large and at 150 px, on light and dark."""
    fs = sorted(wd.glob("*.svg")); engine.ASSETS = wd; th = brand(plan["accent"]) if plan.get("accent") else THEMES[plan.get("theme", "yellow")]
    if not fs: sys.exit("no .svg files in the job folder")
    rows = []
    for k in range(0, len(fs), 5):
        im = np.full((330, 1500, 3), 245, np.uint8); im[210:] = th["d2"]
        for i, f in enumerate(fs[k:k + 5]):
            draw(im, svg(f.name, 190, th["a1"], th["a2"]), i * 300 + 105, 105); draw(im, svg(f.name, 100, th["a1"], th["a2"]), i * 300 + 245, 270); cv2.putText(im, f.stem, (i * 300 + 10, 320), cv2.FONT_HERSHEY_SIMPLEX, .55, (220, 220, 220), 1, cv2.LINE_AA)
        rows.append(im)
    p = wd / "art_sheet.jpg"; cv2.imwrite(str(p), np.vstack(rows)[..., ::-1]); print(p)

def mix(c, out, plan, video, dst):
    ev = [e for s in out for e in s.ev]
    for i, s in enumerate(out):
        k = transition(i, plan); n = {"flare": "shimmer", "iris": "swish", "push": "whoosh", "whip": "whoosh", "zoom": "whoosh", "blur": "swish"}.get(k)
        if n: ev.append((s.start - .08, n, .8))
    g = float(plan.get("sfx", 1.0)); ev += [(f["at"], f["name"], f.get("gain", 1.0) / max(g, .05)) for f in plan.get("fx", []) if f["name"] in sfx.LEVEL or sys.exit(f"no sound named {f['name']}: {', '.join(sfx.LEVEL)}")]
    x = sfx.track(ev, c.dur, g); w = wave.open(str(c.wd / "sfx.wav"), "wb"); w.setparams((1, 2, sfx.SR, 0, "NONE", "")); w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()
    v = plan.get("clean_voice", True)
    cl = {False: "", True: "highpass=f=70,afftdn=nr=8:nf=-45,",
          "studio": "highpass=f=78,afftdn=nr=12:nf=-42:tn=1,equalizer=f=170:t=q:w=1:g=1.8,equalizer=f=380:t=q:w=1.1:g=-2.6,equalizer=f=3600:t=q:w=1:g=2.4,highshelf=f=9500:g=1.8,deesser=i=0.35,"
                    "acompressor=threshold=-24dB:ratio=3:attack=12:release=160:makeup=3dB,"}[v]
    ins = ["-i", str(video), "-i", str(c.wd / "voice.wav"), "-i", str(c.wd / "sfx.wav")]; extra = []
    fc = f"[1:a]{cl}loudnorm=I=-13.5:TP=-1.5:LRA=9,aresample=48000[v];"
    if plan.get("music"):
        m = Path(plan["music"]); m = m if m.is_absolute() else c.wd / m; ins += ["-stream_loop", "-1", "-ss", str(plan.get("music_start", 0)), "-i", str(m)]
        if not m.exists(): sys.exit(f"music file not found: {m}")
        r = subprocess.run(["ffmpeg", "-ss", str(plan.get("music_start", 0)), "-t", f"{c.dur:.1f}", "-i", str(m), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        lv = [float(x.split("I:")[1].split()[0]) for x in r.splitlines() if "I:" in x and "LUFS" in x]; gain = min(18.0, -16 - lv[-1]) if lv and lv[-1] > -60 else 0.0      # quiet and loud tracks end up equal
        fc += f"[v]asplit[v1][k];[3:a]aresample=48000,volume={gain:.1f}dB,alimiter=limit=0.8:level=0,volume={plan.get('music_volume', .5)},afade=t=in:d=0.8,afade=t=out:st={max(c.dur-1.5,0):.2f}:d=1.5[mu];[mu]equalizer=f=2800:t=q:w=.8:g=-3[mq];[mq][k]sidechaincompress=threshold=0.03:ratio=2.5:attack=40:release=700[d];[v1][2:a][d]amix=inputs=3:normalize=0:duration=longest[m0]"
    else: fc += "[v][2:a]amix=inputs=2:normalize=0:duration=longest[m0]"
    for n, e in enumerate(plan.get("sounds", [])):                 # placed sounds: src, at, from, dur, volume (dB), fade_in, fade_out, lowpass
        p = Path(e["src"]); p = p if p.is_absolute() else c.wd / p
        if not p.exists(): sys.exit(f"sound not found: {p}")
        k = ins.count("-i"); d = float(e["dur"]); ins += ["-ss", str(e.get("from", 0)), "-t", str(d), "-i", str(p)]; fi, fo = e.get("fade_in", .15), e.get("fade_out", .4)
        fc += f";[{k}:a]aresample=48000,aformat=channel_layouts=stereo," + (f"lowpass=f={e['lowpass']}," if e.get("lowpass") else "") + (f"highpass=f={e['highpass']}," if e.get("highpass") else "") + (f"aecho=0.8:0.6:90|170:0.25|0.15," if e.get("echo") else "") + f"volume={e.get('volume', -12)}dB,afade=t=in:d={fi},afade=t=out:st={max(d - fo, 0):.2f}:d={fo},adelay={int(float(e['at']) * 1000)}:all=1[x{n}]"; extra.append(f"[x{n}]")
    fc += f";[m0]{''.join(extra)}amix=inputs={1 + len(extra)}:normalize=0:duration=first" if extra else ";[m0]anull"
    fc += f",alimiter=limit=0.89:level=0,atrim=0:{c.dur:.4f}[o]"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", fc, "-map", "0:v", "-map", "[o]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{c.dur:.4f}", "-movflags", "+faststart", str(dst)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode: sys.exit("audio mix failed:\n" + r.stderr[-1500:])

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("work"); ap.add_argument("plan", nargs="?"); ap.add_argument("--art", action="store_true", help="contact sheet of the .svg drawings in WORKDIR"); ap.add_argument("--check", action="store_true"); ap.add_argument("--sheet", action="store_true"); ap.add_argument("--still", type=float, nargs="+"); ap.add_argument("--scenes", type=lambda s: {int(x) for x in s.split(",")}); ap.add_argument("--out"); ap.add_argument("--force", action="store_true"); ap.add_argument("--budget", type=float, default=0, help="stop cleanly after this many seconds; run again to continue"); a = ap.parse_args()
    wd = Path(a.work)
    if a.art: return art_sheet(wd, json.loads(Path(a.plan).read_text(encoding="utf-8")) if a.plan else {})
    if not a.plan: ap.error("a plan is needed")
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8")); c, out = build(wd, plan); bad, warn = check(c, out, plan)
    for w in warn: print("warning:", w)
    for b in bad: print("ERROR:", b)
    if not bad: print(f"plan ok: {len(out)} scenes, {c.dur:.1f}s")
    if a.still:
        for t, i, im in grab(c, out, plan, a.still): p = wd / f"still_{t:.2f}.jpg"; cv2.imwrite(str(p), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92]); print(p)
    if a.sheet: sheet(c, out, plan, wd / "sheet.jpg", a.scenes)
    if not a.out: sys.exit(1 if bad and a.check else 0)
    if bad and not a.force: sys.exit("fix the errors above, or pass --force")
    cache = wd / "segments"; cache.mkdir(exist_ok=True); code = b"".join((Path(__file__).parent / f).read_bytes() for f in ("grade.py", "engine.py", "kinetic.py", "scenes.py", "render.py")) + (wd / "analysis.json").read_bytes(); jobs, segs = [], []
    for i, s in enumerate(plan["scenes"]):
        prev = plan["scenes"][i - 1] if i and transition(i, plan) != "cut" else None; key = json.dumps([s, prev, i, len(out), transition(i, plan), plan.get("theme"), plan.get("accent"), plan.get("font"), plan.get("grade"), [plan.get(k) for k in ("design", "background", "icon_style", "motion", "anim")], drawings(wd, s, prev)], sort_keys=True, ensure_ascii=False).encode()
        p = cache / f"{hashlib.sha1(code + key).hexdigest()[:16]}.mp4"; segs.append(p); 
        if not p.exists(): jobs.append((str(wd), plan, i, p))
    t0 = time.time(); print(f"rendering {len(jobs)} of {len(segs)} scenes", flush=True); left = list(jobs); nw = max(1, min(os.cpu_count() or 1, 4)); done = 0
    with ProcessPoolExecutor(nw) as ex:
        run = {}
        while left or run:
            while left and len(run) < nw and not (a.budget and time.time() - t0 > a.budget): j = left.pop(0); run[ex.submit(segment, j)] = j
            if not run: break
            for f in [f for f in run if f.done()]: i = f.result(); run.pop(f); done += 1; print(f"  scene {i+1} done ({done}/{len(jobs)}, {time.time()-t0:.0f}s)", flush=True)
            time.sleep(.05)
    if left: sys.exit(f"PAUSED: {len(left)} scenes left. Run the same command again to continue.")
    lst = wd / "list.txt"; lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in segs), encoding="utf-8"); v = wd / "video.mp4"; subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(v)], check=True)
    mix(c, out, plan, v, a.out); design.remember(plan, str(wd.resolve())); print(f"done in {time.time()-t0:.0f}s -> {a.out}")

if __name__ == "__main__": main()
