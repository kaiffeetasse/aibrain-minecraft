import socket, struct, time
HOST,PORT,PW="127.0.0.1",25577,"aibrain-test"
def enc(pid,t,body):
    b=body.encode()+b"\x00\x00"; return struct.pack("<ii",len(b)+8,pid)+struct.pack("<i",t)+b
s=socket.create_connection((HOST,PORT),timeout=5); s.settimeout(5)
s.sendall(enc(0x7fffff0,3,PW))
buf=b""
def drain(until_id, timeout=5):
    global buf; t0=time.time(); pkts=[]
    while time.time()-t0<timeout:
        try: c=s.recv(65536)
        except socket.timeout: break
        if not c: break
        buf+=c
        while len(buf)>=12:
            ln=struct.unpack("<i",buf[:4])[0]
            if len(buf)-4<ln: break
            rid,rt=struct.unpack("<ii",buf[4:12]); body=buf[12:4+ln-2].decode("utf-8","replace"); buf=buf[4+ln:]
            pkts.append((rid,rt,len(body)))
            if rid==until_id and rt==0:
                return pkts
    return pkts
print("auth", drain(0x7fffff0,2))
for i,cmd in enumerate(["aibrain live","aibrain events 0 80","list"],1):
    s.sendall(enc(i,2,cmd)); time.sleep(0.001)
    print(cmd, "->", drain(i,5))
