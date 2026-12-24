"""Renders the quote reels that are due now into media/q/ (run before post.py qqueue).
The renderer is deterministic, so a reel looks the same wherever it is made."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H + "/engine"); sys.path.insert(0, os.path.dirname(H) + "/queue")
sys.argv = [sys.argv[0], H]
import render, post
plan = {p["id"]: p for p in json.load(open(H + "/engine/plan.json"))}
out = os.environ.get("OUT", "media/q"); os.makedirs(out, exist_ok=True)
for it in post.due(extra=30):
    if it["id"] not in plan: continue        # ready-made video, posted from its own link
    p = plan[it["id"]]; f = f"{out}/{it['file']}"
    render.go(p, p["style"], f, f"{H}/engine/music/{p['music'].replace('.wav', '.mp3')}",
              int(p["id"][1:]), "mind after midnight", p["mstart"])
    print("rendered", f)
