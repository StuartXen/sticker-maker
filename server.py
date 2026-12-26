"""Sticker Maker: the website, the print queue and the page for AIs. Run ./start.command, or:

  python server.py            print for real
  python server.py --fake     pretend printer, nothing is printed
"""
import base64, hmac, io, json, os, queue, secrets, socket, subprocess, sys, tempfile, threading, time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import segno
import render

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("STICKER_DATA", os.path.join(HERE, "data"))
PORT = int(os.environ.get("STICKER_PORT", "8765"))
FAKE = "--fake" in sys.argv
MAX_BODY, MAX_WAITING, KEEP = 12 * 1024 * 1024, 10, 60


def load_key():
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, "key.txt")
    if not os.path.exists(path):
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(9))
    return open(path).read().strip()


KEY = load_key()
lock, printer_lock = threading.Lock(), threading.Lock()
previews, jobs, waiting = OrderedDict(), OrderedDict(), queue.Queue()


def host_name():
    try:
        name = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True).stdout.strip()
        return name + ".local" if name else socket.gethostname()
    except OSError:
        return socket.gethostname()


HOST = host_name()


def run_printer(*args):
    if FAKE:
        time.sleep(1.5)
        return dict(result="ok", model="MS100", battery="100", state="ready") if args[0] == "status" else \
            dict(result="done", message="Pretend printer: nothing was really printed.")
    with printer_lock:
        try:
            out = subprocess.run([sys.executable, os.path.join(HERE, "printer.py"), *args],
                                 capture_output=True, text=True, timeout=100)
            return json.loads(out.stdout.strip().splitlines()[-1])
        except (subprocess.TimeoutExpired, IndexError, ValueError):
            return dict(result="unconfirmed" if args[0] == "print" else "off",
                        message="Something went wrong talking to the printer. Check what came out before trying again.")


def worker():
    while True:
        job = waiting.get()
        job["state"] = "printing"
        with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as f:
            f.write(job["dots"])
        try:
            answer = run_printer("print", f.name)
            job.update(state=answer.get("result", "failed"), message=answer.get("message", ""))
        except Exception as e:
            job.update(state="unconfirmed", message="Something went wrong. Check what came out before trying again.")
            print("print error:", e, file=sys.stderr)
        finally:
            os.unlink(f.name)


def new_preview(options):
    image = render.render(options)
    pid = secrets.token_hex(6)
    with lock:
        previews[pid] = dict(png=render.to_png(image), dots=render.to_dots(image), printed=False)
        while len(previews) > KEEP:
            previews.popitem(last=False)
    return pid


def new_job(pid, again):
    with lock:
        p = previews.get(pid)
        if not p:
            raise render.StickerError("That preview has expired. Make a new one.")
        if p["printed"] and again is not True:
            raise render.StickerError("This sticker was already sent. Look at what came out, then send "
                                      "\"again\": true if another copy is really wanted.")
        if waiting.qsize() >= MAX_WAITING:
            raise render.StickerError("The queue is full. Wait for some stickers to print.")
        p["printed"] = True
        job = dict(id=secrets.token_hex(6), state="waiting", message="", dots=p["dots"])
        jobs[job["id"]] = job
        while len(jobs) > KEEP:
            jobs.popitem(last=False)
    waiting.put(job)
    return public(job)


def public(job):
    return dict(id=job["id"], state=job["state"], message=job["message"],
                waiting=sum(j["state"] in ("waiting", "printing") for j in list(jobs.values())))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "StickerMaker"
    timeout = 30

    def log_message(self, *_):  # the default log would write the key into the terminal
        pass

    def reply(self, code, body, kind="application/json"):
        body = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, query):
        given = self.headers.get("X-Sticker-Key") or query.get("k", [""])[0]
        return hmac.compare_digest(given.encode(), KEY.encode())

    def do_GET(self):
        url = urlparse(self.path)
        query, path = parse_qs(url.query), url.path
        if path == "/":
            return self.reply(200, open(os.path.join(HERE, "web", "index.html"), "rb").read(), "text/html; charset=utf-8")
        if path == "/printer.jpg":  # optional: add your own photo of the printer
            photo = os.path.join(HERE, "web", "printer.jpg")
            return self.reply(200, open(photo, "rb").read(), "image/jpeg") if os.path.exists(photo) else \
                self.reply(404, dict(error="No photo."))
        if not self.allowed(query):
            return self.reply(403, dict(error="Open the full link shown on the Mac. It ends in a key."))
        if path == "/ai":
            host = self.headers.get("Host", "localhost:%d" % PORT)
            if not all(c.isalnum() or c in ".-:[]" for c in host):
                host = "localhost:%d" % PORT
            text = open(os.path.join(HERE, "web", "ai.md"), encoding="utf-8").read()
            return self.reply(200, text.replace("{{BASE}}", "http://" + host).replace("{{KEY}}", KEY).encode(),
                              "text/markdown; charset=utf-8")
        if path == "/api/info":
            return self.reply(200, dict(phone="http://%s:%d/?k=%s" % (HOST, PORT, KEY), fake=FAKE,
                                        ai="http://localhost:%d/ai?k=%s" % (PORT, KEY)))
        if path == "/api/phone.svg":
            out = io.BytesIO()
            segno.make("http://%s:%d/?k=%s" % (HOST, PORT, KEY), micro=False).save(out, kind="svg", scale=6, border=2)
            return self.reply(200, out.getvalue(), "image/svg+xml")
        if path == "/api/printer":
            if any(j["state"] in ("waiting", "printing") for j in list(jobs.values())):
                return self.reply(200, dict(result="printing", message="A sticker is printing."))
            return self.reply(200, run_printer("status"))
        if path.startswith("/api/previews/") and path.endswith(".png"):
            p = previews.get(path[14:-4])
            return self.reply(200, p["png"], "image/png") if p else self.reply(404, dict(error="Preview expired."))
        if path.startswith("/api/jobs/"):
            job = jobs.get(path[10:])
            return self.reply(200, public(job)) if job else self.reply(404, dict(error="No such sticker."))
        self.reply(404, dict(error="Not found."))

    def do_POST(self):
        url = urlparse(self.path)
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            self.close_connection = True
            return self.reply(413, dict(error="That's too big. Use a smaller photo."))
        body = self.rfile.read(int(length))
        if not self.allowed({}):  # header only, so another website can't trigger a print
            return self.reply(403, dict(error="Open the full link shown on the Mac. It ends in a key."))
        try:
            data = json.loads(body or b"{}")
            if not isinstance(data, dict):
                raise ValueError
            if url.path == "/api/preview":
                pid = new_preview(data)
                return self.reply(200, dict(id=pid, png="/api/previews/%s.png" % pid,
                                            image=base64.b64encode(previews[pid]["png"]).decode()
                                            if data.get("inline") else None))
            if url.path == "/api/print":
                return self.reply(200, new_job(str(data.get("id")), data.get("again")))
        except render.StickerError as e:
            return self.reply(400, dict(error=str(e)))
        except (ValueError, TypeError, AttributeError):
            return self.reply(400, dict(error="I couldn't read that request."))
        except Exception as e:
            print("error:", repr(e), file=sys.stderr)
            return self.reply(500, dict(error="Something went wrong making that sticker."))
        self.reply(404, dict(error="Not found."))


if __name__ == "__main__":
    threading.Thread(target=worker, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("Sticker Maker is running%s.\n\n  On this Mac:  http://localhost:%d/?k=%s\n  On a phone:   http://%s:%d/?k=%s"
          "\n\nThe phone must be on the same Wi-Fi. Anyone with the link can print, so share it with care."
          "\nPress Control-C to stop." % (" with a PRETEND printer" if FAKE else "", PORT, KEY, HOST, PORT, KEY), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
