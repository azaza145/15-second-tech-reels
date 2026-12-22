"""Runs after each hourly post, without Claude, for 15.second.tech:
1) answers quiz comments that are just a letter (right / not quite, never gives the answer away);
2) once a day from 19:00 Casablanca, shares the best reel of the last 48 h as a Story.
Everything else in the comments is left for a person or Claude. State: queue/engage.json."""
import json, os, re, time
from datetime import datetime, timedelta, timezone
from post import D, TZ, UID, call, when_utc

RIGHT = ["Correct ✅ nice one!", "Yes, you got it ✅", "That's right 👏", "Correct! Too easy for you? 😄"]
WRONG = ["Not quite 👀 try again!", "Close, but no 😅 one more guess?", "Not this time 👀 watch to the end!"]
LETTER = re.compile(r"^\W*(?:answer\W+|it'?s\W+|option\W+)?([a-d])\W*$", re.I)
MAX_REPLIES = 10

def load(name, default):
    try: return json.load(open(f"{D}/{name}"))
    except FileNotFoundError: return default

def main():
    if not os.environ.get("IG_TOKEN"): return
    files = {str(i["n"]): i for i in load("schedule.json", [])}
    answers, state = load("quiz_answers.json", {}), load("engage.json", {"replied": {}, "stories": {}})
    now = datetime.now(timezone.utc)
    posted = [(when_utc(v["at"]), v["media_id"], files[n]) for n, v in load("posted.json", {}).items()
              if isinstance(v, dict) and v.get("at") and str(v.get("media_id", "")).isdigit() and n in files]
    sent, scores = 0, []
    for at, mid, item in posted:
        age = now - at
        quiz = item["file"] in answers and age < timedelta(days=7)
        if not quiz and age > timedelta(hours=48): continue
        m = call("GET", mid, fields="like_count,comments_count")
        if "error" in m: print(mid, m["error"].get("message")); continue
        if age < timedelta(hours=48):
            scores.append((m.get("like_count", 0) + 3 * m.get("comments_count", 0), at, item))
        if not quiz or not m.get("comments_count"): continue
        for c in call("GET", f"{mid}/comments", fields="id,text,username", limit=50).get("data", []):
            hit = LETTER.match(c.get("text", ""))
            if not hit or c["id"] in state["replied"] or c.get("username") == "15.second.tech" or sent >= MAX_REPLIES: continue
            pool = RIGHT if hit[1].upper() == answers[item["file"]][0] else WRONG
            r = call("POST", f"{c['id']}/replies", message=pool[int(c["id"]) % len(pool)])
            if "error" in r: print("reply failed:", r["error"].get("message")); continue
            state["replied"][c["id"]] = now.isoformat(); sent += 1
    day, used = now.astimezone(TZ), {s["file"] for s in state["stories"].values()}
    key = day.date().isoformat()
    scores = [s for s in scores if s[2]["file"] not in used]
    if day.hour >= 19 and key not in state["stories"] and scores:
        item = max(scores, key=lambda s: (s[0], s[1]))[2]
        state["stories"][key] = {"file": item["file"], "id": None}   # one try a day, never a double Story
        c = call("POST", f"{UID}/media", media_type="STORIES", video_url=item["url"])
        for _ in range(20):
            if "id" not in c or call("GET", c["id"], fields="status_code").get("status_code") in ("FINISHED", "ERROR", "EXPIRED"): break
            time.sleep(10)
        r = call("POST", f"{UID}/media_publish", creation_id=c["id"]) if "id" in c else c
        state["stories"][key]["id"] = r.get("id")
        print("story", item["file"], r.get("id") or r.get("error", {}).get("message"))
    json.dump(state, open(f"{D}/engage.json", "w"), indent=1)
    print("quiz replies:", sent)

if __name__ == "__main__":
    main()
