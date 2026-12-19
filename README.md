# moss-image-mac-gui

A simple browser interface for [moss-image-mac](https://github.com/abhishekaryan23/moss-image-mac),
which runs the MOSS-Image text-to-image model locally on Apple Silicon Macs.

This repo holds only the interface and two helper scripts. It does not include or change
moss-image-mac, its runtime, or its models: install those first, following that project's README.

## Features

- Description box, width/height with size presets, and three quality levels
  (Draft 3 steps, Standard 4 steps, High 50 steps)
- Seed box (-1 = random); every image's seed is recorded so it can be reused
- Make several images in a row with one click
- Live progress over the image area: phase, step, elapsed, estimated total and remaining time
  (estimates learn from your past runs), with a Stop button
- Browse everything in `outputs/` with Previous/Next, zoom from Fit to 500% with drag-to-pan
- Delete moves the image to the macOS Trash, after a confirmation
- The prompt and settings are stored inside each PNG; Reuse prompt and Reuse settings load them back
- Works only on your own Mac: it listens on 127.0.0.1, refuses requests from other web pages,
  loads nothing from the internet, and keeps moss-image-mac's tools pointed at the local backend

## Install

Copy these files into your `moss-image-mac` folder (next to `generate.sh`):

- `moss_gui.py`: the interface (Python 3 standard library only, nothing to install)
- `update_moss.sh`: updates moss-image-mac from GitHub, including the renderer when its version changes
- `make_launchers.sh`: makes double-click launchers with icons, in the folder and on your Desktop

Then, in Terminal, from the `moss-image-mac` folder:

```
python3 moss_gui.py
```

Your browser opens at http://127.0.0.1:8765. Close the Terminal window (or press Ctrl-C) to stop it.

For double-click launchers:

```
bash make_launchers.sh
```

Optional: start moss-image-mac's backend first (`./start_server.sh`) so the model stays loaded
between images.

## Notes

- Tested with stand-ins for the model. Real-model behaviour depends on moss-image-mac.
- Delete uses Finder; macOS asks once for permission for Terminal to control Finder.
- Timing history is kept in `moss_gui_times.json` next to the script.

## License

Public domain ([The Unlicense](https://unlicense.org)). Do anything you want with it.
moss-image-mac and the MOSS-Image model have their own licenses.
