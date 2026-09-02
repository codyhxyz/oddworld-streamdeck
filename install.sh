#!/bin/bash
# One command. Own Munch's Oddysee, have a Stream Deck XL, run this.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
NAME="Oddworld Soundboard"
SOUNDS="$HOME/Library/Application Support/OddworldSoundboard/sounds"
BUILD="$HERE/build"
PROFILES="$HOME/Library/Application Support/com.elgato.StreamDeck/ProfilesV3"
PROC="[E]lgato Stream Deck.app/Contents/MacOS/Stream Deck"
NO_INSTALL=0
[ "${1:-}" = "--no-install" ] && NO_INSTALL=1

need() { command -v "$1" >/dev/null || { echo "need $1 — try: brew install ffmpeg"; exit 1; }; }
need python3
need ffmpeg

find_game() {
  if [ -n "${ODDWORLD:-}" ] && [ -d "$ODDWORLD/oddio/ogg" ]; then echo "$ODDWORLD"; return; fi
  local p app
  for p in \
    "/Applications/Oddworld Munch's Oddysee.app/Contents/Resources" \
    "$HOME/Applications/Oddworld Munch's Oddysee.app/Contents/Resources"
  do
    [ -d "$p/oddio/ogg" ] && echo "$p" && return
  done
  app=$(mdfind 'kMDItemCFBundleIdentifier == "com.oddworld.MunchOSX"' 2>/dev/null | head -1 || true)
  if [ -n "$app" ] && [ -d "$app/Contents/Resources/oddio/ogg" ]; then
    echo "$app/Contents/Resources"; return
  fi
  return 1
}

GAME="$(find_game)" || { echo "Can't find Oddworld: Munch's Oddysee. Install it, or: ODDWORLD=/path/to/Contents/Resources $0"; exit 1; }
echo "game: $GAME"

MODEL="" UUID=""
if [ -d "$PROFILES" ]; then
  for d in "$PROFILES"/*.sdProfile; do
    [ -d "$d" ] || continue
    m=$(plutil -extract Device.Model raw "$d/manifest.json" 2>/dev/null || true)
    [ "$m" = "AI Stream Deck" ] && continue
    [ -z "$m" ] && continue
    MODEL="$m"
    UUID=$(plutil -extract Device.UUID raw "$d/manifest.json" 2>/dev/null || true)
    [ "$m" = "20GBX9901" ] && break
  done
fi
[ -n "$MODEL" ] || { echo "No Stream Deck profile on disk yet. Open Stream Deck once, then re-run."; exit 1; }
echo "deck: $MODEL $UUID"

rm -rf "$BUILD"
python3 "$HERE/build.py" --game "$GAME" --model "$MODEL" --uuid "$UUID" --sounds "$SOUNDS" --out "$BUILD"
BUNDLE=$(find "$BUILD" -maxdepth 1 -name '*.sdProfile' -type d | head -1)
[ -n "$BUNDLE" ] || { echo "build produced no profile"; exit 1; }

if [ "$NO_INSTALL" = 1 ]; then
  echo "built $BUNDLE (not installed)"
  exit 0
fi

echo "quitting Stream Deck..."
osascript -e 'tell application "Elgato Stream Deck" to quit' 2>/dev/null || true
for _ in $(seq 1 25); do
  sleep 1
  ps ax | grep -q "$PROC" || break
done
if ps ax | grep -q "$PROC"; then
  pkill -TERM -f "Elgato Stream Deck.app/Contents/MacOS/Stream Deck" || true
  for _ in $(seq 1 10); do sleep 1; ps ax | grep -q "$PROC" || break; done
fi
ps ax | grep -q "$PROC" && { echo "ABORT: Stream Deck still running"; exit 1; }

for d in "$PROFILES"/*.sdProfile; do
  [ -d "$d" ] || continue
  if [ "$(plutil -extract Name raw "$d/manifest.json" 2>/dev/null)" = "$NAME" ]; then
    rm -rf "$d"
    echo "removed existing $NAME"
  fi
done
mkdir -p "$PROFILES"
cp -R "$BUNDLE" "$PROFILES/"
echo "placed $(basename "$BUNDLE")"
open -a "Elgato Stream Deck"
echo "relaunching (give it ~20s)..."
for _ in $(seq 1 20); do sleep 1; done
if for d in "$PROFILES"/*.sdProfile; do plutil -extract Name raw "$d/manifest.json" 2>/dev/null; done | grep -qx "$NAME"; then
  echo "OK — switch the deck to '$NAME'. Soundtrack-rip keys are empty (not in the game)."
else
  echo "WARNING: '$NAME' not on disk after relaunch. Check ~/Library/Logs/ElgatoStreamDeck/StreamDeck.log"
  exit 1
fi
