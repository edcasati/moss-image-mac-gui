# moss-image-mac-gui

A simple browser interface for [moss-image-mac](https://github.com/abhishekaryan23/moss-image-mac),
which runs the MOSS-Image text-to-image model locally on Apple Silicon Macs. Also included: a
one-step updater that pulls the latest version of the original moss-image-mac project from its
author's GitHub, and double-click launchers with icons.

> **This project is 100% AI-written.** Every line of code, every script and this README were
> written by an AI (Anthropic's Claude). The repo owner did no programming: he described what he
> wanted, tried the results and asked for changes. Review the code yourself before relying on it.

This repo holds only the interface and helper scripts. It does not include or change
moss-image-mac, its runtime, or its models: install those first, following that project's README.

## What's here

| File | What it does |
|---|---|
| `moss_gui.py` | The interface. Python 3 standard library only, nothing to install. |
| `update_moss.sh` | Updates your installed copy of the original moss-image-mac project from its author's GitHub ([abhishekaryan23/moss-image-mac](https://github.com/abhishekaryan23/moss-image-mac)), including its renderer and model files. It does not update this interface. |
| `make_launchers.sh` | Makes two double-click launchers with icons: one starts the interface, one runs the updater. |

## Install

1. Install [moss-image-mac](https://github.com/abhishekaryan23/moss-image-mac) and check that
   `./generate.sh` works.
2. Get this repo: on its GitHub page click **Code → Download ZIP** and unzip it, or run
   `git clone https://github.com/edcasati/moss-image-mac-gui`.
3. In Finder, drag `moss_gui.py`, `update_moss.sh` and `make_launchers.sh` into your
   `moss-image-mac` folder (the one with `generate.sh` in it).

Use Finder to move them. macOS often blocks Terminal from reading the Downloads folder
("Operation not permitted") unless you allow it in System Settings → Privacy & Security →
Files and Folders.

## Run the interface

From the `moss-image-mac` folder in Terminal:

```
python3 moss_gui.py
```

Your browser opens at http://127.0.0.1:8765. To stop it, close the Terminal window or press
Ctrl-C. If an older copy is still running, the new one stops it automatically.

Optional: start moss-image-mac's backend first (`./start_server.sh`) so the model stays loaded
between images. Without it, every image reloads the model (about 15 seconds extra).

### Features

- Description box, width/height with size presets, and three quality levels
  (Draft 3 steps, Standard 4 steps, High 50 steps)
- Seed box (-1 = random). Every image's seed is recorded so you can make it again.
- Make several images in a row with one click
- Live progress over the image area: phase, step, elapsed, estimated total and remaining time.
  Estimates learn from your past runs. A Stop button cancels the image (or the whole set).
- Browse everything in `outputs/` with Previous/Next; zoom from Fit to 500% with drag-to-pan
- Delete moves the image to the macOS Trash, after a confirmation
- The prompt and settings are stored inside each PNG. **Reuse prompt**, **Reuse settings** and
  **Reuse seed** load them back from the image on screen.

### Privacy

Everything stays on your Mac. The interface listens only on 127.0.0.1, refuses requests from
other web pages, loads nothing from the internet, and keeps moss-image-mac's tools pointed at the
local backend. (moss-image-mac's own `setup.sh` downloads its models once, at install time.)

## Launchers with icons

`make_launchers.sh` makes two double-click launchers:

- **MOSS Image**: blue icon. Opens Terminal and starts the interface; your browser opens to it.
  Close that Terminal window (click Terminate) to stop it.
- **Update MOSS**: green icon. Runs `update_moss.sh`, which updates the original moss-image-mac
  project from its author's GitHub (not this interface). The window stays open so you can read the
  result; press any key to close it.

### Install the launchers

After copying the files into the `moss-image-mac` folder, run this once from that folder:

```
bash make_launchers.sh
```

It creates `MOSS Image.command` and `Update MOSS.command` in the `moss-image-mac` folder and
copies both to your Desktop.

- macOS may ask whether Terminal can access the Desktop. Click OK, or drag the launchers to the
  Desktop yourself.
- You can drag either launcher to the right side of the Dock (next to the Trash) for one click
  access.
- The icons are built into the script and attached with macOS's own tools; nothing is installed.
  If an icon doesn't appear, the launcher still works.
- The launchers contain the folder's location. If you move the `moss-image-mac` folder, run
  `bash make_launchers.sh` again.
- They're made on your own Mac, so macOS doesn't show the "downloaded from the internet" warning.

## Updating moss-image-mac (the original project)

`update_moss.sh` updates **the original moss-image-mac project**, fetching its latest version from
[abhishekaryan23/moss-image-mac](https://github.com/abhishekaryan23/moss-image-mac). It does **not** update this interface: the three files from this repo are
left exactly as they are. To get a newer version of this interface, download it again from this
repo and copy the files over (see [Updating this interface](#updating-this-interface)).

Run the **Update MOSS** launcher, or from the `moss-image-mac` folder:

```
bash update_moss.sh
```

It:

1. Stops moss-image-mac's backend if it's running (start it again with `./start_server.sh`).
2. Refuses to update if any of moss-image-mac's own files have been edited, and lists them.
   Files that aren't part of moss-image-mac (this interface, your images, the timing history)
   are never touched.
3. Pulls the latest moss-image-mac code from its author's GitHub repo and lists what changed.
4. If moss-image-mac's update pins a new renderer (stable-diffusion.cpp) version, moves the old `bin` folder
   to `bin.old-<version>`. moss-image-mac's `setup.sh` skips the renderer whenever one is
   already there, so without this you'd silently stay on the old version.
5. Runs moss-image-mac's own `setup.sh`, which downloads only new or missing files and checks each
   one against its published SHA-256 checksum. If you installed the image-to-SVG option, it's
   kept up to date too.

**Going back:** if a new moss-image-mac renderer misbehaves, delete the new `bin` folder and rename
`bin.old-<version>` back to `bin`. That restores the renderer only; to roll back the code too,
use `git checkout` in the `moss-image-mac` folder.

moss-image-mac must have been installed with `git clone` for the updater to work.

## Updating this interface

New versions of `moss_gui.py`, `update_moss.sh` and `make_launchers.sh` are published here, in
this repo, not in moss-image-mac. To update them, download this repo again (**Code → Download
ZIP**, or `git pull` if you cloned it) and drag the three files into your `moss-image-mac` folder,
replacing the old ones. Then restart the interface. If you use the launchers, you don't need to
remake them.

## Notes

- Developed and checked against stand-ins for the model; real behaviour depends on moss-image-mac.
- Delete uses Finder: macOS asks once for permission for Terminal to control Finder. If you click
  Don't Allow, turn it on in System Settings → Privacy & Security → Automation.
- Timing history is kept in `moss_gui_times.json` next to `moss_gui.py`. Delete it to reset the
  estimates.

## License

Public domain ([The Unlicense](https://unlicense.org)). Do anything you want with it.
moss-image-mac and the MOSS-Image model have their own licenses.
