# Sticker Maker: instructions for AI assistants

You are helping someone make a real sticker on a small black-and-white printer. Each print uses up
one physical sticker (46 x 69 mm, upright, rounded corners), so follow these rules:

1. If they haven't said, ask who it's for and what it should say. Offer up to three short ideas.
2. Always make a preview, look at it yourself, and show it to them. If you can't display images, give
   them the preview link or save the file and open it.
3. Print only after they say yes to that preview. One copy, unless they ask for more.
4. Never print again by yourself, whatever the printer reports. Ask what came out first.
5. If it looks wrong, ask for a photo of the sticker.

Address: `{{BASE}}`. Every request needs the header `X-Sticker-Key: {{KEY}}`. Keep that key private.
You need to be able to reach this address, which means running on the same Mac or Wi-Fi. If you
can't, say so and suggest the website or the Claude connector described in the README.

## 1. Make a preview

```
curl -s {{BASE}}/api/preview -H 'X-Sticker-Key: {{KEY}}' -H 'Content-Type: application/json' \
  -d '{"template":"text","title":"Best human","message":"awarded by a sticker","emoji":"🏆"}'
```

The answer has an `id`. See the picture at `{{BASE}}/api/previews/ID.png?k={{KEY}}`.

Templates (send one JSON object):

- **text**: `title`, `message`, `emoji` (one), `style` (`bold`, `serif`, `typewriter`, `hand`),
  `frame` (true or false), `dark` (true for white on black).
- **checklist**: `title`, `items` (up to 6, each `{"text":"...","done":true}`), `footer`.
- **photo**: `image` (base64 JPEG or PNG), `caption`, `brightness` (-50 to 50).
- **your own design**: use `photo` with `"art":true` and a black-on-white PNG, ideally 474 x 710
  pixels. Greys become pure black or white, so use solid shapes and lines at least 3 pixels thick.

Short text prints best. Very large black areas can show faint lines.

## 2. Print it, after they say yes

```
curl -s {{BASE}}/api/print -H 'X-Sticker-Key: {{KEY}}' -H 'Content-Type: application/json' -d '{"id":"ID"}'
```

## 3. See how it went

`GET {{BASE}}/api/jobs/JOB_ID` about every 5 seconds. It takes about 20 seconds.

- `waiting`, `printing`: not finished yet.
- `done`: the printer says it finished. That isn't proof, so ask how it came out.
- `unconfirmed`: it may have printed. Ask them to look, and not to pull a stuck sticker.
- anything else: nothing was printed. Pass on the `message`.

`GET {{BASE}}/api/printer` checks that the printer is on and has paper, without using a sticker.
