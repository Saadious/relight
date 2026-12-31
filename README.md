<p align="center"><img src="docs/logo.png" width="112" alt="Relight logo"></p>
<h1 align="center">Relight</h1>
<p align="center">Change the light in a character screenshot, after it was taken.</p>

![The same photo: original, sunset, and a custom pink light](docs/before_after.jpg)

Relight is a Windows app for GTA V character screenshots. It estimates how far every pixel is from the camera, then uses that depth to light the character again: the light really falls on the face, clothes and folds, and casts shadows.

It runs entirely on your PC. Photos are never uploaded, and the original file is never overwritten.

<p align="center"><img src="docs/light.webp" width="400" alt="Moving the light around the character"></p>

## What it does

- **Six moments:** Dawn, Midday, Golden hour, Sunset, Blue hour, Night.
- **Movable light:** drag it anywhere on the photo.
- **Second light:** switch it on and place it where you want, in front of the character or behind, for example pink on the left and blue on the right. It has the same settings as the main light.
- **Light:** main color, fill color, strength, side or front, shadow softness and darkness.
- **Auto shading:** Relight adds soft shadows by itself where they are missing: in hollows and folds, between characters, under the feet and on the side away from the light. Off at the start.
- **Cast shadow:** blinds, a window, leaves, a palm tree or a wire fence between the light and the scene. The shadow follows the shape of the face, the clothes and the background, moves with the light, and gets softer further away. You can also draw your own. Click **Cast shadow** to choose its shape, size, angle and softness, and drag the photo to move it.
- **Background:** brightness, blur, haze.
- **Image:** exposure, cool or warm, saturation.
- **Effects:** contrast, grain, vignette, glow, faded blacks. All off at first: Relight only changes the light unless you add them.
- **Lens:** lens flare, light streak, light rays, particles (dust, bokeh, snow, rain, embers) and edge light, in several styles. They follow the light or stay where you put them, and the character can hide them.
- **Fixes:** correct the face or eye position, separate the character from the background, erase on-screen text.
- **Presets:** save your own looks and use them on any photo.
- **Original light:** keep the photo's own light, and only use the image settings, the effects or the upscaler.
- **Upscale:** optional, saves twice as large with sharper details.
- **Export:** PNG and JPG at the original size, or a contact sheet of all six moments.

![The six moments on one contact sheet](docs/moments.jpg)

## Use it

![The Relight window](docs/screenshot.png)

1. Start `Relight.exe`. The first start unpacks the program (about 330 MB) to `%LOCALAPPDATA%\Relight`.
2. Drop a photo in the window, or paste one with Ctrl+V.
3. Pick a moment, drag the light, adjust, then click **Save**.

Good to know:

- Double-click a slider to put it back to its start value.
- The app is not signed, so Windows may show a warning. Only continue if you got the file from someone you trust.
- Relight looks for a new version on GitHub when it starts, and installs it if you ask. You can turn this off in **Settings**. Nothing about you or your photos is sent.
- Right-click a preset to rename or delete it.
- To uninstall, delete `Relight.exe` and the folder `%LOCALAPPDATA%\Relight`. Your presets are in that folder too.

**Requirements:** 64-bit Windows 10 or 11. Opening a photo takes about 5 seconds on an RTX 4070. If the graphics card cannot be used, Relight switches to the processor, which takes about 30 seconds.

## Project layout

| Path | Role |
|---|---|
| `app/window.py` | The window, mouse tools, opening and saving |
| `app/widgets.py` | Buttons, sliders and icons |
| `app/engine.py` | Relighting: moments, shadows, colors |
| `app/depth.py` | Depth estimation |
| `app/update.py` | Settings and updates |
| `tools/` | Builds the `.exe` and draws the logo |
| `tests/` | Tests and their sample photo |

## Known limits

- Works best on characters whose face is visible, alone or in a group. Cars and wide scenes without a visible face are not tuned yet.
- At night, lamps and headlights stay lit when the photo itself is dark. Large shop windows and signs still get darker, and a very bright window or wall in a dark photo can be taken for a lamp.
- If no face is found, its position is guessed from the silhouette and may need a manual fix.
- Moment thumbnails show the default settings, not your adjustments.

## Credits

Built with NumPy, OpenCV, Pillow and ONNX Runtime.
