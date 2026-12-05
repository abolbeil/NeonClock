# NeonClock - security notes

Single-file Python/Qt desktop overlay (`neonclock.pyw`). Runs as the current user, no admin rights.

## What it does on the machine
| Area | Behaviour |
|---|---|
| Network | **None.** The program makes no network connections. |
| Files written | `%APPDATA%\NeonClock\config2.json` only (settings, written atomically). |
| Registry | Only if the user ticks "Start with Windows": one value under `HKCU\...\Run\NeonClock`. Removed by unticking. |
| Keyboard | 8 global hotkeys (Ctrl+Alt+C/H/M/T/P/+/-/[/]) registered with the standard `RegisterHotKey` API. It does **not** read or log keystrokes. |
| Processes | Does not start other processes. |
| Privileges | Standard user. No UAC prompt, no services, no drivers. |

## Review findings and fixes
| # | Finding | Fix |
|---|---|---|
| 1 | Silent `pip install` of unpinned packages at launch (supply-chain risk) | Removed. The app now stops with a message if a package is missing. Install explicitly with `requirements.txt`; IT can pin versions and hashes. |
| 2 | Python searches the script's folder first, so a planted `PIL.py` / `tzlocal.py` next to the file would execute | Script folder and working directory are removed from `sys.path` before any third-party import; the optional `tzlocal` import was dropped. |
| 3 | Config file trusted as-is | All values are whitelisted and type/range-checked (`sanitize_cfg`); file size capped at 64 KB; unknown keys ignored; invalid values revert to defaults. |
| 4 | Hotkeys implemented by polling `GetAsyncKeyState` (same API keyloggers use; flagged by AV heuristics) | Replaced with `RegisterHotKey` + `WM_HOTKEY`. |
| 5 | Startup entry did not guard against odd paths and ran with the script folder on `sys.path` | Rejects paths containing `"`; launches with `python -I` (isolated mode: ignores PYTHONPATH, user site, script folder). |
| 6 | `NEONCLOCK_FONT` env var could point the font loader at any file | Removed. Fonts load only from Windows font folders, or from the script folder / `fonts` subfolder. |
| 7 | Config written non-atomically | Write to temp file then `os.replace`. |

## Remaining notes
- Fonts are parsed by FreeType (via Pillow). Keep Pillow and PySide6 updated; only place trusted `.ttf` files next to the script.
- The script and its install folder should be writable only by the user/IT; anything that can edit the `.pyw` runs with the user's rights (this applies to any script, and to the startup entry).
- Named timezones use the OS/`tzdata` database; the Hijri date is a calculated approximation.
- For wider rollout, consider packaging with PyInstaller and code-signing the `.exe`.
