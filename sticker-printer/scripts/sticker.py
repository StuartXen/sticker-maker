"""The one tool an AI needs: find the printer, check it, preview a sticker, print it. Every command prints JSON.

Safety lives here, not in the instructions: printing needs an exact preview plus --approved, prints one copy,
and refuses to repeat a sticker unless --another-copy is given.
"""
import argparse, base64, fcntl, hashlib, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.environ.get("STICKER_HOME", os.path.expanduser("~/.sticker-printer"))
PREVIEWS, LOG = os.path.join(HOME, "previews"), os.path.join(HOME, "printed.jsonl")
FAKE = os.environ.get("STICKER_FAKE") == "1"

PAIR = ("Ask the person to: 1) turn the printer on and close the Kodak app on their phone; 2) open System Settings > "
        "Bluetooth on this Mac; 3) press Connect next to the name starting 'Kodak Memo', NOT the one ending 'iphone'. "
        "Wait for them, then run find again.")
NEXT = {
    "paired": "Run: sticker status",
    "nearby": "The printer is on but not paired with this Mac. " + PAIR,
    "not_found": "No printer seen. " + PAIR + " If their printer is another model, read references/printer-notes.md.",
    "not_paired": PAIR,
    "cannot_search": "Ask them to turn Bluetooth on. If macOS asks to let this app use Bluetooth, they should allow it.",
    "off": "Ask them to turn the printer on, bring it close and close the Kodak app. Then run status again.",
    "busy": "Ask them to close the Kodak app, then turn the printer off and on. Then run status again.",
    "not_ready": "Pass on the message. When they've fixed it, run status again.",
    "done": "The printer says it finished, which isn't proof. Ask how the sticker came out. Don't print again by yourself.",
    "unconfirmed": "It may have printed. Ask them to look, and not to pull a stuck sticker. Don't print again by yourself.",
}


def say(**answer):
    answer.setdefault("next", NEXT.get(answer.get("result"), ""))
    print(json.dumps(answer, ensure_ascii=False, indent=1))
    sys.exit(0 if answer.get("result") in ("paired", "ready", "preview", "done") else 1)


def printer(*args):
    if FAKE:
        return {"find": dict(result="paired", printers=["Kodak Memo_TEST"]),
                "status": dict(result="ok", model="MS100", battery="100", state="ready"),
                "print": dict(result="done", message="Pretend printer: nothing was printed.")}[args[0]]
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "printer.py"), *args], capture_output=True, text=True, timeout=110)
        return json.loads(out.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, IndexError, ValueError):
        return dict(result="unconfirmed" if args[0] == "print" else "off", message="The printer didn't answer properly.")


def preview(a):
    import render
    from PIL import Image
    if sum(bool(x) for x in (a.words or a.small or a.emoji, a.design, a.photo, a.json)) != 1:
        say(result="error", message="Give exactly one of: --words (or --emoji), --design, --photo or --json.")
    path = os.path.expanduser(a.design or a.photo or "")
    if path and not os.path.isfile(path):
        say(result="error", message="There is no file at " + path)
    try:
        if a.design and Image.open(path, formats=render.PICTURES).size == (render.W, render.H):
            if a.caption:
                say(result="error", message="A 544 x 816 design is used exactly as it is, so --caption can't be added.",
                    next="Draw the words into the design, or leave out --caption.")
            src = Image.open(path, formats=render.PICTURES).convert("RGBA")
            flat = Image.new("RGB", src.size, "white")
            flat.paste(src, mask=src.getchannel("A"))
            image = flat.convert("L").point(lambda v: 255 if v > 140 else 0).convert("1")
        elif path:
            image = render.render(dict(template="photo", image=base64.b64encode(open(path, "rb").read()).decode(),
                                       caption=a.caption, brightness=a.brightness, art=bool(a.design), style=a.style))
        elif a.json:
            image = render.render(json.loads(a.json))
        else:
            image = render.render(dict(template="text", title=a.words, message=a.small, emoji=a.emoji, style=a.style,
                                       dark=a.dark, frame=not a.no_border))
    except (render.StickerError, ValueError, TypeError, AttributeError, OSError) as e:
        say(result="error", message=str(e) or "That couldn't be drawn.", next="Fix it and preview again.")
    dots = render.to_dots(image)
    pid = hashlib.sha256(dots).hexdigest()[:10]
    os.makedirs(PREVIEWS, exist_ok=True)
    png = os.path.join(PREVIEWS, pid + ".png")
    open(png, "wb").write(render.to_png(image))
    open(os.path.join(PREVIEWS, pid + ".bin"), "wb").write(dots)
    ink = image.convert("L").point(lambda v: 255 - v)
    box, black, notes = ink.getbbox(), ink.histogram()[255] / (render.W * render.H), []
    if not box:
        notes.append("The sticker is blank.")
    elif not a.photo and '"photo"' not in (a.json or ""):
        if box[0] < 30 or box[1] < 30 or box[2] > render.W - 30:
            notes.append("Something is closer than 2.5 mm to the top or sides and may be cut off.")
        if box[3] > render.H - 60:
            notes.append("Something is closer than 5 mm to the bottom edge. Move it up.")
    if black > 0.6:
        notes.append("Mostly black. Large black areas can show faint lines.")
    say(result="preview", id=pid, file=png, size="46 x 69 mm, 544 x 816 dots", warnings=notes,
        next="Look at the file yourself, fix any problem, then show it to the person (on a Mac: open '%s'). Print only "
        "after they say yes to this exact picture: sticker print %s --approved" % (png, pid))


def print_it(a):
    path = os.path.join(PREVIEWS, os.path.basename(a.id) + ".bin")
    if not os.path.isfile(path):
        say(result="error", message="No preview with that id.", next="Make a preview first.")
    if not a.approved:
        say(result="needs_approval", message="Nothing was printed.",
            next="Show them the preview. If they say yes, run this again with --approved.")
    os.makedirs(HOME, exist_ok=True)
    with open(os.path.join(HOME, "lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            say(result="busy", message="Another sticker is printing.", next="Wait for it to finish.")
        sent = [json.loads(l) for l in open(LOG)] if os.path.exists(LOG) else []
        if any(s["id"] == a.id and s["result"] in ("done", "unconfirmed") for s in sent) and not a.another_copy:
            say(result="already_sent", message="This sticker was already sent. Nothing was printed.",
                next="Ask what came out. Use --another-copy only if they ask for another one.")
        answer = printer("print", path)
        with open(LOG, "a") as log:
            log.write(json.dumps(dict(id=a.id, result=answer["result"], at=time.strftime("%Y-%m-%d %H:%M:%S"))) + "\n")
    say(**answer)


def main():
    p = argparse.ArgumentParser(prog="sticker", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    c = p.add_subparsers(dest="do", required=True)
    c.add_parser("find", help="find the printer over Bluetooth (no sticker used)")
    c.add_parser("status", help="is it on, ready, with paper? (no sticker used)")
    v = c.add_parser("preview", help="draw a sticker as a picture (no sticker used)")
    v.add_argument("--words", default="", help="big words")
    v.add_argument("--small", default="", help="small words underneath")
    v.add_argument("--emoji", default="", help="one emoji, drawn large")
    v.add_argument("--style", choices=["bold", "serif", "typewriter", "hand"], default="bold")
    v.add_argument("--dark", action="store_true", help="white on black")
    v.add_argument("--no-border", action="store_true")
    v.add_argument("--design", help="your own black-on-white picture; 544 x 816 is used exactly as it is")
    v.add_argument("--photo", help="a photo, turned into dots")
    v.add_argument("--caption", default="", help="words under a photo or design")
    v.add_argument("--brightness", type=float, default=0, help="photos only, -50 darker to 50 lighter")
    v.add_argument("--json", help='checklist: {"template":"checklist","title":"..","items":[{"text":"..","done":true}],"footer":".."}')
    r = c.add_parser("print", help="print ONE previewed sticker (uses a sticker)")
    r.add_argument("id")
    r.add_argument("--approved", action="store_true", help="the person said yes to this exact preview")
    r.add_argument("--another-copy", action="store_true", help="the person asked for one more")
    a = p.parse_args()
    if a.do == "find":
        say(**printer("find"))
    if a.do == "status":
        s = printer("status")
        if s.get("result") == "ok":
            good = s["state"] == "ready"
            say(result="ready" if good else "not_ready", model=s["model"], battery=s["battery"], state=s["state"],
                next="Design the sticker." if good else "Ask them to check the roll and that the lid is shut." if s["state"] == "nopaper" else "Wait a moment and check again.")
        say(**s)
    preview(a) if a.do == "preview" else print_it(a)


if __name__ == "__main__":
    main()
