import json, os, urllib.parse, urllib.request
A = [("tech", "17841427784250425", os.environ["T1"]), ("quotes", "17841446546791913", os.environ["T2"])]
Q = ["", "Interstellar", "Hans Zimmer", "The Weeknd", "Billie Eilish", "phonk", "suspense"]
for name, uid, tok in A:
    host = "graph.instagram.com" if tok.startswith("IG") else "graph.facebook.com"
    print("==", name, host)
    for q in Q:
        p = {"audio_type": "music", "user_id": uid, "access_token": tok}
        if q: p["search_query"] = q
        for v in ("v25.0",):
            try:
                d = json.load(urllib.request.urlopen(f"https://{host}/{v}/ig_audio?" + urllib.parse.urlencode(p), timeout=40))
            except urllib.error.HTTPError as e:
                d = json.loads(e.read() or b"{}")
            s = json.dumps(d.get("error") or [{k: x[k] for k in x if "url" not in k and "uri" not in k} for x in d.get("data", d if isinstance(d, list) else [])][:12], ensure_ascii=False)
            print(repr(q), v, len(d.get("data", [])), s.replace(tok, "***")[:2500])
