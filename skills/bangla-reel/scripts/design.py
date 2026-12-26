"""Gives every video its own look, and remembers past ones so they are not repeated.
   python design.py suggest "honey, organic, Africa" [--n 3]     looks that fit the subject and differ from recent videos
                                                                  (colour stays the house gold; add --colour to vary it too)
   python design.py history                                      what the last videos used"""
import csv, hashlib, json, os, random, re, sys, time
from pathlib import Path
for _o in (sys.stdout, sys.stderr):             # Bangla in a Windows console
    if hasattr(_o, "reconfigure"): _o.reconfigure(encoding="utf-8", errors="replace")
DATA = Path(__file__).resolve().parent.parent / "assets/data/directions.csv"
STORE = Path(os.environ.get("BANGLA_REEL_HISTORY", Path.home() / ".bangla-reel/history.json"))
KEYS = ("design", "background", "icon_style", "motion", "anim", "font"); KEEP, RECENT = 30, 4

def load():
    try: return json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, ValueError): return []

def facts(plan):
    icons, art = [], []
    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("icon", "svg") and isinstance(x, str): (art if k == "svg" or x.endswith(".svg") else icons).append(x)
                walk(x)
            if "name" in v and "at" in v and "x" in v: icons.append(v["name"])
        elif isinstance(v, list):
            for x in v: walk(x)
    walk(plan["scenes"]); return dict(look={k: plan.get(k) for k in KEYS}, colour=plan.get("accent") or plan.get("theme", "yellow"), icons=icons, art=art, types=[s["type"] for s in plan["scenes"]])

def remember(plan, job):
    h = [x for x in load() if x["job"] != job]; h.append(dict(job=job, when=time.strftime("%Y-%m-%d"), **facts(plan)))
    try: STORE.parent.mkdir(parents=True, exist_ok=True); STORE.write_text(json.dumps(h[-KEEP:], ensure_ascii=False), encoding="utf-8")
    except OSError: pass                                   # a read-only home must never cost someone their render

def repeats(plan, job):
    f, out = facts(plan), []; past = [x for x in load() if x["job"] != job][-RECENT:]
    twice = sorted({i for i in f["icons"] if f["icons"].count(i) > 1})
    if twice: out.append(f"icon used more than once in this video: {', '.join(twice)}")
    if len(f["icons"]) >= 2 and not f["art"]: out.append("every icon is from the stock set: draw at least the main ones for this subject (references/art.md)")
    old = sorted({i for x in past for i in x["icons"]} & set(f["icons"]))
    if old: out.append(f"icon already used in a recent video: {', '.join(old)}")
    for x in past:
        same = [k for k in KEYS[:5] if x["look"].get(k) == f["look"].get(k)]
        if len(same) >= 4: out.append(f"looks like the video of {x['when']} (same {', '.join(same)}): run design.py suggest"); break
    return out

def suggest(topic, n, colour=False):
    text = topic.lower(); rows = list(csv.DictReader(open(DATA, encoding="utf-8"))); words = set(re.findall(r"[\w\u0980-\u09ff]+", text))
    def score(r):
        ks = [k.strip().lower() for k in r["keywords"].split(";")]; return sum(3 if k in words else 2 if len(k) > 3 and k in text else 1 if len(k) > 4 and any(w.startswith(k[:5]) for w in words) else 0 for k in ks)
    rank = sorted(rows, key=score, reverse=True); hit = [r for r in rank if score(r) > 0][:3] or [r for r in rows if r["topic"] == "general"]
    past = load()[-RECENT:]; rng = random.Random(int(hashlib.sha1((topic + str(len(load()))).encode()).hexdigest(), 16)); used = {k: [x["look"].get(k) for x in past] for k in KEYS}; used["colour"] = [x["colour"] for x in past]; out = []
    def pick(k, options):
        o = [x.strip() for x in options.split(";")]; taken = used[k] + [d["set"].get("accent" if k == "colour" else k) for d in out]; rng.shuffle(o); return min(o, key=lambda x: sum(2 + i for i, u in enumerate(taken) if u == x))
    for i in range(n):
        r = hit[i % len(hit)]; out.append(dict(topic=r["topic"], mood=r["mood"], set=dict(**({"accent": pick("colour", r["accents"])} if colour else {}), **{k: pick(k, r[k]) for k in KEYS}), draw=[m.strip() for m in r["draw"].split(";")], moves=r["moves"], scenes=r["scenes"]))
    return out

def main():
    if len(sys.argv) > 2 and sys.argv[1] == "suggest":
        n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 3
        for i, d in enumerate(suggest(sys.argv[2], n, "--colour" in sys.argv), 1): print(f"--- look {i}: {d['topic']} | {d['mood']}\nplan settings: {json.dumps(d['set'])[1:-1]}\nideas to draw: {', '.join(d['draw'])}\nhow they move: {d['moves']}\ngood scenes: {d['scenes']}\n")
        used = sorted({i for x in load()[-RECENT:] for i in x["icons"]}); print("stock icons to avoid (used recently):", ", ".join(used) or "none")
    elif len(sys.argv) > 1 and sys.argv[1] == "history":
        for x in load(): print(x["when"], x["colour"], json.dumps(x["look"]), "| icons:", ", ".join(x["icons"]) or "-", "| drawn:", len(x["art"]))
    else: print(__doc__)

if __name__ == "__main__": main()
