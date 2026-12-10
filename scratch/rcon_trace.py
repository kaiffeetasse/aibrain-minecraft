import socket, struct, threading, time, json
HOST, PORT, PW = "127.0.0.1", 25577, "aibrain-test"
def pkt(pid, ptype, body):
    b=body.encode()+b"\x00\x00"; return struct.pack("<ii", len(b)+8, pid)+struct.pack("<i", ptype)+b
results={}
def one(i, cmd, delay):
    time.sleep(delay)
    ev=["t0"]
    try:
        s=socket.create_connection((HOST,PORT), timeout=15); s.settimeout(15)
        s.sendall(pkt(1,3,PW)); ev.append("auth-sent")
        buf=b""; auth=False; ans=""
        while True:
            c=s.recv(65536)
            if not c:
                ev.append("server-closed"); break
            buf+=c
            while len(buf)>=12:
                ln=struct.unpack("<i",buf[:4])[0]
                if len(buf)-4<ln: break
                rid,rtype=struct.unpack("<ii",buf[4:12]); body=buf[12:4+ln-2].decode("utf-8","replace")
                buf=buf[4+ln:]
                if not auth:
                    if rid==-1: ev.append("auth-fail"); break
                    auth=True; ev.append("auth-ok"); s.sendall(pkt(2,2,cmd)); ev.append("cmd-sent")
                elif rtype==0:
                    ans+=body; ev.append("resp:"+body[:30]); break
            if ans or (ev and ev[-1] in ("server-closed","auth-fail")): break
        s.close()
    except Exception as e:
        ev.append("EXC:"+type(e).__name__)
    results[i]=ev
ths=[threading.Thread(target=one,args=(i,"list",0)) for i in range(10)]
[t.start() for t in ths]; [t.join() for t in ths]
for i in sorted(results): print(i, results[i])
