# NeonClock

**A smooth, glowing clock that floats on your Windows desktop.**

Big neon digits that fade as they change, the date and Hijri date, and a progress bar that fills with the minute, the hour, the day or your workday. Pin it on top, make it click-through, and it never gets in the way.

Website: **https://abolbeil.com/neonclock**

## Download

Get the latest version from the **[Releases page](../../releases/latest)**.

| File | Choose this if… |
| --- | --- |
| `NeonClock.exe` | You just want to run it. No Python needed. |
| `neonclock.pyw` + `requirements.txt` | You have Python and prefer the script. |

**Requires:** Windows 10 or 11.

> **Windows SmartScreen warning?** The exe isn't code-signed yet, so Windows may show "Windows protected your PC" the first time. Click **More info → Run anyway**.

### Running the script instead

1. Install Python 3.10 or newer.
2. In this folder, run `pip install -r requirements.txt` (PySide6 and Pillow).
3. Double-click `neonclock.pyw`.

Optional: put `Montserrat-ExtraBold.ttf` next to the script, or in a `fonts` folder, for the exact look. The exe already includes it.

## Features

- Seconds, or 1–3 millisecond digits
- 12- or 24-hour, with an AM/PM badge
- Smooth digit transitions and optional pulsing colons
- Progress bar: minute, hour, day, or a custom range such as 08:00 → 16:00
- Date, Hijri date (with ±2 day adjustment) and a time zone label
- Time zones: Local, UTC, Beirut, Riyadh, Dubai, Tehran, London, Paris, New York, Los Angeles, Tokyo, Kolkata, Sydney
- Ten themes: Cyan, Electric Blue, Magenta, Lime, Amber, Violet, Red, Ice, Rainbow, or a custom colour
- Adjustable scale, opacity and glow, plus an optional glass card
- Snap to any corner, pin on top, click-through, start with Windows
- Setup files: download a look from [abolbeil.com/neonclock](https://abolbeil.com/neonclock) and drop it on the clock (or right-click → Load setup file…); share yours with Save setup file…

## Mouse and hotkeys

| Input | Action |
| --- | --- |
| Drag | Move the clock |
| Scroll / Shift + scroll | Resize / change opacity |
| Right-click | Full menu (also on the tray icon) |
| Drop a setup `.json` on the clock | Use that look (position stays) |
| `Ctrl+Alt+C` | Click-through on / off |
| `Ctrl+Alt+H` | Hide / show |
| `Ctrl+Alt+M` | Milliseconds on / off |
| `Ctrl+Alt+T` | Next theme |
| `Ctrl+Alt+P` | Pin on top / unpin |
| `Ctrl+Alt + / -` | Bigger / smaller |
| `Ctrl+Alt+[ / ]` | Fade / more solid |

The hotkeys work even in click-through mode.

## Privacy and security

- **No network.** NeonClock never connects to anything.
- It writes only `%APPDATA%\NeonClock\config2.json`.
- "Start with Windows" adds one value under your user's `Run` key; unticking removes it.
- Hotkeys use the standard Windows `RegisterHotKey` API. Keystrokes are never read or logged.
- No admin rights, services or drivers.

See [SECURITY_NOTES.md](SECURITY_NOTES.md) for the full review.

## Removing it

Untick **Start with Windows**, choose **Exit**, then delete the exe (or script) and `%APPDATA%\NeonClock\`.

## Building the exe

The exe is built by GitHub Actions on every `v*` tag (see `.github/workflows/build.yml`) with PyInstaller.

## Credits

The bundled font is [Montserrat](https://github.com/JulietaUla/Montserrat), © The Montserrat Project Authors, under the SIL Open Font License 1.1.
