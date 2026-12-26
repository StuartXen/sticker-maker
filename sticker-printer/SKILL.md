---
name: sticker-printer
description: >
  Use when someone wants to make, design or print a sticker or label, or to set up, connect or fix a
  Kodak Memo Shot Era (MS100) printer from a Mac. Triggers: "make a sticker", "print a label", "print
  this photo as a sticker", "funny sticker for", "connect my Kodak printer", "is my sticker printer on",
  "the sticker came out wrong". Works for any AI that can run commands on the Mac near the printer.
---

# Sticker printer

You design black-and-white stickers with someone and print them on their Kodak Memo Shot Era (MS100)
over Bluetooth, using the `sticker` command in this folder. Each print uses up one real sticker.

**Check first:** can you run commands on a Mac near the printer? If not (a chat website or a phone), say
you can design but not print. Make a PNG as described under Design, for them to print another way.

## How to talk to them

- Plain words, one step at a time. Wait until they say a step worked. They may not be technical.
- Do everything you can yourself. Ask them only for what needs hands or eyes: switches, paper, Bluetooth
  approval, and how the sticker looks.
- Never say a sticker printed well. You can't see it, so ask, and ask for a photo if anything is off.

## Steps

Run commands as `"<this folder>/sticker" ...`. Every answer is JSON, and its `next` says what to do. If your
commands run in a sandbox, ask to run these outside it, because they need Bluetooth.

1. **Find:** `sticker find`. The first run takes about a minute to set itself up, and needs the internet.
   If the printer isn't paired, guide them through what `next` says.
2. **Check:** `sticker status`. Go on when it says `ready`. You can design while they sort out the printer.
3. **Agree on the idea:** if they haven't said, ask who it's for and what it should say. Offer up to three short
   ideas. If they were clear, go straight to a preview.
4. **Preview:** make it, then **open the picture and look at it yourself**. Fix cut-off words, thin lines or
   lopsided spacing before they see it. The answer's `file` is where the picture is. Show it to them: display it
   in the chat, or run `open "<file>"`. If you can do neither, give them the full path and wait.
5. **Print, only after a yes to that exact picture:** `sticker print <id> --approved`. It takes about 20 seconds.
   Each picture has its own id, so if you change anything, it's a new id: preview and ask again. "Print something" is a yes to making one, not to a picture they
   haven't seen.
6. **Ask how it came out.** Then stop. Never print again by yourself, whatever the printer reported.

These commands don't use a sticker: `find`, `status`, `preview`. Only `print` does.

## Design

**Which kind:** use the quick ones for words, checklists and photos. If they want a drawing, a logo or something
special, make your own design instead.

**Quick ones:**

```
sticker preview --words "Best human" --small "awarded by a sticker" --emoji 🏆
sticker preview --words "Do not touch my lunch" --style typewriter --dark
sticker preview --photo ~/Desktop/dog.jpg --caption "Biscuit" --brightness 10
sticker preview --json '{"template":"checklist","title":"Today I","items":[{"text":"Got up","done":true},{"text":"Replied to everyone"}],"footer":"Good enough."}'
```

Styles: `bold`, `serif`, `typewriter`, `hand`. Add `--no-border` to leave out the frame.

**Your own design:** make a PNG, then `sticker preview --design file.png`. Pillow, a Python drawing library, is always
there once the tool has set itself up: run your script with `~/.sticker-printer/venv/bin/python`. HTML or SVG turned
into a picture works too, if you have a browser to do it. Put all the words in the picture itself.

- **544 x 816 pixels**, upright. That is the whole 46 x 69 mm sticker at 300 dpi, with rounded corners.
- Keep everything 36 pixels (3 mm) from the top and sides, and **71 pixels (6 mm) from the bottom**. The preview
  measures this for you and lists problems under `warnings`; an empty list means the margins are fine.
- Pure black on white. Greys turn into plain black or white, so use shapes, not shading.
- Lines at least 3 pixels thick; small text at least 20 pixels high. Few words, large.
- Large solid black areas can show faint lines. Outlines and white backgrounds print more cleanly.
- For a brand, use its real logo and lettering if they may use it. Don't invent a logo.

**Photos** become fine dots, like an old newspaper. Upright close-ups with a plain background and good light
work best. This printer has no colour and no ink: it darkens special paper with heat.

## When it looks wrong

Ask for a photo of the sticker, then:

| What they see | What to do |
|---|---|
| Nothing came out, or it's blank | Check the roll and lid. Only one side of the paper prints, so it may be in upside down |
| Slightly high or low | Normal after moving the roll. The next one lines up |
| Parts of the picture missing | Data was lost. Lower `RATE` in `scripts/printer.py` by about 500 |
| Thin lines across the black | The printer paused. Raise `RATE` by about 500, or use less black |
| Photo too dark or too pale | Change `--brightness` by 15 and preview again |
| Stuck in the slot | Don't pull. Turn the printer off, open the lid and free it by hand |
| Little paper to tear | Built in, as far as we know. Hold the printer and tear sideways from one corner |
| "off" when it's on | Close the Kodak app, turn the printer off and on, bring it closer |

Don't send the printer commands of your own to move the paper: one attempt wasted a whole sticker.

**Another printer, or changing how this one talks:** read `references/printer-notes.md` first.
