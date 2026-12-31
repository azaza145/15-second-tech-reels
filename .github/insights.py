import json,os,re,urllib.parse,urllib.request,collections,statistics as st
from datetime import datetime,timedelta,timezone
B="https://graph.facebook.com/v25.0/"
def one(tok,i,m):
    k=dict(access_token=tok,fields=f"permalink,insights.metric({m})")
    try: return json.load(urllib.request.urlopen(B+i+"?"+urllib.parse.urlencode(k),timeout=60))
    except urllib.error.HTTPError as e: return json.loads(e.read() or b"{}")
def get(tok,**k):
    k["access_token"]=tok
    try: return json.load(urllib.request.urlopen(B+"?"+urllib.parse.urlencode(k),timeout=90))
    except urllib.error.HTTPError as e: return json.loads(e.read() or b"{}")
cut=(datetime.now(timezone.utc)-timedelta(days=14)).isoformat()
plan={p["id"]:p["style"] for p in json.load(open("qqueue/engine/plan.json"))}
def group(q,i):
    if q=="qqueue": return ("speaker " if i.get("audio") else "")+plan.get(i.get("id"),str(i.get("id") or i["file"]))
    f=i.get("file") or i["url"]
    if "mix/" in f: return "mix-"+f.rsplit("-",1)[1][:-4]
    return f.split("/")[0] if "cartoon" not in f else "cartoon"
M="reach,views,ig_reels_avg_watch_time,saved,shares,likes,comments,reels_skip_rate"
out=[]
for q,tok in(("queue",os.environ["T1"]),("qqueue",os.environ["T2"])):
    S={str(i["n"]):i for i in json.load(open(q+"/schedule.json"))};P=json.load(open(q+"/posted.json"))
    L=[(n,v) for n,v in P.items() if isinstance(v,dict) and v.get("at","")>cut and n in S]
    R=[]
    from concurrent.futures import ThreadPoolExecutor
    L=L[-330:];c=L
    t=one(tok,L[0][1]["media_id"],M)
    if t.get("error"): print(str(t["error"]).replace(tok,"***")[:300]); M=M.replace(",reels_skip_rate","")
    with ThreadPoolExecutor(8) as ex: D=list(ex.map(lambda x:one(tok,x[1]["media_id"],M),c))
    er=[str(x["error"]).replace(tok,"***")[:200] for x in D if x.get("error")];print(len(er),er[:2])
    d={v["media_id"]:x for (n,v),x in zip(c,D)}
    if 1:
        for n,v in c:
            x=d.get(v["media_id"])
            if not x or "insights" not in x: continue
            m={y["name"]:y["values"][0]["value"] for y in x["insights"]["data"]};R.append(dict(n=n,g=group(q,S[n]),at=v["at"][:16],cap=S[n]["caption"].split("\n")[0][:80],url=x.get("permalink"),**m))
    print("\n##",q,len(L),"posts,",len(R),"read")
    G=collections.defaultdict(list)
    for r in R:G[r["g"]].append(r)
    md=lambda L,k:st.median(x.get(k,0) or 0 for x in L)
    for g,l in sorted(G.items(),key=lambda x:-md(x[1],"reach")):
        print(f"{g:22} n={len(l):3} reach med {md(l,'reach'):.0f} mean {st.mean(x['reach'] for x in l):.0f} max {max(x['reach'] for x in l)} watch {md(l,'ig_reels_avg_watch_time')/1000:.1f}s skip {md(l,'reels_skip_rate'):.0f}% share+save/1k {1000*sum(x['shares']+x['saved'] for x in l)/max(1,sum(x['reach'] for x in l)):.1f} likes/1k {1000*sum(x['likes'] for x in l)/max(1,sum(x['reach'] for x in l)):.1f}")
    H=collections.defaultdict(list)
    for r in R:H[int(r["at"][11:13])].append(r["reach"])
    print("hour UTC:",{h:(len(v),round(st.median(v))) for h,v in sorted(H.items())})
    DD=collections.defaultdict(list)
    for r in R:DD[r["at"][:10]].append(r["reach"])
    print("day:",{h:(len(v),round(st.median(v)),sum(v)) for h,v in sorted(DD.items())})
    print("TOP");[print(r["reach"],f"{r.get('ig_reels_avg_watch_time',0)/1000:.1f}s skip {r.get('reels_skip_rate',0):.0f} sh {r['shares']} sv {r['saved']}",r["g"],"|",r["cap"],"|",r["url"]) for r in sorted(R,key=lambda r:-r["reach"])[:15]]
    print("BEST HOLD");[print(f"skip {r.get('reels_skip_rate',0):.0f} {r.get('ig_reels_avg_watch_time',0)/1000:.1f}s reach {r['reach']}",r["g"],"|",r["cap"]) for r in sorted([r for r in R if r["reach"]>50],key=lambda r:r.get("reels_skip_rate",99))[:12]]
    print("SPEAKER");[print(r["n"],r["reach"],r.get("ig_reels_avg_watch_time",0)/1000,r.get("reels_skip_rate"),r["shares"],r["saved"],r["cap"][:40],r["url"]) for r in R if S[r["n"]].get("audio")]
