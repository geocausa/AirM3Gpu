import dbus,time
bus=dbus.SessionBus()
p=dbus.Interface(bus.get_object('org.kde.Solid.PowerManagement','/org/kde/Solid/PowerManagement/PolicyAgent'),'org.kde.Solid.PowerManagement.PolicyAgent')
s=dbus.Interface(bus.get_object('org.freedesktop.ScreenSaver','/ScreenSaver'),'org.freedesktop.ScreenSaver')
c=p.AddInhibition(dbus.UInt32(5),'M3 GPU lab graphics benchmark','bounded experimental workload')
d=s.Inhibit('M3 GPU lab graphics benchmark','bounded experimental workload')
try:
    end=time.monotonic()+350
    while time.monotonic()<end:
        print(f'INHIBIT {time.monotonic():.3f} {int(all(p.HasInhibition(dbus.UInt32(b)) for b in (1,4)))}',flush=True)
        time.sleep(2)
finally:
    s.UnInhibit(d);p.ReleaseInhibition(c)
