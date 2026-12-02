import pathlib,subprocess,time,json,sys
p=pathlib.Path(sys.argv[1]);q=p.parent;d='/opt/m3-gpu-lab-161-wsi2/mesa/lib'
h=next(x for x in pathlib.Path('/sys/class/hwmon').glob('hwmon*') if (x/'name').read_text().strip()=='macsmc_hwmon')
keys={f.read_text().strip():f.with_name(f.name.replace('_label','_input')) for f in h.glob('temp*_label') if f.read_text().startswith('SoC die ')}
assert len(keys)==12
zone=next(x/'temp' for x in pathlib.Path('/sys/class/thermal').glob('thermal_zone*') if (x/'type').read_text().strip()=='macsmc_soc_die')
cmd=['runuser','-u','workhorse','--','env','XDG_RUNTIME_DIR=/run/user/1000',f'LD_LIBRARY_PATH={d}',f'LIBGL_DRIVERS_PATH={d}/dri',f'GBM_BACKENDS_PATH={d}/gbm',f'__EGL_VENDOR_LIBRARY_FILENAMES={d}/50_mesa.json',f'VK_DRIVER_FILES={d}/asahi_icd.aarch64.json','MESA_LOADER_DRIVER_OVERRIDE=zink','timeout','-k','3','8',str(q/'control'),'2880','1620','0']
def read(f):
 try:return int(f.read_text())
 except (OSError,ValueError):return None
def sample(phase):
 assert pathlib.Path('/sys/class/power_supply/macsmc-ac/online').read_text().strip()=='1'
 assert subprocess.run(['systemctl','is-active','--quiet','m3-gpu-session-guard']).returncode==0
 s={k:read(v) for k,v in sorted(keys.items())};z=read(zone)
 assert not any(v is not None and v>=75000 for v in [*s.values(),z]),'thermal stop'
 rec=dict(phase=phase,monotonic=time.monotonic(),zone_mc=z,keys_mc=s)
 print(json.dumps(rec),flush=True)
for _ in range(6):sample('idle_before');time.sleep(1)
for i in range(8):
 with (p/f'load-{i}.log').open('w') as f:
  proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
  try:
   while proc.poll() is None:sample('gpu_load');time.sleep(.5)
   assert proc.returncode==0
  finally:
   if proc.poll() is None:proc.terminate();proc.wait(timeout=12)
 assert 'PASS' in (p/f'load-{i}.log').read_text()
for _ in range(15):sample('idle_after');time.sleep(1)
