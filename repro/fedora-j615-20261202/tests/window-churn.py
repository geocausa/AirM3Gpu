import json, os, time, pathlib
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtGui import QPainter, QColor
from PyQt6.QtCore import QTimer, Qt
p=pathlib.Path(__file__).resolve().parent
app=QApplication([]); app.setQuitOnLastWindowClosed(False)
class Window(QWidget):
    def __init__(self,i):
        super().__init__();self.i=i;self.paint_count=0;self.setWindowTitle('M3 local window regression '+str(i));self.resize(640,480)
    def paintEvent(self,e):
        self.paint_count+=1; q=QPainter(self);w=self.width();h=self.height();a=(self.i+self.paint_count)%2
        for x,y,c in ((0,0,'#e02030'),(1,0,'#20c050'),(0,1,'#3060d0'),(1,1,'#e0c020')):
            q.fillRect(x*w//2,y*h//2,w//2+1,h//2+1,QColor(c if not a else '#203040'))
        q.end()
log=open(p/'window-events.jsonl','w',buffering=1)
def record(kind,**kw):
    log.write(json.dumps(dict(t=time.time(),event=kind,**kw))+'\n');log.flush();os.fsync(log.fileno())
rounds=12; windows=[]; counts=[];step=0;frame=0
sizes=[(640,480),(1100,780),(900,620)]
def tick():
    global frame
    frame+=1
    for w in windows:w.update()
repaint=QTimer();repaint.timeout.connect(tick);repaint.start(33)
def next_step():
    global step,windows
    i,j=divmod(step,6)
    if i==rounds:
        repaint.stop(); record('COMPLETE',rounds=rounds,windows_created=len(counts),painted=sum(counts));assert len(counts)==rounds*2 and min(counts)>0;app.quit();return
    if j==0:
        windows=[Window(i*2),Window(i*2+1)];[w.show() for w in windows];record('create',round=i)
    elif j==1:
        windows[0].showFullScreen();record('fullscreen',round=i)
    elif j==2:
        windows[0].showNormal();windows[0].resize(*sizes[i%3]);windows[1].resize(820,560);record('restore_resize',round=i)
    elif j==3:
        windows[1].showFullScreen();record('second_fullscreen',round=i)
    elif j==4:
        windows[1].showNormal();windows[1].resize(*sizes[(i+1)%3]);record('second_restore',round=i)
    else:
        for w in windows:counts.append(w.paint_count);w.close();w.deleteLater()
        windows=[];record('close',round=i,paint_counts=counts[-2:])
    step+=1;QTimer.singleShot(300,next_step)
QTimer.singleShot(100,next_step);rc=app.exec();log.close();raise SystemExit(rc)
