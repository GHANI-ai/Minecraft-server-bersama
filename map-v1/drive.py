import subprocess, sys, time, threading, os
d = sys.argv[1]; cmds = [c for c in sys.argv[2].split(';;') if c]; xmx = sys.argv[3] if len(sys.argv) > 3 else '6G'
p = subprocess.Popen(['/usr/lib/jvm/java-25-openjdk-amd64/bin/java', f'-Xmx{xmx}', '-jar', 'server.jar', 'nogui'], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
lines = []
def rd():
    for l in p.stdout:
        lines.append(l); open(os.path.join(d,'drive.log'),'a').write(l)
threading.Thread(target=rd, daemon=True).start()
def wait(pat, t=600):
    s=time.time()
    while time.time()-s<t:
        if any(pat in l for l in lines): return True
        if p.poll() is not None: return False
        time.sleep(1)
    return False
print('started'); ok = wait('Done (', 900); print('ready', ok)
for c in cmds:
    n=len(lines); p.stdin.write(c+'\n'); p.stdin.flush(); print('>', c)
    time.sleep(float(os.environ.get('GAP','8')))
    for l in lines[n:][-6:]: print('   ', l.rstrip())
p.stdin.write('save-all flush\n'); p.stdin.flush(); wait('Saved the game', 300)
p.stdin.write('stop\n'); p.stdin.flush(); p.wait(timeout=300); print('stopped', p.returncode)
