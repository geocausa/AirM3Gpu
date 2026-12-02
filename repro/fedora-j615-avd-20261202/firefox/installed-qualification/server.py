from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json,sys,time,os
root=Path(__file__).resolve().parent
os.chdir(root)
class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path!='/event': self.send_error(404);return
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=8192: self.send_error(413);return
        try: event=json.loads(self.rfile.read(n))
        except (ValueError,UnicodeError): self.send_error(400);return
        if not isinstance(event,dict): self.send_error(400);return
        with open(root/'events.jsonl','a') as f:
            f.write(json.dumps(dict(wall=time.time(),event=event),separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
        self.send_response(204);self.end_headers()
    def do_GET(self):
        if self.path.split('?',1)[0] not in ('/','/index.html','/sample.webm','/sample4k.webm','/sample1440.webm','/favicon.ico'):
            self.send_error(404);return
        super().do_GET()
ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1]) if len(sys.argv)>1 else 18764),Handler).serve_forever()
