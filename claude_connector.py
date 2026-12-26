"""Lets the Claude app on this Mac use Sticker Maker (an MCP server over stdio). The website must be running."""
import base64, json, os, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("STICKER_DATA", os.path.join(HERE, "data"))
BASE = "http://localhost:%s" % os.environ.get("STICKER_PORT", "8765")
text, flag = {"type": "string"}, {"type": "boolean"}

TOOLS = [
    {"name": "preview_sticker",
     "description": "Draw a sticker and see it, without printing. Always do this first and show the person the result. "
     "Stickers are 46 x 69 mm, upright, black and white. Use 'text' (title, message, emoji, style, frame, dark), "
     "'checklist' (title, items, footer), or 'photo' (image_path, caption, brightness). For your own design, use "
     "'photo' with art=true and a black-on-white PNG of about 474 x 710 pixels.",
     "annotations": {"readOnlyHint": True},
     "inputSchema": {"type": "object", "required": ["template"], "properties": {
         "template": {"type": "string", "enum": ["text", "checklist", "photo"]},
         "title": text, "message": text, "emoji": text, "footer": text, "caption": text,
         "style": {"type": "string", "enum": ["bold", "serif", "typewriter", "hand"]}, "frame": flag, "dark": flag,
         "items": {"type": "array", "maxItems": 6, "items": {"type": "object", "properties": {"text": text, "done": flag}}},
         "image_path": {"type": "string", "description": "Full path of a JPEG or PNG on this Mac"},
         "brightness": {"type": "number", "minimum": -50, "maximum": 50}, "art": flag}}},
    {"name": "print_sticker",
     "description": "Print one previewed sticker. This uses up a real sticker, so call it only after the person has "
     "said yes to that exact preview. Never call it again by yourself: ask what came out first.",
     "annotations": {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False},
     "inputSchema": {"type": "object", "required": ["preview_id"], "properties": {
         "preview_id": text, "again": {"type": "boolean", "description": "True only if they asked for another copy"}}}},
    {"name": "sticker_status",
     "description": "How a print is going (give job_id), or whether the printer is on and has paper (no job_id). Uses no sticker.",
     "annotations": {"readOnlyHint": True},
     "inputSchema": {"type": "object", "properties": {"job_id": text}}},
]


def call(path, body=None):
    key = open(os.path.join(DATA, "key.txt")).read().strip()
    request = urllib.request.Request(BASE + path, json.dumps(body).encode() if body is not None else None,
                                     {"X-Sticker-Key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=110) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(json.load(e).get("error", "Something went wrong."))
    except (OSError, urllib.error.URLError):
        raise RuntimeError("Sticker Maker isn't running. Ask them to open start.command on this Mac.")


def run(name, a):
    say = lambda t: {"type": "text", "text": t}
    if name == "preview_sticker":
        options = {k: v for k, v in a.items() if k != "image_path"}
        if a.get("image_path"):
            path = os.path.expanduser(a["image_path"])
            if not path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) or os.path.getsize(path) > 8_000_000:
                raise RuntimeError("Use a JPEG, PNG or WebP under 8 MB.")
            options["image"] = base64.b64encode(open(path, "rb").read()).decode()
        r = call("/api/preview", dict(options, inline=True))
        return [{"type": "image", "data": r["image"], "mimeType": "image/png"},
                say("preview_id: %s. Show this to them and ask before printing." % r["id"])]
    if name == "print_sticker":
        r = call("/api/print", {"id": a.get("preview_id"), "again": a.get("again") is True})
        return [say("Sent to the queue. job_id: %s. It takes about 20 seconds; check with sticker_status." % r["id"])]
    if name == "sticker_status":
        return [say(json.dumps(call("/api/jobs/" + str(a["job_id"]) if a.get("job_id") else "/api/printer")))]
    raise RuntimeError("Unknown tool")


for line in sys.stdin:
    try:
        m = json.loads(line)
    except ValueError:
        continue
    if "id" not in m:
        continue
    method, params, answer = m.get("method"), m.get("params") or {}, {"jsonrpc": "2.0", "id": m["id"]}
    if method == "initialize":
        answer["result"] = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                            "serverInfo": {"name": "sticker-maker", "version": "1.0.0"}}
    elif method == "tools/list":
        answer["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            answer["result"] = {"content": run(params.get("name"), params.get("arguments") or {})}
        except Exception as e:
            answer["result"] = {"content": [{"type": "text", "text": str(e)}], "isError": True}
    elif method == "ping":
        answer["result"] = {}
    else:
        answer["error"] = {"code": -32601, "message": "Not supported"}
    print(json.dumps(answer), flush=True)
