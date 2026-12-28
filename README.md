<p align="center"><img src="docs/logo.png" width="112" alt="Relight logo"></p>
<h1 align="center">Relight</h1>
<p align="center">Change the light in a character screenshot, after it was taken.</p>

![The Relight window](docs/screenshot.png)

Relight is a Windows app for GTA V / FiveM character screenshots. It estimates how far every pixel is from the camera, then uses that depth to light the character again: the light really falls on the face, clothes and folds, and casts shadows.

It runs entirely on your PC. Photos are never uploaded, and the original file is never overwritten.

## What it does

- **Six moments:** Dawn, Midday, Golden hour, Sunset, Blue hour, Night.
- **Movable light:** drag it anywhere on the photo.
- **Light:** main color, fill color, strength, side or front, shadow softness and darkness.
- **Background:** brightness, blur, haze.
- **Image:** exposure, cool or warm, saturation, contrast.
- **Fixes:** correct the face or eye position, separate the character from the background, erase on-screen text.
- **Export:** PNG and JPG at the original size, or a contact sheet of all six moments.

![The six moments on one contact sheet](docs/moments.jpg)

## Use it

1. Start `Relight.exe`. The first start unpacks the program (about 330 MB) to `%LOCALAPPDATA%\Relight`.
2. Drop a photo in the window.
3. Pick a moment, drag the light, adjust, then click **Save**.

Good to know:

- Close FiveM before opening a photo: both use the graphics card.
- Double-click a slider to put it back to its start value.
- The app is not signed, so Windows may show a warning. Only continue if you got the file from someone you trust.
- To uninstall, delete `Relight.exe` and the folder `%LOCALAPPDATA%\Relight`.

**Requirements:** 64-bit Windows 10 or 11. Opening a photo takes about 5 seconds on an RTX 4070. If the graphics card cannot be used, Relight switches to the processor, which takes about 30 seconds.

## Run from source

Needs Python 3.10 (64-bit). In PowerShell, from the project folder:

```powershell
py -3.10 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
mkdir app\model
curl.exe -L -o app\model\model.onnx https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx
.\Relight.bat
```

The depth model (99 MB) is not stored in this repository. Its SHA-256 is `afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c`.

## Build Relight.exe

```powershell
.venv\Scripts\python tools\build.py
```

This writes `dist\Relight.exe` (about 180 MB), a single file with Python, the libraries and the model inside. It uses the C# compiler that ships with Windows.

## Tests

```powershell
.venv\Scripts\python tests\test_engine.py
.venv\Scripts\python tests\test_window.py
.venv\Scripts\python tests\test_depth.py
```

## Project layout

| Path | Role |
|---|---|
| `app/window.py` | The window, mouse tools, opening and saving |
| `app/widgets.py` | Buttons, sliders and icons |
| `app/engine.py` | Relighting: moments, shadows, colors |
| `app/depth.py` | Depth estimation |
| `tools/` | Builds the `.exe` and draws the logo |
| `tests/` | Tests and their sample photo |

## Known limits

- Made for one character, upright, seen from the front. Cars, groups and wide scenes are not tuned yet.
- Face and eye positions are guessed from the silhouette and sometimes need a manual fix.
- Moment thumbnails show the default settings, not your adjustments.

## Credits

Depth model: [Depth Anything V2 Small](https://huggingface.co/onnx-community/depth-anything-v2-small), Apache License 2.0. Built with NumPy, OpenCV, Pillow and ONNX Runtime.
