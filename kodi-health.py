import json, socket, time, subprocess
from pathlib import Path
from datetime import datetime

status = Path('/run/kodi-health')
log = Path('/storage/.config/kodi-health.log')

def check(method,params):
    req = dict(jsonrpc="2.0",method=method,params=params,id=1)
    with socket.create_connection(('localhost',9090),3) as s:
        s.sendall(json.dumps(req).encode())
        data=b''
        end=time.monotonic()+4
        while len(data)<65536:
            s.settimeout(max(.01,end-time.monotonic()))
            part=s.recv(8192)
            if not part or time.monotonic()>end: break
            data+=part
            try:
                reply=json.loads(data)
            except ValueError:
                continue
            if 'error' in reply: return False
            return reply.get('result')=='pong' if method=='JSONRPC.Ping' else 'currentwindow' in reply.get('result',{})
    return False

def probe():
    for method,params in [('JSONRPC.Ping',{}),('GUI.GetProperties',{'properties':['currentwindow']})]:
        try:
            if not check(method,params): return method+' ohne gültige Antwort'
        except OSError as e: return method+' '+type(e).__name__
    return 'OK'

def state():
    result=subprocess.check_output(['systemctl','show','kodi.service','-p','ActiveState','-p','ActiveEnterTimestampMonotonic'],timeout=5,text=True)
    s=dict(line.split('=',1) for line in result.splitlines())
    if s['ActiveState']!='active': return 0
    return int(s['ActiveEnterTimestampMonotonic'])/1000000

def event(msg):
    line=datetime.now().isoformat(timespec='seconds')+' '+msg
    print(line,flush=True)
    try:
        if log.exists() and log.stat().st_size>=65536: log.replace(str(log)+'.1')
        with log.open('a') as f: f.write(line+'\n')
    except OSError: pass

def diag():
    rows=[Path('/proc/loadavg').read_text().strip()]
    rows.extend(l for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith(('MemAvailable:', 'SwapFree:')))
    for p in Path('/proc').glob('[0-9]*/comm'):
        try:
            if p.read_text().strip()=='kodi.bin':
                rows.append('Kodi PID '+p.parent.name+' '+(p.parent/'wchan').read_text().strip())
        except OSError: pass
    return ' | '.join(rows)

def tick(prev,start,now,query,emit):
    old,n=prev
    if old!=start:
        if n>=3: emit('Kodi-Prozess gewechselt oder beendet')
        n=0
    if not start or now-start<180: return (start,0),'Pause oder Startphase'
    result=query()
    if result=='OK':
        if n>=3: emit('Kodi antwortet wieder')
        return (start,0),'OK'
    n+=1
    if n==3: emit('Kodi reagiert dreimal nicht: '+result+' | '+diag())
    return (start,n),str(n)+' Fehlversuche: '+result

if __name__=='__main__':
    prev=(0,0)
    while True:
        t=time.monotonic()
        try:
            prev,msg=tick(prev,state(),t,probe,event)
            status.write_text(datetime.now().isoformat(timespec='seconds')+' '+msg+'\n')
        except Exception as e:
            print('Prüffehler',type(e).__name__,flush=True)
        time.sleep(max(1,30-(time.monotonic()-t)))
