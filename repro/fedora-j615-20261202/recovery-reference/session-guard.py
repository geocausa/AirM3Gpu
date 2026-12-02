#!/usr/bin/python3
"""Candidate-only session admission and health monitor. Stock remains next boot."""
import array, fcntl, hashlib, json, os, pathlib, re, signal, subprocess, sys, time
D=pathlib.Path('/var/lib/hostfabric/m3-fedora-firstboot-20261201')
P=pathlib.Path('/home/workhorse/Projects/m3-gpu')
TIMER='m3-fedora-firstboot-return.timer'
RETURN='m3-fedora-firstboot-return.service'
CAND='7.3.4-m3-fedora734-port-probe'
GOLD='REPLACE_WITH_VERIFIED_LOCAL_STOCK_SHA256'
# Linux watchdog ABI, unsigned 32-bit ioctl requests on aarch64.
SET_TIMEOUT=0xc0045706
GET_TIMEOUT=0x80045707
KEEPALIVE=0x80045705
GET_TIMELEFT=0x8004570a
FATAL=re.compile(r'GPU.*(?:fault|fatal|panic)|DART.*(?:fault|fatal)|asahi.*(?:timeout|crash|fatal)',re.I)
# Ignore only the two exact known informational initialization message formats.
INIT_INFO=re.compile(r'^.* kernel: asahi [0-9a-f]+\.gpu: (?:M3 G15S: mapped firmware crash storage PA=0x[0-9a-f]+ size=0x[0-9a-f]+|M3: runtime switches: asahi\.m3_unlocked_wait=[01] asahi\.m3_timeout_nohang=[01] resume-after-fault=[01])$')
def fatal_lines(text):
    return [line for line in text.splitlines() if FATAL.search(line) and not INIT_INFO.fullmatch(line)]
STOP=False
def stop(*_):
    global STOP
    STOP=True
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def log(msg): print(time.strftime('%Y-%m-%d %H:%M:%S'),msg,flush=True)
def run(*args,timeout=5):
    return subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout,check=True).stdout.strip()
def sha(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def boot_assets():
    m=json.loads((D/'manifest.json').read_text())
    require(sha('/boot/efi/m1n1/boot.bin')==GOLD,'golden ESP not installed')
    require(sha(D/'boot.bin.golden')==GOLD,'golden backup hash changed')
    for n,h in m['stock_files'].items(): require(sha(n)==h,'stock asset changed: '+n)
    env=dict(x.split('=',1) for x in run('grub2-editenv','/boot/grub2/grubenv','list').splitlines() if '=' in x)
    require(env.get('saved_entry')==m['stock_entry'] and not env.get('next_entry'),'stock fallback selection changed')
    require(not pathlib.Path('/boot/loader/entries/'+m['entry']+'.conf').exists(),'candidate entry unexpectedly present')
    return m
def classify_temps(values):
    valid=[v for v in values if 10000<=v<125000]
    return any(v>=75000 for v in valid),max(valid,default=None)
def temps():
    readings=[]
    for z in pathlib.Path('/sys/class/thermal').glob('thermal_zone*'):
        try:
            n=(z/'type').read_text().strip()
            if 'die' in n or n=='apple_pmp_hotspot': readings.append(int((z/'temp').read_text()))
        except (OSError,ValueError): continue
    return classify_temps(readings)
def renderer():
    u=run('runuser','-u','workhorse','--','env','XDG_RUNTIME_DIR=/run/user/1000','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','qdbus-qt6','org.kde.KWin','/KWin','supportInformation',timeout=5)
    require(re.search(r'OpenGL renderer string:.*Apple M3',u,re.I),'KWin hardware renderer not responsive')
READY=pathlib.Path('/run/m3-gpu-session-guard/ready.json')
def publish_ready():
    boot=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    temp=READY.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(boot_id=boot,pid=os.getpid(),mode=sys.argv[1]))+'\n')
    os.chmod(temp,0o600)
    os.replace(temp,READY)
def wdctl(fd,req,value=0):
    a=array.array('i',[value]);fcntl.ioctl(fd,req,a,True);return a[0]
def ping(fd): wdctl(fd,KEEPALIVE)
def admission():
    require(os.uname().release==CAND,'not candidate')
    require('asahi.t8122_pstate_cap=8' in pathlib.Path('/proc/cmdline').read_text().split(),'not cap8')
    s=json.loads((D/'state.json').read_text())
    boot=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    require(s.get('status')=='candidate-running-stock-assets-restored' and s.get('restored_boot_id')==boot,'stock recovery state absent')
    boot_assets()
    require(run('systemctl','is-active',TIMER)=='active','independent admission timer absent')
    p=P/'logs/kde-glvnd-20261201'/('trial-'+boot)/'collector.log'
    require('PASS: cap8 KDE hardware/pixel/concurrent workload' in p.read_text(),'KDE admission incomplete')
    require(pathlib.Path('/sys/class/power_supply/macsmc-ac/online').read_text().strip()=='1','AC required')
    require(not temps()[0],'thermal cutoff exceeded')
    renderer()
    require(run('systemctl','is-active','hostfabric-agent')=='active','agent inactive')
    require(run('systemctl','is-active','NetworkManager')=='active','network manager inactive')
    require(pathlib.Path('/sys/class/watchdog/watchdog0/identity').read_text().strip()=='Apple SoC Watchdog','unexpected watchdog')
    require(pathlib.Path('/sys/class/watchdog/watchdog0/state').read_text().strip()=='inactive','watchdog already in use')
    require(pathlib.Path('/sys/class/watchdog/watchdog0/nowayout').read_text().strip()=='0','watchdog cannot safely disarm')
    require('M3 GPU session qualification' in run('systemd-inhibit','--list','--no-pager'),'sleep inhibitor absent')
    k=run('journalctl','-k','-b','--no-pager','--show-cursor',timeout=8)
    require(not fatal_lines(k),'targeted fatal kernel message before admission: '+str(fatal_lines(k)[:2]))
    c=re.findall(r'^-- cursor: (.+)$',k,re.M); require(c,'journal cursor absent')
    return c[-1]
def selftest():
    assert classify_temps([0,24300,43000])==(False,43000)
    assert classify_temps([0,-1])==(False,None)
    assert classify_temps([75000])==(True,75000)
    assert FATAL.search('asahi: GPU fatal error') and FATAL.search('DART fault')
    assert not FATAL.search('M3: thermal: runtime cap 5 -> 6')
    sample='Dec 02 00:00:01 M3Fedora kernel: asahi 292400000.gpu: M3 G15S: mapped firmware crash storage PA=0x100000000 size=0x4000'
    assert not fatal_lines(sample) and fatal_lines(sample+'; GPU fatal error')
    assert fatal_lines('asahi: GPU fatal error') and fatal_lines('DART fault')
    assert not fatal_lines('Dec 02 00:00:01 M3Fedora kernel: asahi 292400000.gpu: M3: runtime switches: asahi.m3_unlocked_wait=1 asahi.m3_timeout_nohang=1 resume-after-fault=0')
    print('PASS: policy tests (not hardware watchdog expiry)')
def main():
    if sys.argv[1:]==['--self-test']: selftest();return
    require(len(sys.argv)==2 and sys.argv[1] in ('rollback-test','stay'),'invalid mode')
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    fd=None; healthy=False
    try:
        cursor=admission()
        fd=os.open('/dev/watchdog0',os.O_WRONLY|os.O_CLOEXEC)
        require(wdctl(fd,SET_TIMEOUT,45)==45 and wdctl(fd,GET_TIMEOUT)==45,'watchdog timeout rejected')
        ping(fd); before=wdctl(fd,GET_TIMELEFT)
        time.sleep(2); after=wdctl(fd,GET_TIMELEFT)
        ping(fd); refreshed=wdctl(fd,GET_TIMELEFT)
        require(before>=40 and after<before and refreshed>=40 and refreshed>after,'watchdog countdown/refresh failed')
        log(f'PASS hardware watchdog countdown {before}->{after}->{refreshed}s, expiry NOT tested')
        require(not STOP,'stop during admission')
        run('systemctl','stop',TIMER)
        require(subprocess.run(['systemctl','is-active','--quiet',TIMER]).returncode!=0,'admission timer still active')
        healthy=True
        publish_ready()
        log('PASS SESSION ADMITTED: fixed deadline cancelled; stock next boot; mode='+sys.argv[1])
        start=time.monotonic(); failures=0; last_report=0
        while not STOP:
            ping(fd)
            hot,temp=temps();require(not hot,'thermal cutoff >=75C')
            require(pathlib.Path('/sys/class/power_supply/macsmc-ac/online').read_text().strip()=='1','AC disconnected; battery not qualified')
            # Idle sensors may report zero: existing kernel governor falls back to state <=5.
            k=run('journalctl','-k','-b','--after-cursor='+cursor,'--show-cursor','--no-pager',timeout=5)
            require(not fatal_lines(k),'targeted fatal GPU/DART kernel message: '+str(fatal_lines(k)[:2]))
            c=re.findall(r'^-- cursor: (.+)$',k,re.M)
            if c: cursor=c[-1]
            try:
                renderer()
                require(run('systemctl','is-active','hostfabric-agent')=='active','agent service inactive')
                require(run('systemctl','is-active','NetworkManager')=='active','network manager inactive')
                failures=0
            except Exception as e:
                failures+=1;log(f'health check failure {failures}/3: {e}')
                require(failures<3,'repeated session/agent health failure')
            ping(fd)
            elapsed=time.monotonic()-start
            if elapsed-last_report>=15 or not last_report:
                log(f'HEALTH uptime={elapsed:.1f}s die_mC={temp} watchdog_left={wdctl(fd,GET_TIMELEFT)}s failures={failures}')
                last_report=elapsed
            if sys.argv[1]=='rollback-test' and elapsed>=35: raise RuntimeError('intentional qualification health failure')
            for _ in range(5):
                if STOP: break
                time.sleep(1)
    except Exception as e:
        READY.unlink(missing_ok=True)
        log('RECOVERY REQUEST: '+str(e))
        # The original return controller checks/restores the known-good assets.
        # Once admitted, stop pinging after requesting recovery; hardware watchdog
        # remains armed if the orderly return is unable to run.
        subprocess.run(['systemctl','--no-block','start',RETURN],timeout=5,check=False)
        if healthy and fd is not None:
            while not STOP: time.sleep(1)
        raise
    finally:
        READY.unlink(missing_ok=True)
        if fd is not None:
            # Magic close for orderly system shutdown (nowayout=0).
            os.write(fd,b'V');os.close(fd)
            log('watchdog released on orderly service exit')
if __name__=='__main__': main()
