import gi,sys,json,time
gi.require_version('Gst','1.0')
from gi.repository import Gst
Gst.init(None)
clip,mode,late,sync,full=sys.argv[1:]
dec='v4l2slav1dec' if mode.startswith('hw') else 'vp9dec'
caps='video/x-raw(memory:DMABuf),format=DMA_DRM' if mode=='hw-dma' else 'video/x-raw,format=NV12'
if mode=='sw': caps='videoconvert ! video/x-raw,format=NV12'
sink='waylandsink name=out fullscreen='+full+' max-lateness='+late+' sync='+sync
if mode=='hw-null': caps='video/x-raw(memory:DMABuf),format=DMA_DRM'; sink='fakesink name=out sync=false'
p=Gst.parse_launch('filesrc location="'+clip+'" ! matroskademux ! av1parse ! '+dec+' ! '+caps+' ! '+sink)
out=p.get_by_name('out'); counts=[0]; first=[None]; last=[None]
def probe(pad,info):
    b=info.get_buffer()
    if b:
        counts[0]+=1
        if first[0] is None:first[0]=time.monotonic()
        last[0]=time.monotonic()
    return Gst.PadProbeReturn.OK
out.get_static_pad('sink').add_probe(Gst.PadProbeType.BUFFER,probe)
t=time.monotonic(); p.set_state(Gst.State.PLAYING)
try:
    m=p.get_bus().timed_pop_filtered(45*Gst.SECOND,Gst.MessageType.ERROR|Gst.MessageType.EOS)
    if not m:raise RuntimeError('timeout')
    if m.type==Gst.MessageType.ERROR:raise RuntimeError(str(m.parse_error()))
    st=out.get_property('stats')
    result=dict(mode=mode,late=late,sync=sync,fullscreen=full,elapsed=time.monotonic()-t,buffers=counts[0],rendered=st.get_value('rendered'),dropped=st.get_value('dropped'),caps=out.get_static_pad('sink').get_current_caps().to_string(),arrival_seconds=last[0]-first[0] if counts[0]>1 else None)
    print(json.dumps(result),flush=True)
finally:p.set_state(Gst.State.NULL)
