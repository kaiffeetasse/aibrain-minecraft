import sys, time
sys.path.insert(0, '/home/kai/workspace/minecraft-aibrain/scripts')
import lab

print('start', time.strftime('%H:%M:%S'), flush=True)
print(lab.cmd('aibrain usage tag AC8-tall-spruce 0 skill'), flush=True)
print(lab.cmd('aibrain tool gather_wood {"count":20,"radius":8}'), flush=True)
t0 = time.time()
last_report = 0
while time.time() - t0 < 1500:
    time.sleep(10)
    st = lab.cmd('aibrain status')
    if 'Task idle' in st:
        print('IDLE', st, flush=True)
        break
    if time.time() - t0 - last_report >= 60:
        last_report = time.time() - t0
        print(time.strftime('%H:%M:%S'), st[:220], flush=True)
        print('   agent:', lab.cmd('aibrain agent')[:180], flush=True)
print('final', lab.cmd('aibrain status'), flush=True)
