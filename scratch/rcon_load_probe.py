import socket, struct, sys, threading, time, json

HOST, PORT, PW = "127.0.0.1", 25577, "aibrain-test"

def pkt(pid, ptype, body):
    b = body.encode() + b"\x00\x00"
    return struct.pack("<ii", len(b)+8, pid) + struct.pack("<i", ptype) + b

def rcon(cmd, timeout=15.0):
    t0 = time.time()
    s = socket.create_connection((HOST, PORT), timeout=timeout)
    s.settimeout(timeout)
    s.sendall(pkt(1, 3, PW))
    buf = b""
    auth = False
    ans = ""
    while True:
        chunk = s.recv(65536)
        if not chunk: raise RuntimeError("closed")
        buf += chunk
        while len(buf) >= 12:
            ln = struct.unpack("<i", buf[:4])[0]
            if len(buf) - 4 < ln: break
            rid, rtype = struct.unpack("<ii", buf[4:12])
            body = buf[12:4+ln-2].decode("utf-8", "replace")
            buf = buf[4+ln:]
            if not auth:
                if rid == -1: raise RuntimeError("auth failed")
                auth = True
                s.sendall(pkt(2, 2, cmd))
            elif rtype == 0:
                ans += body
        if auth and ans:
            s.close(); return ans.strip(), time.time()-t0
        if not auth and auth:
            pass

def worker(i, out, cmds):
    try:
        for c in cmds:
            a, dt = rcon(c)
        out[i] = ("ok", round(dt,3))
    except Exception as e:
        out[i] = ("ERR:"+type(e).__name__+":"+str(e)[:60], None)

N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
CMDS = ["list", "aibrain status", "aibrain agent", "aibrain role", "aibrain live", "aibrain events 0 80"]
out = {}
ths = [threading.Thread(target=worker, args=(i, out, CMDS)) for i in range(N)]
t0=time.time()
[t.start() for t in ths]; [t.join() for t in ths]
wall = time.time()-t0
ok = sum(1 for v in out.values() if v[0]=="ok")
print(json.dumps({"n":N,"wall_s":round(wall,2),"ok":ok,"fail":N-ok,
  "fails":[v for v in out.values() if v[0]!="ok"][:6],
  "max_s":max([v[1] for v in out.values() if v[1]] or [0])}, ensure_ascii=False))
