"""Cinematic colour: one 3D LUT for every shot (speaker, B-roll, pictures), then bloom, vignette and grain."""
import hashlib, subprocess, sys
from pathlib import Path
import cv2, numpy as np
from engine import W, H, FPS
N = 33
LOOKS = {   # shadow tint, highlight tint, contrast, saturation, black lift
    "cinematic": dict(sh=(-.030, .004, .024), hi=(.034, .010, -.034), con=.34, sat=.94, lift=.012),     # teal shadows, warm skin
    "warm":      dict(sh=(.006, -.002, -.004), hi=(.034, .012, -.036), con=.26, sat=.98, lift=.014),
    "moody":     dict(sh=(-.022, .004, .020), hi=(.014, .004, -.014), con=.42, sat=.74, lift=.020),
}

def lut(look):
    """N^3 x 3 table indexed [r][g][b], values 0..1."""
    p = LOOKS[look]; g = np.linspace(0, 1, N, dtype=np.float32); r, gg, b = np.meshgrid(g, g, g, indexing="ij"); c = np.stack([r, gg, b], -1)
    y = (c * (.2126, .7152, .0722)).sum(-1, keepdims=True); mx, mn = c.max(-1, keepdims=True), c.min(-1, keepdims=True); s = (mx - mn) / (mx + 1e-5)
    curve = lambda x: x + p["con"] * (x * x * (3 - 2 * x) - x) - .10 * np.clip(x - .78, 0, 1) ** 1.2      # S-curve with a soft shoulder
    y2 = curve(y); c = c * (y2 / (y + 1e-4)) * .55 + curve(c) * .45
    lum = (c * (.2126, .7152, .0722)).sum(-1, keepdims=True); blue = np.clip((b - np.maximum(r, gg))[..., None] * 2.2, 0, 1); green = np.clip((gg - np.maximum(r, b))[..., None] * 2.2, 0, 1)
    c = lum + (c - lum) * (p["sat"] * (1 + .12 * (1 - s)) * (1 - .22 * blue - .28 * green))
    c = c + blue * np.array((-.012, .028, -.022), np.float32)                                              # blues lean teal
    c = c + np.array(p["sh"], np.float32) * np.clip(1 - lum / .55, 0, 1) * np.clip(lum / .06, 0, 1) + np.array(p["hi"], np.float32) * np.clip((lum - .28) / .55, 0, 1)
    return np.clip(c * (1 - p["lift"]) + p["lift"], 0, 1).astype(np.float32)

def cube(look, path):
    t = lut(look).transpose(2, 1, 0, 3).reshape(-1, 3)             # .cube runs red fastest
    Path(path).write_text(f"LUT_3D_SIZE {N}\n" + "\n".join("%.5f %.5f %.5f" % tuple(v) for v in t) + "\n", encoding="utf-8")

def picture(rgb, look):
    """Same LUT for a still (RGB or RGBA uint8), trilinear."""
    t = lut(look); x = rgb[..., :3].astype(np.float32) / 255 * (N - 1); i = np.minimum(x.astype(int), N - 2); f = x - i; o = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): o = o + t[i[..., 0] + a, i[..., 1] + b, i[..., 2] + c] * (np.where(a, f[..., 0], 1 - f[..., 0]) * np.where(b, f[..., 1], 1 - f[..., 1]) * np.where(c, f[..., 2], 1 - f[..., 2]))[..., None]
    out = rgb.copy(); out[..., :3] = (np.clip(o, 0, 1) * 255).astype(np.uint8); return out

def chain(wd, look, until=None):
    """ffmpeg graph from [in] to [out]. After `until` seconds (a logo outro) the picture is left alone."""
    f = Path(wd) / f"{look}.cube"; cube(look, f); en = f":enable='lt(t,{until})'" if until else ""
    return (f"[in]lut3d=file='{f.as_posix().replace(':', chr(92) + ':')}':interp=tetrahedral{en},vignette=angle=0.52{en},format=gbrp,split[a][b];[b]scale=270:480:flags=area,curves=all='0/0 0.62/0 1/0.85',gblur=sigma=9,scale={W}:{H}:flags=bilinear,format=gbrp[g];"
            f"[a][g]blend=all_mode=screen:all_opacity=0.30{en},format=yuv444p,noise=c0s=6:c0f=t{en}[out]")

ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-g", "30", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-an"]

def run(c, out):
    tmp = str(out) + ".tmp.mp4"; r = subprocess.run(c + [tmp], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode: sys.exit("ffmpeg failed:\n" + r.stderr[-1500:])
    Path(tmp).replace(out)

def base(wd, look, until):
    src, st = Path(wd) / "base.mp4", (Path(wd) / "base.mp4").stat(); h = hashlib.sha1((Path(__file__).read_text(encoding="utf-8") + f"{look}{until}{st.st_size}{st.st_mtime_ns}").encode()).hexdigest()[:10]; out = Path(wd) / f"graded_{h}.mp4"
    if not out.exists(): print("grading the footage...", flush=True); run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", "[0:v]format=gbrp[in];" + chain(wd, look, until) + ";[out]format=yuv420p[v]", "-map", "[v]", *ENC], out)
    return out

def clip(wd, src, t, dur, box=None, speed=1.0, look=None, exposure=1.0):
    """Cut a B-roll shot to 1080x1920/30 once and cache it. box=[x,y,w]: 9:16 window in source pixels."""
    src = Path(src) if Path(src).is_absolute() else Path(wd) / src
    if not src.exists(): sys.exit(f"footage not found: {src}")
    d = Path(wd) / "clips"; d.mkdir(exist_ok=True); h = hashlib.sha1((Path(__file__).read_text(encoding="utf-8") + repr((str(src), src.stat().st_size, t, dur, box, speed, look, exposure))).encode()).hexdigest()[:12]; out = d / f"{h}.mp4"
    if not out.exists():
        crop = f"crop={int(box[2])}:{int(box[2] * 16 / 9)}:{int(box[0])}:{int(box[1])}," if box else ""
        g = f"[0:v]{crop}setpts=(PTS-STARTPTS)/{speed},fps={FPS},hqdn3d=3:2:5:4,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},unsharp=5:5:0.4,eq=brightness={(exposure - 1) * .18:.3f}:gamma={exposure:.3f},setsar=1,format=gbrp[in];"
        g += chain(wd, look) if look else "[in]null[out]"
        still = src.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
        run(["ffmpeg", "-y", "-v", "error", *(["-loop", "1", "-framerate", str(FPS)] if still else ["-ss", f"{t:.3f}"]), "-t", f"{dur * speed + .4:.3f}", "-i", str(src), "-filter_complex", g + f";[out]tpad=stop_mode=clone:stop_duration=1,trim=duration={dur + .4:.3f},format=yuv420p[v]", "-map", "[v]", *ENC], out)
    return out
