# Sticker Maker

Ask your AI for a sticker, see it, say yes, and it prints on a **Kodak Memo Shot Era (MS100)**. Your Mac does the
printing over Bluetooth. No Kodak app, no ink, no account.

## Why I made this

I got this printer for Christmas. The Kodak app is pretty basic, and I wanted to print custom stickers directly from
another app I'm building. So I made this to talk to the printer directly, and I'm sharing this version so anyone can use
it.

I made this for my own printer and I'm sharing it as it is. Ideas and fixes are welcome, but I may be slow to reply.

## Start here: ask your AI

You need a Mac near the printer, and an AI that can run commands on it, such as Claude Code or Codex. Paste this:

```
Install the sticker printer skill from https://github.com/StuartXen/sticker-maker, read sticker-printer/SKILL.md, then help me connect my printer and make a sticker. Show me a preview and ask before you print.
```

It finds the printer, guides you through pairing, designs with you, shows a preview and prints one copy after you say yes.

**To install it yourself:**

```
git clone https://github.com/StuartXen/sticker-maker.git ~/sticker-maker
mkdir -p ~/.claude/skills && ln -s ~/sticker-maker/sticker-printer ~/.claude/skills/sticker-printer
```

That is Claude Code's skills folder. Other tools that support skills have their own; link it there in the same way. For
any other AI on your Mac, say: `Read ~/sticker-maker/sticker-printer/SKILL.md and follow it.`

**ChatGPT, Claude or Gemini in a browser or on a phone** can't reach your printer. They can design a sticker as an image,
which you then print with an AI on your Mac or with the website below.

## What has been tested

| | |
|---|---|
| One MS100, firmware V1.39, 46 x 69 mm stickers | Full-size stickers printed while we worked out the method |
| The AI skill | Finds the printer, checks it, previews and prints a real sticker |
| The optional website | Tested with a pretend printer only |
| Claude | Followed the instructions correctly |
| Other companies' AIs, other Macs, first-time pairing guide | Not tested yet |

If you try it, please [open an issue](https://github.com/StuartXen/sticker-maker/issues) and say what happened, good or bad.

## Optional: the website

A page for making stickers by hand, on your Mac or on a phone on the same Wi-Fi.

You need a Mac with Python 3 (macOS offers to install it if it's missing).

1. Turn the printer on. In System Settings > Bluetooth, connect **Kodak Memo_XXXX**, not the one
   ending in "iphone". Close the Kodak app on your phone, because the printer accepts one device at a time.
2. Double-click `start.command`. If macOS blocks it, right-click it and choose Open.
3. Your browser opens. Press **Check printer**, which doesn't use a sticker.

Keep the window open while you use it. To try it without printing, run `./start.command --fake`.

**On a phone:** join the same Wi-Fi and scan the code on the page. The first time, macOS may ask
whether to allow incoming connections. Allow it.

## Use it with an AI

**An AI that runs on this Mac, such as Claude Code:** press **Copy prompt** on the page and paste it.

**The Claude app on this Mac:** in Settings > Developer > Edit Config, add this with your own folder
path, then restart Claude. Sticker Maker must be running.

```json
{"mcpServers": {"sticker-maker": {
  "command": "/FULL/PATH/sticker-maker/venv/bin/python",
  "args": ["/FULL/PATH/sticker-maker/claude_connector.py"]}}}
```

**ChatGPT, or any AI in a browser or on a phone:** it can't reach your Mac, so it can't print. The page has a
prompt that asks it to design the sticker as an image. Save that image, then press **Add the image**.

## Other printers

Only the MS100 works today. For the Kodak Label Era M50, use
[M50 Label Bench](https://github.com/richard-britton/m50-label-bench). To add another model, the page has a
prompt for your AI. The parts to change are the Bluetooth name, commands, size and speed in `printer.py`,
and the size and margins at the top of `render.py`. Test with status requests first: they use no stickers.

## When something goes wrong

- **Printer not found:** turn it off and on, close the Kodak app, then press Check printer.
- **It printed, but the sticker is stuck:** don't pull it. Use the printer's own controls or open the lid.
- **No paper:** the printed side of the roll matters, and the lid must click shut.
- **Lines or missing rows:** adjust `RATE` in `printer.py`. Too fast loses rows; too slow leaves lines.
- **Tearing space:** the gap after a sticker is set by the printer. We haven't found a way to change it.

## Safety

- The page needs a private key, which is part of the link. Anyone with the link can print, so don't
  post it. To change it, delete `data/key.txt` and restart.
- The link isn't encrypted, so use it on Wi-Fi you trust.
- Every print needs a preview first, and nothing is ever reprinted automatically.
- Photos stay on your Mac and are kept in memory only while it's running. If you use an AI, whatever
  you share with it goes to that AI.

## Credits

The printer's commands were first worked out and documented for the Kodak Label Era M50 by
[M50 Label Bench](https://github.com/richard-britton/m50-label-bench) (MIT). This project's code is
separate, but it wouldn't exist without that work. Built with help from Claude.

Unofficial. Not affiliated with or endorsed by Kodak or Prinics.
