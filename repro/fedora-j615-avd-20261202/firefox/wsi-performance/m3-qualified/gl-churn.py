import ctypes as C,json,os,pathlib,time,sys
from PyQt6.QtGui import QGuiApplication,QSurfaceFormat
from PyQt6.QtOpenGL import QOpenGLWindow
from PyQt6.QtCore import QTimer
p=pathlib.Path(__file__).resolve().parent
fmt=QSurfaceFormat();fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGLES);fmt.setVersion(3,0);fmt.setSwapInterval(1);QSurfaceFormat.setDefaultFormat(fmt)
app=QGuiApplication([]);app.setQuitOnLastWindowClosed(False)
gl=C.CDLL('libGLESv2.so.2');gl.glGetString.argtypes=[C.c_uint];gl.glGetString.restype=C.c_char_p;gl.glClearColor.argtypes=[C.c_float]*4;gl.glClear.argtypes=[C.c_uint];gl.glReadPixels.argtypes=[C.c_int,C.c_int,C.c_int,C.c_int,C.c_uint,C.c_uint,C.c_void_p];gl.glGetError.restype=C.c_uint
log=open(p/'events.jsonl','w',buffering=1);errors=[];counts=[];renderers=set();windows=[];rounds=18;step=0

def record(kind,**kw):
 log.write(json.dumps(dict(t=time.time(),event=kind,**kw))+'\n');log.flush();os.fsync(log.fileno())
class Window(QOpenGLWindow):
 def __init__(self,i):
  super().__init__(QOpenGLWindow.UpdateBehavior.NoPartialUpdate);self.i=i;self.paints=0;self.swaps=0;self.setTitle('M3 OpenGL lifetime regression '+str(i));self.resize(640,480);self.frameSwapped.connect(self.swapped)
 def swapped(self):self.swaps+=1
 def initializeGL(self):
  renderer=gl.glGetString(0x1F01); renderer=renderer.decode() if renderer else 'NONE';renderers.add(renderer);record('renderer',window=self.i,name=renderer)
  if renderer=='NONE':errors.append('no renderer')
 def paintGL(self):
  self.paints+=1;color=(1,0,0) if (self.paints+self.i)%2 else (0,1,0)
  gl.glClearColor(*color,1);gl.glClear(0x4000);pixel=(C.c_ubyte*4)();gl.glReadPixels(0,0,1,1,0x1908,0x1401,pixel);err=gl.glGetError()
  if tuple(pixel[:3])!=tuple(x*255 for x in color) or err:errors.append(dict(window=self.i,expected=color,actual=list(pixel),gl_error=err))
 def dispose(self):
  counts.append(dict(window=self.i,paints=self.paints,swaps=self.swaps));self.close();self.deleteLater()
def repaint():
 for w in windows:w.update()
timer=QTimer();timer.timeout.connect(repaint);timer.start(50)
def next_step():
 global step,windows
 i,j=divmod(step,6)
 if i==rounds:
  timer.stop();result=dict(rounds=rounds,windows=len(counts),paints=sum(x['paints'] for x in counts),swaps=sum(x['swaps'] for x in counts),renderers=sorted(renderers),errors=errors,counts=counts);record('COMPLETE',**result);(p/'summary.json').write_text(json.dumps(result,indent=2));app.quit();return
 if j==0:windows=[Window(i*2),Window(i*2+1)];[w.show() for w in windows];record('create',round=i)
 elif j==1:windows[0].showFullScreen();record('fullscreen',round=i)
 elif j==2:windows[0].showNormal();windows[0].resize(1100,780);windows[1].resize(820,560);record('resize',round=i)
 elif j==3:windows[1].showFullScreen();record('second_fullscreen',round=i)
 elif j==4:windows[1].showNormal();windows[1].resize(900,620);record('restore',round=i)
 else:
  for w in windows:w.dispose()
  windows=[];record('close',round=i,counts=counts[-2:])
 step+=1;QTimer.singleShot(600,next_step)
QTimer.singleShot(100,next_step);rc=app.exec();log.close();assert not errors,errors;assert len(counts)==rounds*2 and min(x['paints'] for x in counts)>0 and min(x['swaps'] for x in counts)>0;raise SystemExit(rc)
