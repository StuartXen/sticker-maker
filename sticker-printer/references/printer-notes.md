# How the printer talks, and adding another model

Worked out on one MS100 (firmware V1.39), December 2026. The commands were first documented for the Kodak Label
Era M50 by [M50 Label Bench](https://github.com/richard-britton/m50-label-bench) (MIT).

## Connection

- Bluetooth Classic, serial, RFCOMM channel 1. The name starts "Kodak Memo_". Channel 23 opens but never answers.
- One device at a time. An open Kodak app on a phone blocks the Mac.
- The Mac's own serial port (`/dev/cu.KodakMemo_...`) worked once and then went silent. `printer.py` instead closes
  the link, reconnects and opens channel 1 directly, which has been reliable.
- A second, Bluetooth Low Energy connection for iPhones is said to exist. We have not tested it.

## Commands (hex)

| Bytes | Meaning |
|---|---|
| `10 ff 70` | Status. Answer: model, name, 2 addresses, firmware, serial, battery, state, hardware, a number that rises while printing (probably temperature), split by `\|` |
| 12 zero bytes, `10 ff f1 02` | Start of job |
| `1d 76 30 00 44 00 30 03` + 55,488 bytes | Picture: 68 bytes per row, 816 rows, 1 bit per dot, 1 = black |
| `1d 0c` | Roll to the next sticker |
| `10 ff f1 45` | End of job |
| `aa` (from printer) | Job ended. Seen once when nothing had printed, so not proof |

States seen: `ready`, `printing`, `nopaper`.

## Speed

- About 60,000 bytes/s: rows go missing, the job never ends and the sticker sticks in the slot.
- 3,000 bytes/s: prints fully, with faint lines in solid black.
- 5,500 bytes/s: the current setting. Ends cleanly.

## Things that did not help the tear gap

Blank rows after `1d 0c`, and `1b 4a 1e`: no change. A separate blank job: pushed out a whole blank sticker.

## Adding another model

1. Search for existing work on that exact model first. For the M50, use M50 Label Bench itself.
2. Find its Bluetooth name and channel. Ask only for status until it answers.
3. Learn the sticker size and dots per mm. Change `is_ours`, `BYTES_PER_ROW`, `ROWS` and `RATE` in `printer.py`, and
   `W`, `H`, `MM` and the margins in `render.py`.
4. Tell the person each test uses a sticker, and ask before every one. Print a small numbered frame first and measure
   it from a photo. Begin slowly.
5. Write down what you saw, not what you expect, and say what is untested.
