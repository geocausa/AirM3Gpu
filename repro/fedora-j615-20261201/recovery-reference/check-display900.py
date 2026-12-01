import glob, pathlib, re, sys, time
r=pathlib.Path(sys.argv[1]); phase=sys.argv[2]
f=r/'display-checks.log'
def require(ok,msg):
    if not ok:
        with f.open('a') as out: print(f'FAIL {phase} {time.monotonic():.3f} {msg}',file=out)
        raise SystemExit(msg)
frames=re.findall(r'^FRAME ([0-9.]+) (\d+) inhibit=([01])$',(r/'pattern-long.log').read_text(),re.M)
require(bool(frames),'no frame heartbeat')
ts,n,inh=frames[-1]; n=int(n)
require(inh=='1' and 0<=time.monotonic()-float(ts)<8,'inactive inhibitor or stale frame heartbeat')
old=re.findall(r'^PASS \w+ [0-9.]+ frames=(\d+)',f.read_text() if f.exists() else '',re.M)
require(n>0 and (not old or n>int(old[-1]) or phase=='final'),'no new presentation submissions')
connectors=glob.glob('/sys/class/drm/card*-eDP-*')
require(len(connectors)==1,'expected one eDP connector')
c=pathlib.Path(connectors[0]); card=c.name.split('-')[0][4:]
require((c/'status').read_text().strip()=='connected' and (c/'enabled').read_text().strip()=='enabled' and (c/'dpms').read_text().strip()=='On','eDP not active')
state=pathlib.Path('/sys/kernel/debug/dri')/card/'state'
s=state.read_text()
blocks=re.split(r'(?m)^(?=plane\[|crtc\[|connector\[)',s)
conn=[x for x in blocks if re.match(r'connector\[\d+\]: eDP-1\b',x)]
require(len(conn)==1,'eDP missing in DRM state')
m=re.search(r'(?m)^\s*crtc=(crtc-\d+)\s*$',conn[0])
require(bool(m),'eDP has no CRTC')
crtcs=[x for x in blocks if re.match(r'crtc\[\d+\]: '+re.escape(m[1])+r'\b',x)]
require(len(crtcs)==1 and re.search(r'(?m)^\s*active=1\s*$',crtcs[0]) and 'mode: "2880x1800": 60 ' in crtcs[0],'native CRTC scanout not active')
b=pathlib.Path('/sys/class/backlight/apple-panel-bl')
brightness=int((b/'actual_brightness').read_text())
require(brightness>0 and (b/'bl_power').read_text().strip()=='0','panel backlight off')
with f.open('a') as out: print(f'PASS {phase} {time.monotonic():.3f} frames={n} dpms=On crtc=active native=2880x1800@60 brightness={brightness}',file=out)
