import gi,sys,hashlib,pathlib,json
gi.require_version('Gst','1.0');gi.require_version('GstVideo','1.0');gi.require_version('GstApp','1.0')
from gi.repository import Gst,GstVideo,GstApp
Gst.init(None)
p=Gst.parse_launch('filesrc location="'+sys.argv[1]+'" ! matroskademux ! av1parse ! v4l2slav1dec ! video/x-raw,format=NV12 ! appsink name=out sync=false max-buffers=2')
sink=p.get_by_name('out'); bus=p.get_bus(); hashes=[]; layout=None
p.set_state(Gst.State.PLAYING)
try:
 while True:
  sample=sink.try_pull_sample(5*Gst.SECOND)
  if sample is None:
   m=bus.pop_filtered(Gst.MessageType.ERROR)
   if m: raise RuntimeError(str(m.parse_error()))
   if sink.is_eos(): break
   raise RuntimeError('sample timeout')
  b=sample.get_buffer();caps=sample.get_caps();v=GstVideo.VideoInfo.new_from_caps(caps)
  m=GstVideo.buffer_get_video_meta(b)
  assert v.width==1280 and v.height==720 and v.finfo.name=='NV12'
  off=list(m.offset if m else v.offset);stride=list(m.stride if m else v.stride)
  data=b.extract_dup(0,b.get_size())
  h=hashlib.md5()
  for plane,rows in ((0,v.height),(1,v.height//2)):
   assert stride[plane]>=v.width and off[plane]+(rows-1)*stride[plane]+v.width<=len(data)
   for i in range(rows):
    start=off[plane]+i*stride[plane];h.update(data[start:start+v.width])
  hashes.append(h.hexdigest())
  if layout is None:layout=dict(size=len(data),offset=off,stride=stride,meta=bool(m),caps=caps.to_string())
  if len(hashes)>90:raise RuntimeError('unexpected extra frames')
finally:p.set_state(Gst.State.NULL)
ref=[x.split(',')[-1].strip() for x in pathlib.Path(sys.argv[2]).read_text().splitlines() if not x.startswith('#')]
print(json.dumps(dict(layout=layout,frames=len(hashes),matches=sum(x==y for x,y in zip(hashes,ref)),mismatches=[i for i,(x,y) in enumerate(zip(hashes,ref)) if x!=y]),indent=2))
assert len(hashes)==len(ref)==90 and hashes==ref
