import socket, struct, threading, time
HOST,PORT,PW="127.0.0.1",25577,"aibrain-test"
def pkt(pid,t,body):
    b=body.encode()+b"\x00\x00"; return struct.pack("<ii",len(b)+8,pid)+struct.pack("<i",t)+b
res={}
def one(i):
    t0=time.time(); log=[]
    try:
        s=socket.create_connection((HOST,PORT),timeout=8); s.settimeout(8)
        s.sendall(pkt(1,3,PW)); auth=False
        while time.time()-t0<8:
            c=s.recv(65536)
            if not c: log.append("closed"); break
            buf=c
            while len(buf)>=12:
                ln=struct.unpack("<i",buf[:4])[0]
                if len(buf)-4<ln: log.append("partial"); break
                rid,rt=struct.unpack("<ii",buf[4:12]); body=buf[12:4+ln-2].decode("utf-8","replace")
                buf=buf[4+ln:]
                log.append(f"pkt id={rid} type={rt} len={ln-10} body={body!r}")
                if not auth and rid!=-1:
                    auth=True; s.sendall(pkt(2,2,"list")); log.append("cmd-sent")
                elif auth and rt==0:
                    s.close(); res[i]=log+["DONE "+str(round(time.time()-t0,3))]; return
        s.close()
    except Exception as e:
        log.append("EXC "+type(e).__name__)
    res[i]=log+["END "+str(round(time.time()-t0,3))]
ths=[threading.Thread(target=one,args=(i,)) for i in range(10)]
[t.start() for t in ths]; [t.join() for t in ths]
for i in sorted(res):
    print(i, res[i])
