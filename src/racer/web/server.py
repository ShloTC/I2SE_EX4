import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2


PAGE = """<!doctype html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Amazing Race</title>
<style>body{font:16px system-ui;max-width:720px;margin:1.5rem auto;padding:0 1rem}
button,input{font:inherit;padding:.6rem;margin:.2rem}img{width:100%;max-width:640px}
#stop{background:#b21d25;color:white}</style></head>
<body><h1>The Amazing Race</h1>
<label>Access token <input id="token" type="password" autocomplete="off"></label>
<p><button id="start">Start run</button><button id="stop">Stop</button></p>
<p id="status">Enter the token to connect.</p><img id="preview" alt="Run preview">
<script>
const token = document.getElementById('token');
const statusEl = document.getElementById('status');
const preview = document.getElementById('preview');
let imageUrl;
async function call(path, method='GET') {
  return fetch(path, {method, headers:{Authorization:'Bearer '+token.value}});
}
async function action(path) {
  try {let r=await call(path,'POST'); if(!r.ok) statusEl.textContent=await r.text();}
  catch(e){statusEl.textContent=String(e);}
}
document.getElementById('start').onclick=()=>action('/start');
document.getElementById('stop').onclick=()=>action('/stop');
setInterval(async()=>{
  if(!token.value) return;
  try {
    let r=await call('/status');
    if(!r.ok){statusEl.textContent='Access denied';return;}
    let s=await r.json();statusEl.textContent=JSON.stringify(s);
    let p=await call('/preview');
    if(p.ok){let next=URL.createObjectURL(await p.blob());preview.src=next;
      if(imageUrl) URL.revokeObjectURL(imageUrl);imageUrl=next;}
  } catch(e){statusEl.textContent=String(e);}
},750);
</script></body></html>"""


class RunManager:
    def __init__(self, run):
        self._run = run
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._thread = None
        self._state = "stopped"
        self._frames = 0
        self._error = None
        self._preview = None
        self._last_preview_at = 0.0

    def start(self):
        with self._lock:
            if self._state in ("running", "stopping"):
                return False
            self._event = threading.Event()
            self._state, self._frames, self._error, self._preview = "running", 0, None, None
            self._thread = threading.Thread(target=self._worker, daemon=True)
            self._thread.start()
            return True

    def _worker(self):
        try:
            reason = self._run(self._event, self._on_frame)
            with self._lock:
                self._state = "stopped"
                self._error = None if reason in ("end of source", "time limit", "operator stop") else reason
        except Exception as exc:
            with self._lock:
                self._state, self._error = "fault", str(exc)

    def _on_frame(self, image, count, valid):
        now = time.monotonic()
        if now - self._last_preview_at < 0.25:
            with self._lock:
                self._frames = count
            return
        self._last_preview_at = now
        preview = cv2.resize(image, (min(640, image.shape[1]),
            max(1, round(image.shape[0] * min(640, image.shape[1]) / image.shape[1]))))
        ok, encoded = cv2.imencode(".jpg", preview)
        with self._lock:
            self._frames = count
            if ok:
                self._preview = encoded.tobytes()

    def stop(self):
        with self._lock:
            if self._state == "running":
                self._state = "stopping"
                self._event.set()

    def wait(self, timeout=None):
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def status(self):
        with self._lock:
            return {"state": self._state, "frames": self._frames, "error": self._error}

    def preview(self):
        with self._lock:
            return self._preview


def make_server(address, token, manager):
    if not token or len(token) < 16:
        raise ValueError("RACER_WEB_TOKEN must contain at least 16 characters")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def respond(self, status, body=b"", content_type="text/plain; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            supplied = self.headers.get("Authorization", "")
            return hmac.compare_digest(supplied.encode(), ("Bearer " + token).encode())

        def do_GET(self):
            if self.path == "/":
                return self.respond(200, PAGE.encode(), "text/html; charset=utf-8")
            if not self.authorized():
                return self.respond(401, b"Unauthorized")
            if self.path == "/status":
                return self.respond(200, json.dumps(manager.status()).encode(), "application/json")
            if self.path == "/preview":
                image = manager.preview()
                return self.respond(200, image, "image/jpeg") if image else self.respond(404)
            return self.respond(404)

        def do_POST(self):
            if not self.authorized():
                return self.respond(401, b"Unauthorized")
            if self.path == "/start":
                return self.respond(200 if manager.start() else 409)
            if self.path == "/stop":
                manager.stop()
                return self.respond(200)
            return self.respond(404)

    return ThreadingHTTPServer(address, Handler)

