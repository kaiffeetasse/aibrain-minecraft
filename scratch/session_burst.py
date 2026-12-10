import http.client, json, sys, threading, time

TOKEN = open('/home/kai/.secrets/aibrain-web.env').read().split('AIBRAIN_WEB_TOKEN=')[1].splitlines()[0].strip()
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
URL = "127.0.0.1"; PORT = 3101
body = json.dumps({"action":"connect","host":"127.0.0.1","port":25577,"password":"aibrain-test","bot":"AIBrain"})
out = {}

def worker(i):
    t0 = time.time()
    try:
        c = http.client.HTTPConnection(URL, PORT, timeout=40)
        c.request("POST", "/api/session", body=body, headers={
            "content-type":"application/json", "x-aibrain-token": TOKEN, "origin":"https://aibrain.kai.gg"})
        r = c.getresponse(); data = r.read().decode()
        out[i] = (r.status, round(time.time()-t0,3), data[:160])
    except Exception as e:
        out[i] = ("EXC:"+type(e).__name__, round(time.time()-t0,3), str(e)[:80])

t0 = time.time()
ts = [threading.Thread(target=worker, args=(i,)) for i in range(N)]
[t.start() for t in ts]; [t.join() for t in ts]
wall = time.time()-t0
from collections import Counter
codes = Counter(v[0] for v in out.values())
print(json.dumps({"n":N,"wall_s":round(wall,2),"codes":dict(codes),
                  "max_s":max(v[1] for v in out.values()),
                  "slowest":[v for v in sorted(out.values(), key=lambda x:-x[1])[:3]]}, ensure_ascii=False))
