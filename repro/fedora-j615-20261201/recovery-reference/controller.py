#!/usr/bin/python3
"""Single-use J615 Fedora boot experiment; fixed inputs and rollback."""
import argparse, fcntl, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT=Path('/var/lib/hostfabric/m3-fedora-firstboot-20261201')
PREFIX='m3-fedora-firstboot'
GOLD='boot.bin.golden'
CAND='boot.bin.candidate'
ESPBACK='boot.bin.m3-fedora-golden-20261201'
def require(ok,why):
    if not ok: raise RuntimeError(why)
def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def atomic(p,data,mode=0o600):
    p=Path(p)
    require(not p.is_symlink(),f'symlink refused: {p}')
    fd,tmp=tempfile.mkstemp(prefix='.m3-firstboot-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p);syncdir(p.parent)
    finally: Path(tmp).unlink(missing_ok=True)
def unlink(p):
    if p.exists():
        require(not p.is_symlink(),f'symlink refused: {p}')
        p.unlink();syncdir(p.parent)
def run(*a,timeout=30,check=True,**kw):
    return subprocess.run(a,check=check,timeout=timeout,text=True,capture_output=True,**kw)
def printj(v): print(json.dumps(v,indent=2),flush=True)

class Live:
    def bootid(self): return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    def release(self): return os.uname().release
    def env(self): return dict(x.split('=',1) for x in run('grub2-editenv','/boot/grub2/grubenv','list').stdout.splitlines() if '=' in x)
    def select(self,e): run('grub2-reboot',e)
    def clear(self): run('grub2-editenv','/boot/grub2/grubenv','unset','next_entry')
    def check_mounts(self,m):
        for t,u in [('/boot',m['boot_uuid']),('/boot/efi',m['esp_uuid'])]:
            require(run('findmnt','-n','-o','TARGET','-T',t).stdout.strip()==t,f'{t} not mounted')
            require(run('findmnt','-n','-o','UUID','-T',t).stdout.strip()==u,f'{t} UUID changed')
    def system(self,m):
        require(Path('/sys/class/power_supply/macsmc-ac/online').read_text().strip()=='1','charger required')
        require(run('systemctl','is-active','hostfabric-agent',check=False).returncode==0,'agent not active')
        require(shutil.disk_usage('/boot').free>100*1024**2,'/boot reserve too low')
        require(shutil.disk_usage('/boot/efi').free>50*1024**2,'ESP reserve too low')
        require(shutil.disk_usage('/').free>5*1024**3,'root reserve too low')
        run('grub2-script-check','/boot/grub2/grub.cfg')
    def enable(self):
        run('systemctl','daemon-reload')
        run('systemctl','enable',PREFIX+'-restore.service',PREFIX+'-test.service',PREFIX+'-return.timer')
        for u in [PREFIX+'-restore.service',PREFIX+'-test.service',PREFIX+'-return.timer']:
            require(run('systemctl','is-enabled',u).stdout.strip()=='enabled',u+' not enabled')
    def expiry(self):
        run('systemd-run','--unit='+PREFIX+'-arm-expiry','--on-active=5m','--timer-property=AccuracySec=1s','/usr/bin/python3',str(ROOT/'controller.py'),'expire')
    def reboot(self): run('systemctl','--no-block','reboot')
    def labels(self,*p): run('restorecon','-F',*[str(x) for x in p])
    def point(self,name): pass

class Controller:
    def __init__(self,base=Path('/'),control=ROOT,ops=None):
        self.base=base;self.c=control;self.o=ops or Live()
        self.m=json.loads((self.c/'manifest.json').read_text())
        self.state=self.c/'state.json'
        self.boot=self.path('/boot/efi/m1n1/boot.bin')
        self.espbackup=self.boot.with_name(ESPBACK)
        self.entry=self.path('/boot/loader/entries/'+self.m['entry']+'.conf')
        self.image=self.path('/boot/vmlinuz-'+self.m['release'])
        self.initrd=self.path('/boot/initramfs-'+self.m['release']+'.img')
        self.modules=self.path('/usr/lib/modules/'+self.m['release'])
    def path(self,p): return self.base/str(p).lstrip('/')
    def pin(self,p,h):
        require(p.is_file() and not p.is_symlink() and sha(p)==h,f'input hash mismatch: {p}')
    def inputs(self):
        for n,h in self.m['hashes'].items():self.pin(self.c/n,h)
    def stock(self):
        for n,h in self.m['stock_files'].items(): self.pin(self.path(n),h)
        require(self.o.env().get('saved_entry')==self.m['stock_entry'],'stock persistent default changed')
    def installed(self):
        self.pin(self.image,self.m['hashes']['vmlinuz']);self.pin(self.initrd,self.m['hashes']['initramfs.img'])
        require(self.modules.is_dir() and not self.modules.is_symlink(),'candidate modules missing')
        if 'module_hashes' in self.m:
            for n,h in self.m['module_hashes'].items(): self.pin(self.modules/n,h)
    def preflight(self):
        require(not self.state.exists(),'active controller state; recover before arming')
        self.o.check_mounts(self.m);self.o.system(self.m);self.inputs();self.stock();self.installed()
        require(self.o.release()==self.m['stock_release'],'must start on exact stock kernel')
        self.pin(self.boot,self.m['hashes'][GOLD])
        require(not self.entry.exists() and not self.entry.is_symlink(),'candidate BLS exists')
        require(not self.o.env().get('next_entry'),'another GRUB selection pending')
        if self.espbackup.exists():self.pin(self.espbackup,self.m['hashes'][GOLD])
        return {'ready':True,'live_release':self.o.release(),'stock_sha256':sha(self.boot),'candidate_sha256':self.m['hashes'][CAND],'next_entry':None}
    def save(self,s):atomic(self.state,(json.dumps(s,indent=2)+'\n').encode())
    def load(self):return json.loads(self.state.read_text())
    def audit(self,s):
        return {'status':s['status'],'kernel':self.o.release(),'boot_id':self.o.bootid(),'boot_sha256':sha(self.boot),'next_entry':self.o.env().get('next_entry'),'saved_entry':self.o.env().get('saved_entry')}
    def restore(self,s,force=False):
        self.o.check_mounts(self.m);self.inputs();self.stock()
        good=self.m['hashes'][GOLD];bad=self.m['hashes'][CAND]
        if self.boot.exists():
            require(not self.boot.is_symlink() and sha(self.boot) in (good,bad),'unknown boot.bin; refusing overwrite')
        if self.espbackup.exists():self.pin(self.espbackup,good)
        nex=self.o.env().get('next_entry')
        require(not nex or nex==self.m['entry'],'another one-shot selection; refusing overwrite')
        if self.entry.exists():self.pin(self.entry,self.m['hashes']['entry.conf'])
        if not self.boot.exists() or sha(self.boot)!=good:atomic(self.boot,(self.c/GOLD).read_bytes())
        self.pin(self.boot,good)
        if nex:self.o.clear()
        require(not self.o.env().get('next_entry'),'GRUB one-shot not cleared')
        unlink(self.entry)
        self.stock();self.pin(self.boot,good)
        s['status']='restored';s['restored_boot_id']=self.o.bootid();self.save(s);os.sync()
        printj(self.audit(s))
    def arm(self):
        report=self.preflight();printj(report)
        s={'status':'preparing','arm_boot_id':self.o.bootid(),'candidate_sha256':self.m['hashes'][CAND],'entry':self.m['entry']}
        self.save(s)
        try:
            self.o.expiry() # current-boot rollback if dispatch never happens
            self.o.enable() # persists across a reboot, but does not start units now
            self.o.point('enabled')
            if not self.espbackup.exists():atomic(self.espbackup,(self.c/GOLD).read_bytes())
            self.pin(self.espbackup,self.m['hashes'][GOLD])
            self.o.point('backup')
            atomic(self.entry,(self.c/'entry.conf').read_bytes(),0o644)
            self.o.labels(self.entry)
            self.pin(self.entry,self.m['hashes']['entry.conf'])
            self.o.point('entry')
            self.o.select(self.m['entry'])
            require(self.o.env().get('next_entry')==self.m['entry'],'GRUB one-shot select failed')
            self.stock()
            self.o.point('selection')
            # Most sensitive change last, only after all recovery guards exist.
            atomic(self.boot,(self.c/CAND).read_bytes())
            self.pin(self.boot,self.m['hashes'][CAND])
            self.o.point('boot')
            s['status']='armed';self.save(s);os.sync()
            printj(self.audit(s))
        except BaseException:
            self.restore(s,force=True)
            unlink(self.state)
            raise
    def early(self):
        if not self.state.exists():return
        s=self.load()
        if s['arm_boot_id']==self.o.bootid():return
        self.restore(s)
        if self.o.release()==self.m['stock_release']:
            atomic(self.c/'last-recovery.json',self.state.read_bytes())
            unlink(self.state)
        elif self.o.release()==self.m['release']:
            s['status']='candidate-running-stock-assets-restored';self.save(s)
        else:
            s['status']='unexpected-kernel-stock-assets-restored';self.save(s)
    def expire(self):
        if not self.state.exists():return
        s=self.load()
        if self.o.bootid()!=s['arm_boot_id']:return
        self.restore(s,force=True);atomic(self.c/'last-recovery.json',self.state.read_bytes());unlink(self.state)
        print('ARM EXPIRED: original boot restored, no reboot')
    def return_stock(self):
        if not self.state.exists():return
        s=self.load()
        if self.o.bootid()==s['arm_boot_id']:return
        self.restore(s)
        if self.o.release()==self.m['release']:
            s['status']='returning-to-stock';self.save(s);os.sync();self.o.reboot()
        elif self.o.release()==self.m['stock_release']:
            atomic(self.c/'last-recovery.json',self.state.read_bytes());unlink(self.state)
    def test(self):
        if not self.state.exists() or self.o.release()!=self.m['release']:return
        s=self.load();require(s['arm_boot_id']!=self.o.bootid(),'not a new boot')
        # Never stress hardware until boot files are restored.
        self.pin(self.boot,self.m['hashes'][GOLD]);self.stock()
        require(not self.o.env().get('next_entry'),'one-shot still pending')
        log=self.c/'hardware-smoke.log'
        with log.open('a',buffering=1) as f:
            def note(x):print(x,file=f,flush=True)
            def capture(*a,timeout=20):
                note('COMMAND '+repr(a))
                try:
                    r=run(*a,timeout=timeout,check=False)
                    note(r.stdout);note(r.stderr);note('EXIT '+str(r.returncode));return r.returncode,r.stdout
                except subprocess.TimeoutExpired:
                    note('TIMEOUT');return 124,''
            note('BOOT '+self.o.bootid()+' '+self.o.release())
            note('original boot assets verified before GPU smoke')
            capture('cat','/proc/cmdline')
            capture('dmesg','--color=never',timeout=12)
            deadline=time.monotonic()+40
            while not list(Path('/dev/dri').glob('renderD*')) and time.monotonic()<deadline:time.sleep(1)
            capture('ls','-l','/dev/dri');capture('nmcli','-t','-f','STATE','general',timeout=8)
            for x in Path('/sys/class/drm').glob('card*-*/status'):
                note(str(x)+' '+x.read_text().strip())
            temps=[]
            for x in Path('/sys/class/thermal').glob('thermal_zone*/type'):
                try:
                    name=x.read_text().strip();temp=int((x.parent/'temp').read_text());note(name+' '+str(temp));temps.append((name,temp))
                except OSError:pass
            # The current driver registers this parameter with permission 0:
            # no sysfs file exists. Require the exact boot argument AND driver
            # admission log, not merely the presence of a render node.
            cmdline=Path('/proc/cmdline').read_text().split()
            rc,klog=capture('dmesg','--color=never',timeout=12)
            import re
            if (cmdline.count('asahi.t8122_pstate_cap=1')!=1 or
                any(x.startswith('asahi.t8122_pstate_cap=') and x!='asahi.t8122_pstate_cap=1' for x in cmdline) or
                rc or not re.search(r'M3 G15G start: armed .*pstate_cap=1(?:\s|$)',klog)):
                note('REFUSED: conservative GPU cap not verified in command line and driver log');return
            if not list(Path('/dev/dri').glob('renderD*')):
                note('FAIL: no render node');return
            if any(t>=75000 for n,t in temps if 'die' in n.lower()):
                note('REFUSED: die sensor >=75C');return
            # No performance escalation even if die sensor absent.
            if not any('die' in n.lower() for n,t in temps):note('NOTE: no die thermal zone; cap remains 1, only tiny bounded probes')
            wd=Path(self.m['smoke_dir'])
            os.chdir(wd)
            env=['runuser','-u','workhorse','-g','render','-G','video','--','env','VK_DRIVER_FILES='+self.m['icd'],'LD_LIBRARY_PATH='+str(Path(self.m['icd']).parents[3]/'lib')]
            rc,out=capture(*env,'vulkaninfo','--summary',timeout=20)
            if rc or 'Apple M3' not in out:
                note('FAIL: native Honeykrisp enumeration failed');return
            rc,out=capture(*env,str(wd/'smoke'),timeout=15)
            if rc or 'wrong=0' not in out:
                note('FAIL: compute');return
            rc,out=capture(*env,str(wd/'render'),timeout=15)
            if rc or 'wrong=0' not in out:
                note('FAIL: render clear');return
            note('PASS: native M3 device + deterministic compute + render clear readbacks')
            capture('dmesg','--color=never',timeout=12)
            os.fsync(f.fileno())

def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['check','arm','early','expire','return','test']);a=ap.parse_args()
    require(os.getuid()==0,'root required');require(ROOT.stat().st_uid==0 and not ROOT.stat().st_mode&0o077,'unsafe controller directory')
    c=Controller()
    # Test does not hold the boot-control lock: the independent return timer may run
    # even if a GPU client is blocked. It may never modify boot assets.
    if a.action=='test':c.test();return
    with (ROOT/'lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if a.action=='check':printj(c.preflight())
        elif a.action=='arm':c.arm()
        elif a.action=='early':c.early()
        elif a.action=='expire':c.expire()
        elif a.action=='return':c.return_stock()
if __name__=='__main__':main()
