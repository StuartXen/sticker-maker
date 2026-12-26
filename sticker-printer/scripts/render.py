"""Draws stickers: 46 x 69 mm at 300 dpi, black and white. What you preview is exactly what prints."""
import base64, io, os, re
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, ImageFilter

W, H, MM = 544, 816, 11.81
SIDE, BOTTOM, CORNER = round(3 * MM), round(6 * MM), round(2.5 * MM)
Image.MAX_IMAGE_PIXELS = 30_000_000  # Pillow refuses anything over twice this
PICTURES = ["JPEG", "PNG", "WEBP"]  # open nothing else: rarer formats are where most Pillow security bugs are
SUP, SYS = "/System/Library/Fonts/Supplemental/", "/System/Library/Fonts/"
FONTS = {  # style: (heading, body)
    "bold": ((SUP + "Arial Black.ttf", 0), (SUP + "Arial Bold.ttf", 0)),
    "serif": ((SUP + "Georgia Bold.ttf", 0), (SUP + "Georgia Italic.ttf", 0)),
    "typewriter": ((SUP + "AmericanTypewriter.ttc", 2), (SUP + "AmericanTypewriter.ttc", 0)),
    "hand": ((SYS + "Noteworthy.ttc", 1), (SYS + "Noteworthy.ttc", 1)),
}
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55][\uFE0F\U0001F3FB-\U0001F3FF]?")


class StickerError(ValueError):
    pass


def font(style, body, size):
    path, index = FONTS.get(style, FONTS["bold"])[1 if body else 0]
    if not os.path.exists(path):
        path, index = SUP + "Arial Bold.ttf", 0
    return ImageFont.truetype(path, size, index=index)


def clean(value, limit):
    text = EMOJI.sub("", str(value or "")).replace("\u200d", "").replace("\ufe0f", "")
    return re.sub(r"[ \t]+", " ", text).strip()[:limit]


def wrap(text, f, width):
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            trial = (line + " " + word).strip()
            if f.getlength(trial) <= width or not line:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fit(text, style, body, width, height, biggest, smallest=20):
    """The largest size at which the text fits the box."""
    size = biggest
    while True:
        f = font(style, body, size)
        lines, step = wrap(text, f, width), round(size * 1.16)
        if (max(f.getlength(l) for l in lines) <= width and step * len(lines) <= height) or size <= smallest:
            break
        size -= 2
    if max(f.getlength(l) for l in lines) > width or step * len(lines) > height:
        raise StickerError("That's too much text for one sticker. Try fewer words.")
    return f, lines, step


def draw_lines(d, block, top, fill, cx=W // 2):
    f, lines, step = block
    for n, line in enumerate(lines):
        d.text((cx, top + step * n + step / 2), line, font=f, fill=fill, anchor="mm")
    return top + step * len(lines)


def emoji_picture(char, size):
    f = ImageFont.truetype(SYS + "Apple Color Emoji.ttc", 160)
    tile = Image.new("RGBA", (220, 220), (255, 255, 255, 0))
    ImageDraw.Draw(tile).text((20, 20), char, font=f, embedded_color=True)
    box = tile.getchannel("A").getbbox()
    if not box:
        return None
    tile = ImageOps.contain(tile.crop(box), (size, size), Image.LANCZOS)
    flat = Image.new("RGB", tile.size, "white")
    flat.paste(tile, mask=tile.getchannel("A"))
    return ImageOps.autocontrast(flat.convert("L")).convert("1").convert("L"), tile.getchannel("A").point(
        lambda v: 255 if v > 90 else 0)


def text_sticker(o):
    raw = str(o.get("title") or "") + str(o.get("message") or "")
    title, message = clean(o.get("title"), 120), clean(o.get("message"), 240)
    found = EMOJI.search(str(o.get("emoji") or "")) or EMOJI.search(raw)
    if not (title or message or found):
        raise StickerError("Write something for the sticker first.")
    style, dark = o.get("style", "bold"), bool(o.get("dark"))
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    panel = [SIDE, SIDE, W - 1 - SIDE, H - 1 - BOTTOM]
    if dark:
        d.rounded_rectangle(panel, radius=CORNER, fill=0)
        if o.get("frame", True):
            d.rounded_rectangle([panel[0] + 13, panel[1] + 13, panel[2] - 13, panel[3] - 13], radius=CORNER - 10, outline=255, width=5)
    elif o.get("frame", True):
        d.rounded_rectangle(panel, radius=CORNER, outline=0, width=6)
    ink, width = (255 if dark else 0), W - 2 * SIDE - 60
    top, bottom, gap = SIDE + 34, H - BOTTOM - 34, 26
    picture = emoji_picture(found.group(0)[0], 230 if (title or message) else 400) if found else None
    room = bottom - top - (picture[0].height + gap if picture else 0)
    blocks = []
    if title:
        blocks.append(fit(title, style, False, width, room * (0.6 if message else 1) - (gap if message else 0), 150))
    if message:
        left = room - (blocks[0][2] * len(blocks[0][1]) + gap if blocks else 0)
        blocks.append(fit(message, style, True, width, left, 62))
    total = sum(b[2] * len(b[1]) for b in blocks) + gap * (len(blocks) + bool(picture) - 1)
    y = top + (bottom - top - total - (picture[0].height if picture else 0)) / 2
    if picture:
        im.paste(picture[0], (round((W - picture[0].width) / 2), round(y)), picture[1])
        y += picture[0].height + gap
    for b in blocks:
        y = draw_lines(d, b, y, ink) + gap
    return im


def checklist_sticker(o):
    title, footer = clean(o.get("title"), 60) or "To do", clean(o.get("footer"), 60)
    items = [(clean(i.get("text") if isinstance(i, dict) else i, 60), bool(isinstance(i, dict) and i.get("done")))
             for i in (o.get("items") or [])[:6]]
    items = [i for i in items if i[0]]
    if not items:
        raise StickerError("Add at least one thing to the list.")
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    right, end = W - 1 - SIDE, H - 1 - BOTTOM
    d.rounded_rectangle([SIDE, SIDE, right, end], radius=CORNER, outline=0, width=6)
    head = 170
    d.rounded_rectangle([SIDE, SIDE, right, SIDE + head], radius=CORNER, fill=0)
    d.rectangle([SIDE, SIDE + CORNER, right, SIDE + head], fill=0)
    block = fit(title, "bold", False, W - 2 * SIDE - 50, head - 30, 84)
    draw_lines(d, block, SIDE + (head - block[2] * len(block[1])) / 2, 255)
    top, bottom = SIDE + head + 22, end - (92 if footer else 20)
    row, box = min(100, (bottom - top) / len(items)), 44
    y = top + ((bottom - top) - row * len(items)) / 2
    for text, done in items:
        mid, x = y + row / 2, SIDE + 30
        d.rectangle([x, mid - box / 2, x + box, mid + box / 2], outline=0, width=6)
        if done:
            d.line([(x + 9, mid - 1), (x + 19, mid + 12), (x + 49, mid - 30)], fill=0, width=10, joint="curve")
        f, lines, step = fit(text, "bold", True, right - 18 - (x + 66), row - 4, 40, 18)
        for n, line in enumerate(lines):
            d.text((x + 66, mid + step * (n - (len(lines) - 1) / 2)), line, font=f, fill=0, anchor="lm")
        y += row
    if footer:
        draw_lines(d, fit(footer, "serif", True, W - 2 * SIDE - 50, 70, 46), end - 88, 0)
    return im


def photo_sticker(o):
    data = str(o.get("image") or "")
    try:
        source = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[-1], validate=False)), formats=PICTURES)
        source = ImageOps.exif_transpose(source).convert("RGBA")
    except Exception:
        raise StickerError("Choose a photo first (JPEG or PNG).")
    flat = Image.new("RGB", source.size, "white")
    flat.paste(source, mask=source.getchannel("A"))
    grey, caption = flat.convert("L"), clean(o.get("caption"), 80)
    im = Image.new("L", (W, H), 255)
    if o.get("art"):  # drawings and finished designs: keep all of it, crisp edges
        art = ImageOps.contain(grey, (W - 2 * SIDE, H - SIDE - BOTTOM - (110 if caption else 0)), Image.LANCZOS)
        im.paste(art.point(lambda v: 255 if v > 140 else 0), ((W - art.width) // 2, SIDE))
        height = H - BOTTOM - 100
    else:
        height = H - 178 if caption else H
        grey = ImageOps.autocontrast(ImageOps.fit(grey, (W, height), Image.LANCZOS), cutoff=1)
        light = max(-50, min(50, float(o.get("brightness") or 0)))
        grey = ImageEnhance.Contrast(grey.filter(ImageFilter.UnsharpMask(2, 120, 2))).enhance(1.05)
        gamma = 0.7 * (2 ** (-light / 50))  # heat spreads the dots, so print lighter than the screen
        im.paste(grey.point([round(255 * (v / 255) ** gamma) for v in range(256)]).convert("1").convert("L"), (0, 0))
    if caption:
        block = fit(caption, o.get("style", "bold"), False, W - 2 * SIDE - 10, 92, 72)
        draw_lines(ImageDraw.Draw(im), block, height + 8 + (92 - block[2] * len(block[1])) / 2, 0)
    return im


def render(options):
    makers = {"text": text_sticker, "checklist": checklist_sticker, "photo": photo_sticker}
    if not isinstance(options, dict) or options.get("template") not in makers:
        raise StickerError("Choose a template: text, checklist or photo.")
    return makers[options["template"]](options).point(lambda v: 255 if v > 140 else 0).convert("1")


def to_png(image):
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def to_dots(image):
    return bytes(255 - v for v in image.tobytes())
