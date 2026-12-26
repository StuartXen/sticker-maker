#!/bin/zsh
# Double-click to start Sticker Maker. The first run takes a minute to set itself up.
cd "${0:A:h}" || exit 1
if [ ! -x venv/bin/python ] || ! venv/bin/python -c "import PIL, segno, IOBluetooth" 2>/dev/null; then
  echo "Setting up (first time only)..."
  python3 -m venv venv && venv/bin/pip -q install -r requirements.txt || { echo "Set-up failed. Copy this window's text to your AI for help."; exit 1; }
fi
key() { cat data/key.txt 2>/dev/null; }
( for i in {1..20}; do sleep 0.5; [ -n "$(key)" ] && curl -s -o /dev/null "http://localhost:${STICKER_PORT:-8765}/" && { open "http://localhost:${STICKER_PORT:-8765}/?k=$(key)"; break; }; done ) &
exec caffeinate -i venv/bin/python server.py "$@"
