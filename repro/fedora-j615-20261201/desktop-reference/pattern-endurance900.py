import sys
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
QTimer.singleShot(1115000,app.quit)
sys.exit(app.exec())
