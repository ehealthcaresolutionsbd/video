"""Optional step 0. Remove long pauses and bad takes, and shift the SRT to match. The original is never changed.
   python cut.py RAW.mp4 SCRIPT.srt OUTDIR [--pause 0.7] [--drop 12.3-15.1 ...] [--keep 20-26 ...] [--dry]"""
import argparse, subprocess, sys, wave
from pathlib import Path
import numpy as np
from prepare import probe, srt, run, TONEMAP, X264
FPS, SR = 30, 48000; SPF = SR // FPS

def span(s):
    a, _, b = s.partition("-")
    try: a, b = float(a), float(b)
    except ValueError: sys.exit(f"'{s}' should look like 12.3-15.1 (seconds)")
    if b <= a: sys.exit(f"'{s}': the end must come after the start")
    return a, b

def stamp(t): ms = round(t * 1000); return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("srt"); ap.add_argument("out"); ap.add_argument("--pause", type=float, default=.7, help="cut silences longer than this; 0 = leave pauses"); ap.add_argument("--air", type=float, default=.16, help="silence left on each side of a cut"); ap.add_argument("--drop", type=span, nargs="*", default=[]); ap.add_argument("--keep", type=span, nargs="*", default=[]); ap.add_argument("--dry", action="store_true"); a = ap.parse_args()
    I = probe(a.video); cues = srt(a.srt); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if not I["audio"]: sys.exit("The video has no audio track.")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-vn", "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True).stdout; pcm = np.frombuffer(raw, np.int16).reshape(-1, 2)
    n = min(int(I["dur"] * FPS), len(pcm) // SPF); mono = pcm[:n * SPF].astype(np.float32).mean(1) / 32768; keep = np.ones(n, bool)
    if a.pause > 0:
        e = np.sqrt((mono.reshape(n, SPF) ** 2).mean(1)); loud = np.percentile(e, 92); floor = np.percentile(e, 5); quiet = e < max(floor * 1.8, loud * .06); air = round(a.air * FPS); i = 0
        while i < n:
            if not quiet[i]: i += 1; continue
            j = i
            while j < n and quiet[j]: j += 1
            if (j - i) / FPS > a.pause: keep[(0 if i == 0 else i + air):(n if j == n else j - air)] = False
            i = j
    ix = lambda s: slice(max(0, round(s[0] * FPS)), min(n, round(s[1] * FPS)))
    for s in a.keep: keep[ix(s)] = True
    for s in a.drop: keep[ix(s)] = False
    if not keep.any(): sys.exit("That would remove the whole video.")
    ed = np.flatnonzero(np.diff(np.r_[0, keep.astype(int), 0])); runs = list(zip(ed[::2], ed[1::2])); gone = np.flatnonzero(np.diff(np.r_[0, (~keep).astype(int), 0]))
    for x, y in zip(gone[::2], gone[1::2]): print(f"cut {x/FPS:.2f}-{y/FPS:.2f}s ({(y-x)/FPS:.2f}s)" + "".join(f"  | inside cue: {c['text']}" for c in cues if x / FPS < (c["start"] + c["end"]) / 2 < y / FPS))
    print(f"{n/FPS:.1f}s -> {keep.sum()/FPS:.1f}s, {len(gone)//2} cuts")
    if a.dry: return
    f = 6 * SR // 1000; ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]; parts = []     # 6 ms fades: no clicks at the joins
    for x, y in runs: p = pcm[x * SPF:y * SPF].astype(np.float32); p[:f] *= ramp; p[-f:] *= ramp[::-1]; parts.append(p)
    w = wave.open(str(out / "cut.wav"), "wb"); w.setparams((2, 2, SR, 0, "NONE", "")); w.writeframes(np.concatenate(parts).astype(np.int16).tobytes()); w.close()
    sel = "+".join(f"between(n,{x},{y-1})" for x, y in runs); (out / "cut.filter").write_text(f"[0:v:0]" + (TONEMAP + "," if I["hdr"] else "") + f"fps={FPS},select='{sel}',setpts=N/{FPS}/TB[v]", encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-i", a.video, "-i", str(out / "cut.wav"), "-filter_complex", (out / "cut.filter").read_text(encoding="utf-8"), "-map", "[v]", "-map", "1:a", "-r", str(FPS), *X264, "-c:a", "aac", "-b:a", "256k", str(out / "cut.mp4")])
    cum = np.r_[0, np.cumsum(keep)] / FPS; at = lambda t: float(np.interp(t * FPS, np.arange(n + 1), cum)); k = 0; o = []
    for c in cues:
        s, e = at(c["start"]), at(c["end"])
        if e - s > .12: k += 1; o.append(f"{k}\n{stamp(s)} --> {stamp(e)}\n{c['text']}\n")
    (out / "cut.srt").write_text("\n".join(o), encoding="utf-8"); print(f"wrote {out/'cut.mp4'} and {out/'cut.srt'} ({k} of {len(cues)} cues)")

if __name__ == "__main__": main()
