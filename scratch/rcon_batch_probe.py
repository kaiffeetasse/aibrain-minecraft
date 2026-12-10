import socket, struct, time
HOST,PORT,PW="127.0.0.1",25577,"aibrain-test"
AUTH_ID=0x7ffffff0
def enc(pid,t,body):
    b=body.encode()+b"\x00\x00"; return struct.pack("<ii",len(b)+8,pid)+struct.pack("<i",t)+b
s=socket.create_connection((HOST,PORT),timeout=10); s.settimeout(10)
s.sendall(enc(AUTH_ID,3,PW))
t0=time.time(); auth=False; buf=b""; cmds=["list","aibrain status","aibrain role","aibrain live"]
while time.time()-t0<10:
    try: c=s.recv(65536)
    except socket.timeout: print("TIMEOUT"); break
    if not c: print("CLOSED"); break
    buf+=c
    while len(buf)>=12:
        ln=struct.unpack("<i",buf[:4])[0]
        if len(buf)-4<ln: break
        rid,rt=struct.unpack("<ii",buf[4:12]); body=buf[12:4+ln-2].decode("utf-8","replace"); buf=buf[4+ln:]
        print(round(time.time()-t0,4), "id=",rid,"type=",rt,"len=",ln-10,repr(body[:60]))
        if not auth and rt==2:
            auth=True
            for i,c2 in enumerate(cmds,1): s.sendall(enc(i,2,c2))
            print("sent",len(cmds))
