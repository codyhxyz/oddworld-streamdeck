#!/usr/bin/env python3
"""Build the Oddworld Stream Deck profile from a local Munch's Oddysee install."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = [0, 1, 0, 80]
ICON_TGA = {
    "abe": "vb_abe.tga",
    "munch": "vb_munch.tga",
    "mudokon": "vb_greetone.tga",
    "fuzzle": "vb_health.tga",
    "slig": "vb_sneak.tga",
    "slog": "vb_sneak.tga",
    "glukkon": "vb_attack.tga",
    "bigbro": "vb_attack.tga",
    "intern": "vb_special.tga",
    "vyk": "vb_special.tga",
}


def sh(args: list[str]) -> None:
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}\n{r.stderr}")


def icon_tga(src: str) -> str:
    n = os.path.basename(src).lower()
    if "footstep" in n:
        return "vb_walk.tga"
    if any(w in n for w in ("fart", "burp")):
        return "vb_special.tga"
    if n.startswith(("ui_", "1a_", "ssr")) or "music" in n:
        return "vb_pause.tga"
    for prefix, tga in ICON_TGA.items():
        if n.startswith(prefix):
            return tga
    return "vb_gamespeak.tga"


def convert_one(src: str, dest: str) -> str | None:
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    try:
        sh(
            [
                "ffmpeg", "-v", "error", "-y", "-i", src,
                "-map", "0:a:0", "-map_metadata", "-1",
                "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", dest,
            ]
        )
        return dest
    except RuntimeError as e:
        print(f"skip audio: {os.path.basename(src)} ({e})", file=sys.stderr)
        return None


def make_icon(tga: str, dest: str) -> None:
    if os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    sh(["ffmpeg", "-v", "error", "-y", "-i", tga, "-vf", "scale=144:144", dest])


def action(path: str, img: str, play: list[int]) -> dict:
    at, fade_len, fade_type, vol = play
    return {
        "ActionID": str(uuid.uuid4()),
        "LinkedTitle": False,
        "Name": "Play Audio",
        "Plugin": {"Name": "Soundboard", "UUID": "com.elgato.streamdeck.soundboard", "Version": "1.0"},
        "Settings": {
            "actionType": at,
            "fadeLen": fade_len,
            "fadeType": fade_type,
            "outputType": "",
            "path": path,
            "volume": vol,
        },
        "State": 0,
        "States": [{
            "FontFamily": "", "FontSize": 12, "FontStyle": "", "FontUnderline": False,
            "Image": f"Images/{img}", "OutlineThickness": 2,
            "ShowTitle": False, "TitleAlignment": "bottom", "TitleColor": "#ffffff",
        }],
        "UUID": "com.elgato.streamdeck.soundboard.playaudio",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True, help="path to Contents/Resources of Munch's Oddysee")
    ap.add_argument("--model", required=True)
    ap.add_argument("--uuid", required=True)
    ap.add_argument("--sounds", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    layout = json.load(open(os.path.join(HERE, "layout.json")))
    ogg_root = os.path.join(args.game, "oddio", "ogg")
    sog = os.path.join(args.game, "sog")
    if not os.path.isdir(ogg_root):
        sys.exit(f"no oddio/ogg under {args.game}")
    shutil.rmtree(args.out, ignore_errors=True)
    os.makedirs(args.out)

    jobs = {}
    for page in layout["pages"]:
        for k in page["keys"]:
            src = os.path.join(args.game, k["src"])
            wav = os.path.join(args.sounds, os.path.splitext(os.path.basename(k["src"]))[0] + ".wav")
            jobs[wav] = src

    missing = [s for s in jobs.values() if not os.path.isfile(s)]
    if missing:
        print(f"{len(missing)} game files missing (skipped)")
    jobs = {w: s for w, s in jobs.items() if os.path.isfile(s)}

    print(f"converting {len(jobs)} clips → {args.sounds}")
    ok = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(convert_one, s, w): w for w, s in jobs.items()}
        done = 0
        for fut in as_completed(futs):
            wav = futs[fut]
            dest = fut.result()
            done += 1
            if dest:
                ok[wav] = dest
            if done % 40 == 0:
                print(f"  {done}/{len(jobs)}")
    print(f"  {len(ok)} wavs ready")

    tgas = {}
    for page in layout["pages"]:
        for k in page["keys"]:
            tgas[icon_tga(k["src"])] = True
    icon_dir = os.path.join(args.out, "_icons")
    icons = {}
    for tga_name in tgas:
        src = os.path.join(sog, tga_name)
        dest = os.path.join(icon_dir, tga_name.replace(".tga", ".png"))
        if os.path.isfile(src):
            make_icon(src, dest)
            icons[tga_name] = dest
        else:
            print(f"missing icon {tga_name}", file=sys.stderr)

    prof_id = str(uuid.uuid4()).upper()
    root = os.path.join(args.out, prof_id + ".sdProfile")
    os.makedirs(os.path.join(root, "Images"))
    page_ids = []
    n_keys = 0
    skipped = 0
    for page in layout["pages"]:
        pid = str(uuid.uuid4()).upper()
        page_ids.append(pid)
        imgs = os.path.join(root, "Profiles", pid, "Images")
        os.makedirs(imgs)
        actions = {}
        for k in page["keys"]:
            wav = os.path.join(args.sounds, os.path.splitext(os.path.basename(k["src"]))[0] + ".wav")
            if wav not in ok:
                skipped += 1
                continue
            tga_name = icon_tga(k["src"])
            img_name = uuid.uuid4().hex.upper()[:32] + ".png"
            icon = icons.get(tga_name)
            if icon:
                shutil.copy2(icon, os.path.join(imgs, img_name))
            col, row = k["c"], k["r"]
            actions[f"{col},{row}"] = action(ok[wav], img_name, k.get("a", DEFAULT))
            n_keys += 1
        json.dump(
            {"Controllers": [{"Actions": actions, "Type": "Keypad"}], "Icon": "", "Name": page["name"]},
            open(os.path.join(root, "Profiles", pid, "manifest.json"), "w"),
        )

    first = page_ids[0].lower()
    json.dump(
        {
            "Device": {"Model": args.model, "UUID": args.uuid},
            "Name": layout["name"],
            "Pages": {"Current": first, "Default": first, "Pages": [p.lower() for p in page_ids]},
            "Version": "3.0",
        },
        open(os.path.join(root, "manifest.json"), "w"),
    )
    shutil.rmtree(icon_dir, ignore_errors=True)
    print(f"profile: {root}")
    print(f"keys: {n_keys}  skipped: {skipped}  pages: {len(page_ids)}")
    if n_keys < 200:
        sys.exit("too few keys — game files missing?")
    print(prof_id + ".sdProfile")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
