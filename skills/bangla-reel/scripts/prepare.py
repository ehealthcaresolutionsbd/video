"""Step 1. Normalise the raw video, cut out the speaker, time every word.
   python prepare.py RAW.mp4 SCRIPT.srt WORKDIR [--crop-x 0.5] [--no-matte]"""
import argparse, json, re, subprocess, sys
from pathlib import Path
import cv2, numpy as np
from engine import W, H, FPS, ROOT

def run(c):
    r = subprocess.run(c, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode: sys.exit("ffmpeg failed:\n" + r.stderr[-1500:])
    return r.stdout

def probe(p):
    d = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(p)]))
    v = next(s for s in d["streams"] if s["codec_type"] == "video"); w, h = v["width"], v["height"]
    rot = next((abs(int(x["rotation"])) for x in v.get("side_data_list", []) if "rotation" in x), 0)
    if rot in (90, 270): w, h = h, w
    return dict(w=w, h=h, dur=float(d["format"]["duration"]), hdr=v.get("color_transfer") in ("arib-std-b67", "smpte2084"), audio=any(s["codec_type"] == "audio" for s in d["streams"]))

def srt(path):
    s = Path(path).read_text(encoding="utf-8-sig").replace("\r", ""); ts = r"(?:(\d+):)?(\d+):(\d+)[,.](\d+)"; cues = []
    for m in re.finditer(ts + r"\s*-+>\s*" + ts + r"[^\n]*\n(.*?)(?=\n\s*\n|\n\s*\d+\s*\n\s*(?:\d+:)?\d+:\d+[,.]\d+\s*-+>|\n```|\Z)", s, re.S):
        g = m.groups(); f = lambda a: int(a[0] or 0) * 3600 + int(a[1]) * 60 + int(a[2]) + float("0." + a[3])
        text = " ".join(re.sub(r"<[^>]+>", "", g[8]).split())
        if text: cues.append(dict(start=f(g[:4]), end=f(g[4:8]), text=text))
    if not cues: sys.exit("No subtitles found in the SRT. Expected blocks like:\n1\n00:00:00,000 --> 00:00:02,500\nকথা")
    return cues

def time_words(cues, wav, dur):
    """Spread each cue's words over the moments where there is actually speech."""
    hop = 160; n = len(wav) // hop
    e = np.sqrt((wav[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12); e = np.convolve(e, np.ones(5) / 5, "same")
    thr = max(np.percentile(e, 12) * 2.2, np.percentile(e, 92) * .09); voiced = e > thr; out = []
    for ci, c in enumerate(cues):
        ws = c["text"].split(); a, b = int(c["start"] * 100), min(int(c["end"] * 100), n)
        idx = np.arange(a, max(b, a + 1)); v = voiced[a:b].astype(float) if b > a else np.ones(1)
        cum = np.cumsum(v + .04); cum = cum / cum[-1]
        weight = np.array([len(re.sub(r"[^\w\u0980-\u09ff]", "", w)) + 1.6 for w in ws], float); fr = np.r_[0, np.cumsum(weight)[:-1]] / weight.sum()
        for w, f in zip(ws, fr): out.append(dict(w=w, t=round(float(idx[min(np.searchsorted(cum, f + 1e-6), len(idx) - 1)]) / 100, 2), cue=ci + 1))
    return out

TONEMAP = "zscale=t=linear:npl=100,tonemap=hable:desat=0,zscale=p=bt709:t=bt709:m=bt709:r=tv,eq=saturation=0.74"      # per-channel tone mapping oversaturates skin
if "zscale" not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout:      # some builds (Homebrew) lack it
    TONEMAP = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,eq=contrast=1.08:saturation=1.2"
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-g", "30", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]

def look(video, dur):
    """Speaker position in the untouched frame: median head top, centre x, head width, as pixels of the source."""
    cap = cv2.VideoCapture(str(video)); got = []
    for f in np.linspace(.08, .92, 13):
        cap.set(cv2.CAP_PROP_POS_MSEC, f * dur * 1000); ok, fr = cap.read()
        if not ok: continue
        h = head(Matte()(fr[..., ::-1].copy())); sh, sw = fr.shape[:2]
        if h: got.append((h[0] / H * sh, h[1] / W * sw, h[2] / 1.45 / W * sw))
    return np.median(got, 0) if got else None

def extend(video, out, dur, sw, sh, top, cx, hdr):
    """Wide close-up -> 9:16 with room for text: enlarge the speaker less, and grow the background upward from the top rows."""
    s = max((H - 540) / max(sh - top, 1), W / sw); s = min(s, H / sh); cw = min(sw, round(W / s)); h = min(H, round(sh * s)); ext = H - h
    x0 = int(min(max(cx - cw / 2, 0), sw - cw)); vf = (TONEMAP + "," if hdr else "") + f"fps={FPS},crop={cw}:{sh}:{x0}:0,scale={W}:{h}:flags=lanczos:out_range=tv,format=yuv444p,scale=in_color_matrix=bt709:in_range=tv,format=rgb24"
    a = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-vf", vf, "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    b = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", *X264, str(out)], stdin=subprocess.PIPE)
    fe = 90; calm = (np.linspace(0, 1, ext + fe, dtype=np.float32) ** 2.2)[:, None, None]; ramp = (np.linspace(0, 1, fe, dtype=np.float32) ** 1.5)[:, None, None]; old = None; g = np.random.default_rng(0).normal(0, 1.6, (ext + fe, W, 1)).astype(np.float32)
    while True:
        r = a.stdout.read(W * h * 3)
        if len(r) < W * h * 3: break
        f = np.frombuffer(r, np.uint8).reshape(h, W, 3); row = f[:14].astype(np.float32).mean(0); row = cv2.GaussianBlur(row[None], (0, 0), 60, borderType=cv2.BORDER_REPLICATE)[0]
        old = row if old is None else .85 * old + .15 * row
        o = np.empty((H, W, 3), np.uint8); o[ext:] = f; flat = np.median(old, 0); wall = flat + (old[None] - flat) * calm + g
        o[:ext] = np.clip(wall[:ext], 0, 255); o[ext:ext + fe] = np.clip(wall[ext:] * (1 - ramp) + f[:fe] * ramp, 0, 255); b.stdin.write(o.tobytes())
    b.stdin.close()
    if b.wait() or a.wait(): sys.exit("ffmpeg failed while extending the background")
    print(f"wide close-up: background extended {ext}px upward for text (use --layout crop for a plain crop)")

class Matte:
    def __init__(self): self.net = cv2.dnn.readNetFromTFLite(str(ROOT / "assets/models/selfie_segmentation.tflite")); self.prev = None
    def __call__(self, rgb):
        self.net.setInput(cv2.dnn.blobFromImage(rgb, 1 / 255, (256, 256))); m = self.net.forward().reshape(256, 256).astype(np.float32)
        self.prev = m if self.prev is None else np.where(np.abs(m - self.prev) > .35, m, .65 * m + .35 * self.prev); return self.prev

def head(m):
    """top y, centre x, head height in output pixels, from a 256x256 matte"""
    b = (m > .6).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(b)
    if n < 2: return None
    k = 1 + int(np.argmax(st[1:, 4]))
    if st[k, 4] < 1500: return None
    b = lab == k; rows = b.sum(1); ok = np.where(rows > 12)[0]
    if not len(ok): return None
    top = ok[0]; z = b[top + 6:top + 30]
    if not z.any(): return None
    wd = np.median(z.sum(1)); w = np.convolve(rows[top:].astype(float), np.ones(5) / 5, "same"); m = 0      # hair band; widen to the whole face if a neck follows
    for r in w[4:-4]:
        m = max(m, r)
        if m > 2.1 * wd: break                     # ran into the shoulders
        if r < .86 * m and m > wd: wd = m; break   # past the cheeks, at the chin
    wd *= W / 256; xs = np.where(z)[1]
    return top * H / 256, float(np.median(xs)) * W / 256, float(np.clip(wd * 1.45, 260, 820))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("srt"); ap.add_argument("work"); ap.add_argument("--crop-x", type=float); ap.add_argument("--layout", choices=("auto", "crop", "extend"), default="auto"); ap.add_argument("--no-matte", action="store_true"); a = ap.parse_args()
    wd = Path(a.work); wd.mkdir(parents=True, exist_ok=True); I = probe(a.video); cues = srt(a.srt); print(f"video {I['w']}x{I['h']} {I['dur']:.1f}s hdr={I['hdr']}  |  {len(cues)} cues")
    if not I["audio"]: sys.exit("The video has no audio track.")
    for i, c in enumerate(cues):
        if c["start"] >= I["dur"]: sys.exit(f"SRT cue {i+1} starts at {c['start']:.1f}s but the video is {I['dur']:.1f}s long. Wrong SRT, or timestamps are off.")
        if i and c["start"] < cues[i - 1]["end"] - .05: c["start"] = min(cues[i - 1]["end"], c["end"] - .1)
    if I["dur"] - cues[-1]["end"] > 4: print(f"WARNING: last {I['dur']-cues[-1]['end']:.1f}s of the video has no subtitles")
    if min(I["w"], I["h"]) < 700: print("WARNING: low-resolution source, the result will look soft")
    cx, base, mode = a.crop_x, wd / "base.mp4", a.layout; L = None
    if I["w"] / I["h"] > .6:                                       # landscape/square: keep the speaker in frame
        L = look(a.video, I["dur"])
        if cx is None: cx = float(L[1] / I["w"]) if L is not None else .5
        if mode == "auto": mode = "extend" if L is not None and (L[0] / I["h"] < .14 or L[2] * H / I["h"] > .55 * W) else "crop"
    else: mode = "crop"
    if mode == "extend": extend(a.video, base, I["dur"], I["w"], I["h"], L[0] if L is not None else 0, cx * I["w"], I["hdr"])
    else:
        cx = .5 if cx is None else cx; vf = [TONEMAP] if I["hdr"] else []
        if L is not None: print(f"wide source: cropping to 9:16 around x={cx:.2f} (override with --crop-x)")
        vf += [f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={W}:{H}:x='min(max(in_w*{cx:.4f}-{W}/2,0),in_w-{W})':y=(in_h-{H})/2", f"fps={FPS}", "setsar=1"]
        run(["ffmpeg", "-y", "-v", "error", "-i", a.video, "-map", "0:v:0", "-vf", ",".join(vf), "-an", *X264, str(base)])
    run(["ffmpeg", "-y", "-v", "error", "-i", a.video, "-vn", "-ac", "2", "-ar", "48000", str(wd / "voice.wav")])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wd / "voice.wav"), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout; words = time_words(cues, np.frombuffer(raw, np.float32), I["dur"])
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(base), "-vf", "scale=256:256:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE); M = None if a.no_matte else Matte(); ms, tr, n, lum = [], [], 0, []
    while True:
        b = p.stdout.read(256 * 256 * 3)
        if len(b) < 256 * 256 * 3: break
        f = np.frombuffer(b, np.uint8).reshape(256, 256, 3); n += 1; lum.append(float(f[:80].mean()))
        if M: m = M(f); ms.append((m * 255).astype(np.uint8)); tr.append(head(m))
    if n == 0: sys.exit("Could not decode the video.")
    found = sum(x is not None for x in tr) / n
    if ms: np.save(wd / "matte.npy", np.stack(ms))
    d = np.array([x if x else (np.nan,) * 3 for x in tr] or [(np.nan,) * 3] * n, float)
    for j, dv in enumerate((420, 540, 420)):
        c = d[:, j]; g = ~np.isnan(c); c[~g] = np.interp(np.where(~g)[0], np.where(g)[0], c[g]) if g.any() else dv
    k = np.hanning(17); k /= k.sum(); d = np.stack([np.convolve(np.pad(d[:, j], 8, "edge"), k, "valid") for j in range(3)], 1)
    json.dump(dict(frames=n, dur=n / FPS, matte=bool(ms) and found > .5, track=np.round(d, 1).tolist(), words=words, cues=cues), open(wd / "analysis.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"speaker found in {found:.0%} of frames | head top y≈{np.median(d[:,0]):.0f}, x≈{np.median(d[:,1]):.0f} | brightness behind top text {np.mean(lum):.0f}/255\n")
    for i, c in enumerate(cues): print(f"[{i+1}] {c['start']:.2f}-{c['end']:.2f}  " + "  ".join(f"{w['w']}@{w['t']:.2f}" for w in words if w["cue"] == i + 1))
    k = max(1, round(I["dur"] / 24)); sheet = wd / "source_sheet.jpg"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(base), "-vf", f"fps=1/{k},scale=180:-1,tile=8x{max(1, int(np.ceil(np.floor(I['dur']/k)/8)))}", "-frames:v", "1", str(sheet)]); print(f"\nlook at {sheet} (one frame every {k}s, left to right), then write the plan")

if __name__ == "__main__": main()
