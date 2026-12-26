"""Search icon names: python icons.py money bank phone"""
import json, sys
from pathlib import Path
names = json.loads((Path(__file__).resolve().parent.parent / "assets/icons/icons.json").read_text(encoding="utf-8"))
for q in sys.argv[1:]: print(f"{q}: " + (", ".join(n for n in names if q.lower() in n)[:900] or "nothing, try a synonym"))
