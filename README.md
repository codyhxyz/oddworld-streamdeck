# Oddworld Soundboard (Stream Deck XL)

Abe and Munch lines, farts, combat, level cues — 17 pages, 330 keys. Pulled from **your** copy of *Oddworld: Munch's Oddysee*. Nothing from the game is in this repo.

## You need

- Mac
- [Oddworld: Munch's Oddysee](https://oddworld.com) installed
- Elgato Stream Deck XL (9×4)
- `ffmpeg` (`brew install ffmpeg`)

## Install

```bash
git clone https://github.com/codyhxyz/oddworld-streamdeck
cd oddworld-streamdeck
brew install ffmpeg   # if needed
./install.sh
```

It finds the game, finds the deck, converts the lines, builds the profile, quits Stream Deck, drops it in, relaunches. One or two minutes.

Then pick **Oddworld Soundboard** on the deck.

Soundtrack album rips are not in the game, so those keys stay empty. Everything Abe, Munch, Mudokon, and the in-game stems actually shipped with is there.

Game somewhere weird?

```bash
ODDWORLD="/path/to/Oddworld Munch's Oddysee.app/Contents/Resources" ./install.sh
```

Build without touching the deck: `./install.sh --no-install`
