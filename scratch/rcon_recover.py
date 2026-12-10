exec(open('scratch/rcon_load_probe.py').read().split('N = int')[0])
import time, json
print("after-load single:", rcon("list"))
time.sleep(10)
print("10s later single:", rcon("list"))
