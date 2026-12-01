import sys,time,dbus
from PyQt6.QtCore import QByteArray, QUrl, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
app=QGuiApplication(sys.argv)
engine=QQmlApplicationEngine()
engine.loadData(QByteArray(b'''
import QtQuick
import QtQuick.Window
Window {
  visibility: Window.FullScreen; visible: true
  title: "M3 GPU Lab deterministic pattern"
  width: 1000; height: 700
  color: "#e01020"
  Rectangle { x: parent.width/2; width: parent.width/2; height: parent.height/2; color: "#10d030" }
  Rectangle { y: parent.height/2; width: parent.width/2; height: parent.height/2; color: "#2040e0" }
  Rectangle { x: parent.width/2; y: parent.height/2; width: parent.width/2; height: parent.height/2; color: "#e0d020" }
  Rectangle { y: parent.height/2-5; width: 10; height:10; color: "white"; NumberAnimation on x { from:0; to:990; duration:1000; loops:Animation.Infinite } }
}
'''),QUrl("file:///m3-gpu-lab-pattern.qml"))
if not engine.rootObjects(): sys.exit(2)
bus=dbus.SessionBus()
policy=dbus.Interface(bus.get_object('org.kde.Solid.PowerManagement','/org/kde/Solid/PowerManagement/PolicyAgent'),'org.kde.Solid.PowerManagement.PolicyAgent')
saver=dbus.Interface(bus.get_object('org.freedesktop.ScreenSaver','/ScreenSaver'),'org.freedesktop.ScreenSaver')
cookie=policy.AddInhibition(dbus.UInt32(5),'M3 GPU lab display qualification','bounded experimental workload')
screen_cookie=saver.Inhibit('M3 GPU lab display qualification','bounded experimental workload')
def release():
    try: saver.UnInhibit(screen_cookie)
    finally: policy.ReleaseInhibition(cookie)
app.aboutToQuit.connect(release)
# frameSwapped counts actual Qt window presentation submissions, not just timer ticks.
frames=0
def swapped():
    global frames
    frames+=1
engine.rootObjects()[0].frameSwapped.connect(swapped)
def heartbeat():
    active=all(bool(policy.HasInhibition(dbus.UInt32(bit))) for bit in (1,4))
    print(f'FRAME {time.monotonic():.3f} {frames} inhibit={int(active)}',flush=True)
timer=QTimer()
timer.timeout.connect(heartbeat)
timer.start(2000)
QTimer.singleShot(1115000,app.quit)
sys.exit(app.exec())
