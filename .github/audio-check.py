import json, os, urllib.parse, urllib.request
tok, uid = os.environ["T1"], "17841427784250425"
def get(u):
    try: return json.load(urllib.request.urlopen(u, timeout=40))
    except urllib.error.HTTPError as e: return json.loads(e.read() or b"{}")
B = "https://graph.facebook.com/v25.0/ig_audio?"
def show(d): return [(x["audio_id"], x.get("title"), x.get("display_artist"), x["duration_in_ms"] // 1000) for x in d.get("audio", [])]
u = B + urllib.parse.urlencode({"audio_type": "music", "user_id": uid, "access_token": tok, "limit": 50}); seen = 0
print("TRENDING")
for _ in range(5):
    d = get(u)
    for r in show(d): print(*r, sep=" | ")
    if d.get("error"): print(str(d["error"]).replace(tok, "***"))
    u = d.get("paging", {}).get("next")
    if not u: break
for q in ["Blinding Lights The Weeknd", "Cornfield Chase", "Snowfall Oneheart", "After Dark Mr Kitty", "cinematic tension", "dark ambient piano", "epic documentary", "sad piano"]:
    d = get(B + urllib.parse.urlencode({"audio_type": "music", "user_id": uid, "access_token": tok, "search_query": q}))
    print("SEARCH", q, show(d)[:5])
