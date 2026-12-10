exec(open('scratch/rcon_load_probe.py').read().split('N = int')[0])
import threading, time, json
def run(n, cmds):
    out={}
    ths=[threading.Thread(target=worker,args=(i,out,cmds)) for i in range(n)]
    t0=time.time(); [t.start() for t in ths]; [t.join() for t in ths]
    ok=sum(1 for v in out.values() if v[0]=="ok")
    print(json.dumps({"cmd":cmds[0],"n":n,"wall":round(time.time()-t0,2),"ok":ok,"fails":[v[0] for v in out.values() if v[0]!="ok"][:4]}))
for c in ["list","aibrain status","aibrain agent","aibrain role","aibrain live","aibrain events 0 80"]:
    run(10,[c]); time.sleep(1)
