"""Talks to a Kodak Memo Shot Era (MS100) from a Mac over Bluetooth Classic.

  python printer.py find
  python printer.py status
  python printer.py print sticker.bin      (544 x 816 dots, 1 bit per dot, 1 = black)

The last line of output is always one JSON object. The commands were first documented for the
Kodak Label Era M50 by richard-britton/m50-label-bench (MIT); see README.md for credits.
"""
import ctypes, json, signal, sys, time

BYTES_PER_ROW, ROWS = 68, 816          # 46 x 69 mm at 300 dpi
RATE, STEP = 5500, 272                 # bytes/s: much faster loses rows, much slower leaves lines
START, END, FEED = bytes.fromhex("10fff102"), bytes.fromhex("10fff145"), b"\x1d\x0c"
STATUS = bytes.fromhex("10ff70")


def finish(**result):
    print(json.dumps(result), flush=True)
    sys.exit(0)


def build_job(bits):
    if len(bits) != BYTES_PER_ROW * ROWS:
        finish(result="failed", message="The sticker is the wrong size.")
    head = b"\x1dv0\0" + bytes([BYTES_PER_ROW & 255, BYTES_PER_ROW >> 8, ROWS & 255, ROWS >> 8])
    return bytes(12) + START + head + bits + FEED + END


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    job = build_job(open(sys.argv[2], "rb").read()) if mode == "print" else None

    import objc
    from Foundation import NSDate, NSObject, NSRunLoop
    import IOBluetooth

    # PyObjC does not ship these signatures
    objc.registerMetaDataForSelector(b"IOBluetoothDevice", b"openRFCOMMChannelSync:withChannelID:delegate:",
        {"arguments": {2: {"type": b"^@", "type_modifier": b"o"}}})
    objc.registerMetaDataForSelector(b"IOBluetoothRFCOMMChannel", b"writeSync:length:",
        {"arguments": {2: {"type": b"^v", "type_modifier": b"n", "c_array_length_in_arg": 3}}})

    received, state = bytearray(), {"closed": False, "sending": False}

    class Delegate(NSObject):
        @objc.typedSelector(b"v@:@^vQ")
        def rfcommChannelData_data_length_(self, channel, data, length):
            try:
                raw = data if isinstance(data, (bytes, bytearray, memoryview)) else ctypes.string_at(
                    data if isinstance(data, int) else data.pointerAsInteger, length)
                received.extend(bytes(raw[:length]))
            except Exception as e:
                print("receive error", e, file=sys.stderr)

        def rfcommChannelClosed_(self, channel):
            state["closed"] = True

    def spin(seconds, until=lambda: False):
        end = time.time() + seconds
        while time.time() < end and not until() and not state["closed"]:
            NSRunLoop.currentRunLoop().runUntilDate_(
                NSDate.dateWithTimeIntervalSinceNow_(max(0.001, min(0.05, end - time.time()))))

    def too_long(*_):
        if state["sending"]:
            finish(result="unconfirmed", message="The printer stopped responding part-way. Check what came out.")
        finish(result="off", message="The printer didn't answer. Turn it on, close the Kodak app, and try again.")

    signal.signal(signal.SIGALRM, too_long)
    signal.alarm(50)

    def is_ours(d):
        return (d.name() or "").startswith("Kodak Memo") and not d.name().endswith("_iphone")

    devices = [d for d in (IOBluetooth.IOBluetoothDevice.pairedDevices() or []) if is_ours(d)]
    if mode == "find":
        if devices:
            finish(result="paired", printers=[d.name() for d in devices])
        inquiry = IOBluetooth.IOBluetoothDeviceInquiry.inquiryWithDelegate_(None)
        inquiry.setInquiryLength_(10)
        inquiry.setUpdateNewDeviceNames_(True)
        if inquiry.start() != 0:
            finish(result="cannot_search", message="Bluetooth search didn't start. Check Bluetooth is on and this app may use it.")
        spin(16)
        near = [d.name() for d in (inquiry.foundDevices() or []) if is_ours(d)]
        inquiry.stop()
        finish(result="nearby" if near else "not_found", printers=near)
    if not devices:
        finish(result="not_paired", message="No Kodak Memo printer is paired with this Mac. "
               "Pair it in System Settings, Bluetooth.")
    device, delegate, channel = devices[0], Delegate.alloc().init(), None

    # The Mac's own serial port goes silent after its first use, so reset the link and open channel 1 directly.
    for _ in range(3):
        device.closeConnection()
        spin(2, lambda: not device.isConnected())
        time.sleep(1.2)
        if device.openConnection() != 0:
            finish(result="off", message="The printer is off, asleep or too far away. Turn it on and try again.")
        state["closed"] = False
        code, opened = device.openRFCOMMChannelSync_withChannelID_delegate_(None, 1, delegate)
        if code == 0:
            channel = opened
            break
    if channel is None:
        finish(result="busy", message="The printer is busy. Close the Kodak app on your phone and try again.")

    def ask_status():
        received.clear()
        channel.writeSync_length_(STATUS, len(STATUS))
        spin(3, lambda: received.count(b"|") >= 9)
        parts = bytes(received).decode("ascii", "ignore").split("|")
        return parts if len(parts) >= 8 else None

    outcome = None
    try:
        spin(0.8)
        info = ask_status() or ask_status()
        if not info:
            outcome = dict(result="busy", message="The printer connected but didn't answer. Turn it off and on.")
        elif mode == "status":
            outcome = dict(result="ok", model=info[0], battery=info[6], state=info[7])
        elif info[7] != "ready":
            outcome = dict(result="not_ready", state=info[7], message={
                "nopaper": "The printer says it has no paper. Check the roll and the lid.",
                "printing": "The printer is still busy with another sticker.",
            }.get(info[7], "The printer says: " + info[7]))
        else:
            signal.alarm(40)
            received.clear()
            state["sending"] = True
            began, ok = time.time(), True
            for i in range(0, len(job), STEP):
                piece = job[i:i + STEP]
                if state["closed"] or channel.writeSync_length_(piece, len(piece)) != 0:
                    ok = False
                    break
                spin(max(0, began + (i + STEP) / RATE - time.time()))
            if ok:
                spin(8, lambda: b"\xaa" in received)
            # 0xaa means the job ended. Without it the sticker may not have rolled out. Never resend here.
            outcome = (dict(result="done", message="Sent. The printer says it has finished.")
                       if ok and b"\xaa" in received else
                       dict(result="unconfirmed", message="Sent, but the printer didn't confirm it finished. "
                            "Check the sticker before pulling it."))
    finally:
        channel.closeChannel()
        state["closed"] = False
        spin(0.3)
    finish(**outcome)


if __name__ == "__main__":
    main()
