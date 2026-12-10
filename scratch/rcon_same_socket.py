import socket, struct, time
HOST,PORT,PW="127.0.0.1",25577,"aibrain-test"
def enc(pid,t,body):
    b=body.encode()+b"\x00\x00"; return struct.pack("<ii",len(b)+8,pid)+struct.pack("<i",t)+b
s=socket.create_connection((HOST,PORT),timeout=5); s.settimeout(5)
s.sendall(enc(0x7ffffff0,3,PW)); buf=b""
def readpkt():
    global buf
    while True:
        if len(buf)>=4:
            ln=struct.unpack("<i",buf[:4])[0]
            if len(buf)-4<ln:
                pass
            else:
                rid,rt=struct.unpack("<ii",buf[4:12]); body=buf[12:4+ln-2].decode("utf-8","replace"); buf=buf[4+ln:]
                return rid,rt,body
        c=s.recv(65536)
        if not c: return None
        buf+=c
print("auth:", readpkt())
for i,cmd in enumerate(["list","aibrain status","aibrain role","aibrain live"],1):
    s.sendall(enc(i,2,cmd))
    r=readpkt()
    print(i, cmd, "->", None if r is None else (r[0],r[1],r[2][:50]))
