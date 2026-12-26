"""End-to-end check on a synthetic clip: prepare, check, preview, render. python tests/smoke.py OUTDIR"""
import json, os, subprocess, sys
from pathlib import Path
for _o in (sys.stdout, sys.stderr):             # Bangla in a Windows console
    if hasattr(_o, "reconfigure"): _o.reconfigure(encoding="utf-8", errors="replace")
S = Path(__file__).resolve().parent.parent / "skills/bangla-reel/scripts"; O = Path(sys.argv[1]).resolve(); O.mkdir(parents=True, exist_ok=True); J = O / "job"
os.environ["BANGLA_REEL_HISTORY"] = str(O / "history.json")
def run(*c):
    print("+", *c[:4], flush=True); r = subprocess.run([str(x) for x in c])
    if r.returncode: sys.exit(f"failed: {c}")
run("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=25:d=6", "-f", "lavfi", "-i", "sine=f=220:d=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", O / "raw.mp4")
(O / "s.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nক্ষুদ্র ব্যবসায় স্বাস্থ্য\n\n2\n00:00:02,000 --> 00:00:04,000\nমৃত্যুর কারণ দাঁড়ায়\n\n3\n00:00:04,000 --> 00:00:06,000\nখাঁটি মধু\n", encoding="utf-8")
run(sys.executable, S / "prepare.py", O / "raw.mp4", O / "s.srt", J)
(J / "leaf.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><path d="M30 176Q40 70 160 20q10 90-60 126-34 16-56 10z" fill="{{a2}}"/></svg>', encoding="utf-8")
plan = {"accent": "#1FA2FF", "design": "offset", "background": "dots", "icon_style": "duotone", "motion": "drop", "grade": "cinematic", "clean_voice": "studio", "fx": [{"at": 1, "name": "boom"}], "scenes": [
    {"type": "talk", "start": 0, "text": "ক্ষুদ্র | *ব্যবসায়* | স্বাস্থ্য"},
    {"type": "cards", "start": 2, "items": [{"icon": "leaf.svg", "label": "মৃত্যুর"}, {"icon": "clock", "label": "কারণ", "mark": "no"}]},
    {"type": "artwork", "start": 4, "text": "*খাঁটি মধু*", "art": [{"svg": "leaf.svg", "size": 400, "y": 700, "loop": "swing"}, {"svg": "leaf.svg", "swarm": {"n": 6, "vx": 90}, "alpha": 0.4}]}]}
(O / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
run(sys.executable, S / "design.py", "suggest", "মধু honey")
run(sys.executable, S / "render.py", J, O / "plan.json", "--check", "--sheet"); run(sys.executable, S / "render.py", J, O / "plan.json", "--out", O / "reel.mp4")
d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", str(O / "reel.mp4")], capture_output=True, text=True).stdout)["streams"]
assert (d[0]["width"], d[0]["height"]) == (1080, 1920) and all(abs(float(s["duration"]) - 6) < .1 for s in d), d
run("ffmpeg", "-y", "-v", "error", "-i", O / "reel.mp4", "-vf", "fps=1,scale=270:-1,tile=6x1", "-frames:v", "1", O / "reel.jpg")
print("SMOKE TEST OK on", sys.platform)
