"""Posts due reels to Instagram via the Instagram Graph API (Instagram Login).
Runs in GitHub Actions every hour. Secrets: IG_USER_ID, IG_TOKEN.
Reads queue/schedule.json, records results in queue/posted.json. Max 3 per run,
and it stops for the day if Instagram says the 50-per-24h limit is reached."""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UID, TOKEN = os.environ.get("IG_USER_ID", ""), os.environ.get("IG_TOKEN", "")
# Instagram-login tokens start with "IG"; system-user / Facebook-login tokens use graph.facebook.com
API = ("https://graph.instagram.com/v21.0" if TOKEN.startswith("IG") else "https://graph.facebook.com/v21.0")
D = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
URL_FROM, URL_TO = os.environ.get("URL_FROM", ""), os.environ.get("URL_TO", "")
TZ = ZoneInfo("Africa/Casablanca")
MAX_PER_RUN = 3
CAP_24H = 46          # Instagram allows 50 posts (Reels + Stories) per 24h; keep room for the daily Story

def call(method, path, api=API, **params):
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = f"{api}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": json.loads(e.read() or b"{}").get("error", {"message": str(e)})}

def make(p, **extra):
    """Creates the video container and waits until Instagram has processed it."""
    c = call("POST", f"{UID}/media", **p, **extra)
    if "error" in c: return None, c["error"].get("message")
    for _ in range(40):                      # wait up to ~10 min
        st = call("GET", c["id"], fields="status_code").get("status_code")
        if st == "FINISHED": return c["id"], None
        if st in ("ERROR", "EXPIRED"): return None, f"container {st}"
        time.sleep(15)
    return None, "processing timeout"

def post(item):
    """item["audio"] = {"audio_id", "audio_volume", "video_volume"} puts an Instagram song under the
    speaker. If Instagram refuses the song, the reel is posted without it."""
    url = item["url"].replace(URL_FROM, URL_TO) if URL_FROM else item["url"]
    p = {"media_type": "REELS", "video_url": url, "caption": item["caption"], "share_to_feed": "true"}
    if item.get("thumb_offset"): p["thumb_offset"] = item["thumb_offset"]
    cid = None
    item.pop("song", None)
    if item.get("audio"):
        cid, err = make(p, api="https://graph.facebook.com/v25.0", audio_configuration=json.dumps(item["audio"]))
        item["song"] = bool(cid)
        print(f"n={item['n']} song {'attached' if cid else 'refused: ' + str(err)}")
    if not cid:
        cid, err = make(p)
        if err: return None, err
    r = call("POST", f"{UID}/media_publish", creation_id=cid)
    if "error" in r: return None, r["error"].get("message")
    return r["id"], None

def due(extra=0):
    s = json.load(open(f"{D}/schedule.json")); p = json.load(open(f"{D}/posted.json"))
    now = datetime.now(TZ).replace(tzinfo=None) + timedelta(minutes=20 + extra)
    return [i for i in s if str(i["n"]) not in p and datetime.fromisoformat(i["when"]) <= now][:MAX_PER_RUN + (1 if extra else 0)]

def when_utc(t):
    """Older entries were saved without a time zone; read those as UTC."""
    d = datetime.fromisoformat(t)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

def main():
    if not os.path.exists(f"{D}/ENABLED") or not os.environ.get("IG_TOKEN"):
        print(f"posting not enabled yet (needs {D}/ENABLED and the token secret)"); return
    p = json.load(open(f"{D}/posted.json"))
    cut = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = sum(1 for v in p.values() if isinstance(v, dict) and v.get("at") and when_utc(v["at"]) > cut)
    room = CAP_24H - recent
    if room <= 0: print(f"{recent} posts in the last 24h; waiting (cap {CAP_24H})"); return
    items = due()[:room]
    if not items: print("nothing due"); return
    for it in items:
        mid, err = post(it)
        if err:
            print(f"n={it['n']} FAILED: {err}")
            if "too many" in err.lower() or "maximal" in err.lower() or "limit" in err.lower():
                break                                    # daily cap hit; try next hour
            continue
        p[str(it["n"])] = {"media_id": mid, "at": datetime.now(timezone.utc).isoformat()}
        if "song" in it: p[str(it["n"])]["song"] = it["song"]
        json.dump(p, open(f"{D}/posted.json", "w"), indent=1)
        print(f"n={it['n']} posted {mid}")

if __name__ == "__main__":
    main()
