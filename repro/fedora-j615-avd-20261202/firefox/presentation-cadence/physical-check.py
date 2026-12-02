import os,sys,socket,json,time,subprocess,tempfile,pathlib,signal
from contextlib import ExitStack
r=pathlib.Path(__file__).resolve().parent
port=18765
mp=28372
class Client:
    def __init__(self,s):
        self.s=s;self.f=s.makefile("rb");self.seq=0
    def read(self):
        digits=bytearray()
        while True:
            c=self.f.read(1)
            if not c: raise EOFError("Marionette connection closed")
            if c==b":":break
            digits.extend(c)
            if len(digits)>12:raise ValueError("Bad frame")
        n=int(digits);assert n<10000000
        return json.loads(self.f.read(n))
    def call(self,name,args={}):
        self.seq+=1
        msg=json.dumps([0,self.seq,name,args]).encode()
        self.s.sendall(str(len(msg)).encode()+b":"+msg)
        x=self.read()
        if x[0]!=1 or x[1]!=self.seq or x[2]:raise RuntimeError((name,x))
        return x[3]
    def script(self,js):
        res=self.call("WebDriver:ExecuteScript",dict(script=js,args=[],newSandbox=True,sandbox="default",line=1,filename="m3-lab"))
        return res.get("value",res)
def wait(fn,limit=15):
    t=time.monotonic()+limit
    while time.monotonic()<t:
        v=fn()
        if v:return v
        time.sleep(.3)
    raise TimeoutError("condition not satisfied")
def stop(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
with ExitStack() as st:
    profile=pathlib.Path(st.enter_context(tempfile.TemporaryDirectory(prefix="m3-lab-profile-")))
    prefs={
        "marionette.port":mp,"browser.shell.checkDefaultBrowser":False,
        "browser.startup.homepage_override.mstone":"ignore","browser.aboutwelcome.enabled":False,
        "media.autoplay.default":0,"datareporting.healthreport.uploadEnabled":False,
        "toolkit.telemetry.enabled":False,"app.update.auto":False
    }
    (profile/"user.js").write_text("".join("user_pref("+json.dumps(k)+","+json.dumps(v)+");\n" for k,v in prefs.items()))
    server=subprocess.Popen([sys.executable,str(r/"server.py"),str(port)],stdout=st.enter_context(open(r/"physical-server.log","w")),stderr=subprocess.STDOUT)
    st.callback(stop,server)
    env=dict(os.environ,MOZ_ENABLE_WAYLAND="1")
    env.pop("MOZ_HEADLESS",None)
    assert not any(k.startswith("MOZ_DISABLE_") and "SANDBOX" in k for k in env), "sandbox disabling environment present"
    env["MOZ_SANDBOX_LOGGING"]="1"
    env["MOZ_LOG"]="FFmpegVideo:4,PlatformDecoderModule:3"
    env.pop("LIBVA_V4L2_TRACE",None)
    assert env.get("LIBVA_DRIVER_NAME")=="asahi"
    assert env.get("LIBVA_DRIVERS_PATH")=="/opt/m3-gpu-lab-161/mesa/lib"
    assert env.get("WAYLAND_DISPLAY")
    mode=os.environ["LAB_GRAPHICS_MODE"]
    assert mode in ("stock","candidate")
    browser=subprocess.Popen([os.environ["LAB_FIREFOX_BINARY"],"--no-remote","--profile",str(profile),"--marionette","about:blank"],env=env,stdout=st.enter_context(open(r/"physical-firefox.log","w")),stderr=subprocess.STDOUT)
    st.callback(stop,browser)
    (r/"browser.pid").write_text(str(browser.pid)+"\n")
    def connect():
        try:return socket.create_connection(("127.0.0.1",mp),timeout=2)
        except OSError:return None
    sock=wait(connect,25);sock.settimeout(20);st.callback(sock.close)
    c=Client(sock);print("HELLO",c.read(),flush=True)
    session=c.call("WebDriver:NewSession",{"capabilities":{}})
    print("SESSION",session,flush=True)
    assert session["capabilities"]["browserVersion"]=="161.0"
    assert not session["capabilities"]["moz:headless"]
    pid=session["capabilities"]["moz:processID"]
    c.call("WebDriver:Navigate",{"url":f"http://127.0.0.1:{port}/index.html"})
    def click(selector):
        e=c.call("WebDriver:FindElement",{"using":"css selector","value":selector})
        if "value" in e:e=e["value"]
        element=e["element-6066-11e4-a52e-4f735466cecf"]
        c.call("WebDriver:ElementClick",{"id":element})
    def status():
        return c.script("const v=document.querySelector('video'),q=v.getVideoPlaybackQuality();return {time:v.currentTime,ready:v.readyState,frames:q.totalVideoFrames,dropped:q.droppedVideoFrames,width:v.videoWidth,height:v.videoHeight,error:v.error?.code??null,fullscreen:!!document.fullscreenElement,paused:v.paused};")
    c.call("WebDriver:SetWindowRect",{"x":100,"y":100,"width":1100,"height":780})
    click("#play")
    a=wait(lambda:(x if (x:=status())["time"]>1 and x["frames"]>10 else None),20)
    print("PLAY",json.dumps(a),flush=True)
    maps=pathlib.Path(f"/proc/{pid}/maps").read_text()
    graphics=sorted(set(l.split()[-1] for l in maps.splitlines() if "libgallium" in l or "libvulkan_asahi" in l))
    print("BROWSER_GRAPHICS",graphics,flush=True)
    (r/"graphics-maps.json").write_text(json.dumps(graphics))
    if mode=="candidate":
        expected=os.environ["LAB_GRAPHICS_PREFIX"]
        assert any(expected+"/lib/" in x and "libgallium" in x for x in graphics),graphics
        assert any(expected+"/lib/" in x and "libvulkan_asahi" in x for x in graphics),graphics
    else:
        # Software WebRender can run without Gallium in the parent process.
        print("STOCK_BROWSER_PARENT_MAPS",graphics,flush=True)
        assert all("/Projects/m3-gpu/" not in x for x in graphics),graphics
    def observe(label,height,seconds):
        c.script("document.documentElement.dataset.labFrameCommand='start';return true;")
        start=status();start["observed_monotonic"]=time.monotonic();print(label+"_START",json.dumps(start),flush=True)
        time.sleep(seconds)
        end=status();end["observed_monotonic"]=time.monotonic();print(label+"_END",json.dumps(end),flush=True)
        assert end["height"]==height and end["ready"]>=2 and end["error"] is None and not end["paused"] and end["frames"]>start["frames"]+10,(start,end)
        c.script("document.documentElement.dataset.labFrameCommand='stop';return true;")
        callbacks=wait(lambda:c.script("return JSON.parse(document.documentElement.dataset.labFrameResult||'null');"),3)
        assert callbacks and callbacks["video"]["count"]>10 and callbacks["animation"]["count"]>10, callbacks
        print(label+"_CALLBACKS",json.dumps(callbacks),flush=True)
        return dict(start=start,end=end,callbacks=callbacks)
    def fullscreen():
        click("#full")
        return wait(lambda:(x if (x:=status())["fullscreen"] else None),12)
    def exit_fullscreen():
        c.script("document.exitFullscreen();return true;")
        return wait(lambda:(x if not (x:=status())["fullscreen"] else None),12)
    results=[observe("WINDOWED_720",720,3)]
    fullscreen()
    c.script("const v=document.querySelector('video');v.src='sample4k.webm';v.play().catch(()=>{});return true;")
    wait(lambda:(x if (x:=status())["height"]==2160 and x["frames"]>10 and x["ready"]>=2 and not x["paused"] else None),30)
    results.append(observe("FULLSCREEN_4K60",2160,15))
    c.script("document.exitFullscreen();return true;")
    wait(lambda:not status()["fullscreen"],12)
    results.append(observe("WINDOWED_4K60",2160,15))
    fullscreen()
    c.script("const v=document.querySelector('video');v.src='sample1440.webm';v.play().catch(()=>{});return true;")
    wait(lambda:(x if (x:=status())["height"]==1440 and x["frames"]>10 and x["ready"]>=2 and not x["paused"] else None),30)
    results.append(observe("FULLSCREEN_1440",1440,5))
    c.script("document.exitFullscreen();return true;")
    wait(lambda:not status()["fullscreen"],12)
    c.call("Marionette:Quit",{"flags":["eAttemptQuit"]})
    browser.wait(timeout=35)
    (r/"playback-summary.json").write_text(json.dumps({"results":results,"browser_exit":browser.returncode,"qualification":"local generated VP9; RDD sandbox retained; 4K60 windowed/fullscreen and 1440p teardown"},indent=2)+"\n")
    print("SANDBOXED_PLAYBACK_COMPLETE",flush=True)
