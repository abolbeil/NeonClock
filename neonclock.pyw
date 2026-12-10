#!/usr/bin/env python3
"""
NeonClock 2 - smooth neon overlay clock for Windows 11.

One-time setup:  pip install -r requirements.txt     (PySide6 + Pillow)
Then double-click this file.  Nothing is downloaded or installed automatically.

Mouse
  Drag ............ move the clock
  Wheel ........... scale          Shift+wheel ... opacity
  Right-click ..... full menu      (also from the tray icon)

Global hotkeys (work even in click-through mode)
  Ctrl+Alt+C ...... click-through on/off     Ctrl+Alt+H ...... hide / show
  Ctrl+Alt+M ...... milliseconds             Ctrl+Alt+T ...... next theme
  Ctrl+Alt+P ...... pin on top / unpin
  Ctrl+Alt + / - .. scale                    Ctrl+Alt+[ ] .... opacity

Optional: drop Montserrat-ExtraBold.ttf next to this file (or in a "fonts"
folder) for the exact look from the screenshot.
"""
import colorsys
import ctypes
import datetime as dt
import importlib.util
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# SECURITY: when run as a script, never import modules from the script's own folder or the working
# directory (stops a planted PIL.py / PySide6.py next to this file from running as us).
# Not in the packaged NeonClock.exe: there HERE is the exe's own unpacked bundle, which is where its Pillow and
# PySide6 live, and a frozen exe never imports from the working directory anyway. (2.0.2: filtering it there
# hid the bundled Pillow, so NeonClock.exe said "NeonClock needs these Python packages: Pillow".)
SELFTEST = os.environ.get("NEONCLOCK_SELFTEST") == "1"   # the release build starts the exe once with this set
if not getattr(sys, "frozen", False):
    _drop = {os.path.normcase(HERE), os.path.normcase(os.getcwd()), ""}
    sys.path[:] = [p for p in sys.path if os.path.normcase(os.path.abspath(p) if p else "") not in _drop]


def _check_deps():
    """No silent downloads: if a package is missing, say exactly what to install and stop."""
    missing = [pkg for mod, pkg in (("PIL", "Pillow"), ("PySide6", "PySide6"))
               if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    msg = ("NeonClock needs these Python packages:\n\n    " + "\n    ".join(missing) +
           "\n\nInstall them (once) from Command Prompt:\n\n    pip install -r requirements.txt\n\n"
           "or:   pip install " + " ".join(missing))
    if SELFTEST:
        sys.exit(3)
    if os.name == "nt":
        ctypes.windll.user32.MessageBoxW(0, msg, "NeonClock", 0x10)
    else:
        print(msg)
    sys.exit(1)


_check_deps()

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont  # noqa: E402

APP = "NeonClock"
CFG_PATH = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP, "config2.json")

DEFAULTS = dict(
    x=None, y=None, scale=1.0, opacity=1.0,
    seconds=True, ms=False, ms_digits=3, h24=False, ampm=True,
    pulse=True, fade=True, bar_mode="minute", bar_color="#ff2d55", bar_start="08:00:00", bar_end="16:00:00", date=False, hijri=False, hijri_offset=0, tz_label=False, bar=True,
    glow=True, glow_size=0.49, card=True,
    theme="Electric Blue", custom="#00e5ff", font="auto", tz="local", click_through=False,
    pin=True,  # always on top (the default, same as before)
)

# 2.0.3 changed the default look (Electric Blue in a glass card, red bar, no date line).
# A config saved by an older version holds every setting, so a look setting that still has
# its OLD default is moved to the new default once; anything the user changed is kept.
DEFAULTS_REV = 2
_OLD_LOOK = dict(theme="Cyan", card=False, date=True, tz_label=True, bar_color="", glow_size=1.0, pulse=False)

THEMES = {
    "Cyan":          dict(neon="#00e5ff", sub="#8fe9f7", card="#04141c"),
    "Electric Blue": dict(neon="#2f7bff", sub="#9bbcff", card="#050b1e"),
    "Magenta":       dict(neon="#ff2bd6", sub="#ff9fe9", card="#1a0516"),
    "Lime":          dict(neon="#7dff2e", sub="#c4ff9a", card="#0a1604"),
    "Amber":         dict(neon="#ffae00", sub="#ffd98a", card="#1a1100"),
    "Violet":        dict(neon="#a05cff", sub="#cfb0ff", card="#0e0720"),
    "Red":           dict(neon="#ff2d55", sub="#ff9fb0", card="#1a050b"),
    "Ice":           dict(neon="#9fd0ff", sub="#d6e8fa", card="#08101c"),
    "Rainbow":       dict(neon="#ffffff", sub="#d3d8f2", card="#0b0f1a"),
    "Custom":        dict(neon="#00e5ff", sub="#8fe9f7", card="#04141c"),
}

TIMEZONES = ["Local", "UTC", "Asia/Beirut", "Asia/Riyadh", "Asia/Dubai", "Asia/Tehran",
             "Europe/London", "Europe/Paris", "America/New_York", "America/Los_Angeles",
             "Asia/Tokyo", "Asia/Kolkata", "Australia/Sydney"]

HIJRI_MONTHS = ["Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani", "Jumada al-Awwal",
                "Jumada al-Thani", "Rajab", "Sha'ban", "Ramadan", "Shawwal",
                "Dhu al-Qi'dah", "Dhu al-Hijjah"]

# label, [file names], variable-font setting (None | axis value | style name)
FONT_SPECS = [
    ("Montserrat ExtraBold", ["Montserrat-ExtraBold.ttf"], None),
    ("Montserrat Black", ["Montserrat-Black.ttf"], None),
    ("Montserrat", ["Montserrat[wght].ttf", "Montserrat-VariableFont_wght.ttf"], 800),
    ("Segoe UI Black", ["seguibl.ttf"], None),
    ("Bahnschrift", ["bahnschrift.ttf"], "Bold"),
    ("Segoe UI Bold", ["segoeuib.ttf"], None),
    ("Arial Black", ["ariblk.ttf"], None),
    ("Consolas Bold", ["consolab.ttf"], None),
    ("Poppins Bold", ["Poppins-Bold.ttf"], None),
    ("DejaVu Sans Bold", ["DejaVuSans-Bold.ttf"], None),
]


# ------------------------------------------------------------------ colour / misc helpers
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    ra, rb = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def hijri(d):
    """Tabular Islamic calendar - may differ from moon sighting by a day."""
    jd = d.toordinal() + 1721425
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    m = (24 * l) // 709
    return l - (709 * m) // 24, m, 30 * n + j - 30


_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_HMS = re.compile(r"^([01]?\d|2[0-3]):[0-5]\d(:[0-5]\d)?$")


def _num(v, lo, hi, default):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    v = float(v)
    if v != v:  # NaN
        return default
    return min(hi, max(lo, v))


def sanitize_cfg(raw):
    """Treat the config file as untrusted input: whitelist keys, check types and ranges."""
    cfg = dict(DEFAULTS)
    if not isinstance(raw, dict):
        return cfg
    for k, dv in DEFAULTS.items():
        if isinstance(dv, bool) and isinstance(raw.get(k), bool):
            cfg[k] = raw[k]
    cfg["scale"] = _num(raw.get("scale"), 0.3, 6.0, DEFAULTS["scale"])
    cfg["opacity"] = _num(raw.get("opacity"), 0.1, 1.0, DEFAULTS["opacity"])
    cfg["glow_size"] = _num(raw.get("glow_size"), 0.0, 3.0, DEFAULTS["glow_size"])
    cfg["ms_digits"] = int(_num(raw.get("ms_digits"), 1, 3, DEFAULTS["ms_digits"]))
    cfg["hijri_offset"] = int(_num(raw.get("hijri_offset"), -2, 2, 0))
    x, y = raw.get("x"), raw.get("y")
    if all(isinstance(v, int) and not isinstance(v, bool) and -32000 <= v <= 32000 for v in (x, y)):
        cfg["x"], cfg["y"] = x, y
    if raw.get("theme") in THEMES:
        cfg["theme"] = raw["theme"]
    if raw.get("bar_mode") in ("minute", "hour", "day", "range"):
        cfg["bar_mode"] = raw["bar_mode"]
    if raw.get("font") == "auto" or raw.get("font") in [lbl for lbl, _, _ in _FONTS]:
        cfg["font"] = raw["font"]
    tz = raw.get("tz")
    if tz in ("local", "UTC") or tz in TIMEZONES:
        cfg["tz"] = tz
    for k in ("custom", "bar_color"):
        v = raw.get(k)
        if isinstance(v, str) and (_HEX.match(v) or (k == "bar_color" and v == "")):
            cfg[k] = v.lower()
    for k in ("bar_start", "bar_end"):
        v = raw.get(k)
        if isinstance(v, str) and _HMS.match(v):
            parts = [int(t) for t in v.split(":")] + [0, 0]
            cfg[k] = "%02d:%02d:%02d" % tuple(parts[:3])
    rev = raw.get("defaults_rev")
    if not (isinstance(rev, int) and not isinstance(rev, bool) and rev >= DEFAULTS_REV):
        for k, old in _OLD_LOOK.items():
            if cfg[k] == old:
                cfg[k] = DEFAULTS[k]
    cfg["defaults_rev"] = DEFAULTS_REV
    return cfg


# setup files: a look shared from the website ("Download this setup") or saved by another clock.
# Only look settings travel; where the clock sits, click-through and pin stay as they are.
SETUP_SKIP = ("x", "y", "click_through", "pin")
SETUP_SNAPS = ("tl", "tr", "bl", "br")


def setup_from_raw(raw, current):
    """Merge an untrusted setup dict into the current config; None if it is not a NeonClock setup."""
    if not isinstance(raw, dict) or raw.get("app") != APP:
        return None
    merged = dict(current)
    for k in DEFAULTS:
        if k not in SETUP_SKIP and k in raw:
            merged[k] = raw[k]
    merged["defaults_rev"] = DEFAULTS_REV  # a shared look is used as it is, never migrated
    cfg = sanitize_cfg(merged)
    for k in SETUP_SKIP:
        cfg[k] = current.get(k, DEFAULTS[k])
    return cfg


def setup_to_raw(cfg):
    out = dict(app=APP, setup=1)
    out.update({k: cfg[k] for k in DEFAULTS if k not in SETUP_SKIP})
    return out


def load_cfg():
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            return sanitize_cfg(json.loads(f.read(65536)))
    except Exception:
        return dict(DEFAULTS, defaults_rev=DEFAULTS_REV)


# ------------------------------------------------------------------ fonts
def _font_dirs():
    d = [HERE, os.path.join(HERE, "fonts")]
    win = os.environ.get("WINDIR", r"C:\Windows")
    d.append(os.path.join(win, "Fonts"))
    la = os.environ.get("LOCALAPPDATA")
    if la:
        d.append(os.path.join(la, "Microsoft", "Windows", "Fonts"))
    if os.name != "nt":  # dev/test machines only
        d += ["/usr/share/fonts/truetype/google-fonts", "/usr/share/fonts/truetype/dejavu"]
    return d


def available_fonts():
    out = []
    for label, names, var in FONT_SPECS:
        for dname in _font_dirs():
            hit = next((os.path.join(dname, n) for n in names if os.path.exists(os.path.join(dname, n))), None)
            if hit:
                out.append((label, hit, var))
                break
    return out


_FONTS = available_fonts()


def pick_font(cfg):
    if cfg["font"] != "auto":
        for label, path, var in _FONTS:
            if label == cfg["font"]:
                return path, var
    if _FONTS:
        return _FONTS[0][1], _FONTS[0][2]
    return "arialbd.ttf", None


_FONT_CACHE = {}


def load_font(path, var, size):
    key = (path, var, size)
    f = _FONT_CACHE.get(key)
    if f is None:
        try:
            f = ImageFont.truetype(path, size)
        except Exception:
            f = ImageFont.load_default(size)
        if var is not None:
            try:
                if isinstance(var, (int, float)):
                    f.set_variation_by_axes([var])
                else:
                    f.set_variation_by_name(var)
            except Exception:
                pass
        _FONT_CACHE[key] = f
    return f


# ------------------------------------------------------------------ neon glyph renderer (Pillow)
def neon_glyph(text, font, neon, gr, strength=1.0, core_mix=0.82):
    """Return (RGBA image, anchor_x, baseline_y) in physical pixels."""
    l, t, r, b = font.getbbox(text, anchor="ls")
    m = int(math.ceil(gr * 2.6)) + 3
    w, h = (r - l) + 2 * m, (b - t) + 2 * m
    ox, oy = m - l, m - t
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((ox, oy), text, font=font, fill=255, anchor="ls")

    out = Image.new("RGBA", (w, h), rgb(neon) + (0,))
    if gr > 0:
        wide = mask.filter(ImageFilter.GaussianBlur(gr * 0.95))
        mid = mask.filter(ImageFilter.GaussianBlur(gr * 0.40))
        tight = mask.filter(ImageFilter.GaussianBlur(max(0.8, gr * 0.14)))
        a = ImageChops.add(
            ImageChops.add(wide.point(lambda v: min(255, int(v * 1.25 * strength))),
                           mid.point(lambda v: min(255, int(v * 0.95 * strength)))),
            tight.point(lambda v: min(255, int(v * 0.85 * strength))))
        out.putalpha(a)
    if strength > 0:  # neon rim for the big glyphs; plain text lines (date, Hijri, zone) stay crisp
        sw = max(1, int(round(font.size * 0.014)))
        rim = Image.new("L", (w, h), 0)
        ImageDraw.Draw(rim).text((ox, oy), text, font=font, fill=255, anchor="ls",
                                 stroke_width=sw, stroke_fill=255)
        rim_layer = Image.new("RGBA", (w, h), rgb(neon) + (0,))
        rim_layer.putalpha(rim)
        out = Image.alpha_composite(out, rim_layer)
    core = Image.new("RGBA", (w, h), rgb(mix(neon, "#ffffff", core_mix)) + (0,))
    core.putalpha(mask)
    out = Image.alpha_composite(out, core)
    return out, w / 2.0, float(oy)


# ------------------------------------------------------------------ layout (pure python, no Qt)
def theme_of(cfg):
    n = cfg["theme"]
    th = dict(THEMES.get(n, THEMES["Cyan"]))
    if n == "Custom":
        c = cfg["custom"]
        th = dict(neon=c, sub=mix(c, "#ffffff", 0.5), card=mix(c, "#000000", 0.92))
    return th


def neon_for(cfg, th, i, tn):
    if cfg["theme"] == "Rainbow":
        step = int(tn * 2.4) % 48
        r, g, b = colorsys.hsv_to_rgb(((step + i) % 48) / 48.0, 0.85, 1.0)
        return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    return th["neon"]


def _secs(hms):
    try:
        h, m, s = (list(map(int, hms.split(":"))) + [0, 0])[:3]
        return h * 3600 + m * 60 + s
    except Exception:
        return 0


def range_fraction(t, start, end):
    """0..1 progress of time-of-day t (seconds) through [start, end]; handles overnight ranges."""
    s, e = _secs(start), _secs(end)
    if e == s:
        e = s + 86400
    if e > s:
        return min(1.0, max(0.0, (t - s) / (e - s)))
    # overnight, e.g. 22:00 -> 06:00
    if t >= s:
        return (t - s) / (e + 86400 - s)
    if t <= e:
        return (t + 86400 - s) / (e + 86400 - s)
    return 0.0


def build_layout(cfg, now, dpr, st):
    tn = time.time()
    th = theme_of(cfg)
    px = max(18, round(84 * cfg["scale"]))
    path, var = pick_font(cfg)

    def fk(s):
        return (path, var, max(8, int(round(s * dpr))))

    kF, kFm, kFb, kFd, kFt = fk(px), fk(px * .36), fk(px * .21), fk(px * .19), fk(px * .14)
    fF, fFm, fFb = load_font(*kF), load_font(*kFm), load_font(*kFb)

    gr = px * .11 * cfg["glow_size"] if cfg["glow"] else 0.0
    wm = int(math.ceil(gr * 2.6)) + 3
    pin = px * .30 if cfg["card"] else px * .03
    capH = -fF.getbbox("0", anchor="ls")[1] / dpr

    # ---- time characters on fixed cells (no jitter) ----
    h = now.hour
    if not cfg["h24"]:
        h = h % 12 or 12
    s = f"{h:02d}:{now.minute:02d}" + (f":{now.second:02d}" if cfg["seconds"] else "")
    dw = max(fF.getlength(d) for d in "0123456789") / dpr * 0.97
    colw = fF.getlength(":") / dpr + px * .03
    slots, x = [], 0.0
    for i, ch in enumerate(s):
        w = dw if ch.isdigit() else colw
        slots.append(dict(i=i, ch=ch, cx=x + w / 2, k=kF, kind="digit" if ch.isdigit() else "colon", gr=gr))
        x += w
    if cfg["ms"] and cfg["seconds"]:
        x += px * .04
        dotw = fFm.getlength(".") / dpr + px * .03
        slots.append(dict(i=len(slots), ch=".", cx=x + dotw / 2, k=kFm, kind="ms", gr=gr * .5))
        x += dotw
        dwm = max(fFm.getlength(d) for d in "0123456789") / dpr
        n = max(1, min(3, int(cfg["ms_digits"])))
        for ch in f"{now.microsecond // 1000:03d}"[:n]:
            slots.append(dict(i=len(slots), ch=ch, cx=x + dwm / 2, k=kFm, kind="ms", gr=gr * .5))
            x += dwm
    time_end = x

    badge = None
    time_total = time_end
    if not cfg["h24"] and cfg["ampm"]:
        tag = "PM" if now.hour >= 12 else "AM"
        capb = -fFb.getbbox("A", anchor="ls")[1] / dpr
        bw = fFb.getlength(tag) / dpr + px * .26
        bh = capb + px * .20
        bx = time_end + px * .10
        badge = dict(tag=tag, x=bx, w=bw, h=bh, capb=capb)
        time_total = bx + bw

    lines = []
    if cfg["date"]:
        lines.append((f"{now:%A}, {now:%B} {now.day}, {now.year}", kFd, mix(th["sub"], "#ffffff", .55), 0, 0))
    if cfg["hijri"]:
        hd, hm, hy = hijri(now.date() + dt.timedelta(days=int(cfg["hijri_offset"])))
        lines.append((f"{hd} {HIJRI_MONTHS[hm - 1]} {hy} AH", kFd, mix(th["sub"], "#ffffff", .45), 0, 0))
    if cfg["tz_label"]:
        tz = cfg["tz"]
        lines.append((st.get("local_name", "Local") if tz == "local" else tz, kFt,
                      mix(th["sub"], "#ffffff", .25), 0, 0))

    lw = [load_font(*k).getlength(tx) / dpr for tx, k, *_ in lines]
    cw = max([time_total] + lw)
    W = cw + 2 * (wm + pin)
    x0 = wm + pin + (cw - time_total) / 2
    yb = wm + pin + capH

    bar_h = max(3.0, px * .045)
    bar_y = yb + px * .13
    y = yb + ((px * .13 + bar_h) if cfg["bar"] else 0)
    if lines:
        y += px * .17
    line_items = []
    for (tx, k, col, g_scale, strength) in lines:
        f = load_font(*k)
        asc, desc = f.getmetrics()
        base = y + asc / dpr
        line_items.append((tx, k, col, g_scale, strength, base))
        y += (asc + desc) / dpr + px * .02
    H = y + wm + pin

    # ---- fade / pulse state ----
    prev = st.setdefault("prev", {})
    colon_a = 0.9
    if cfg["pulse"]:
        colon_a = 0.15 + 0.75 * (0.5 + 0.5 * math.cos(2 * math.pi * (now.microsecond / 1e6)))
    anim_until = st.get("anim", 0.0)

    items = []
    if cfg["card"]:
        items.append(dict(t="rrect", x=wm, y=wm, w=W - 2 * wm, h=H - 2 * wm, r=px * .22,
                          fill=rgb(th["card"]) + (205,), line=rgb(neon_for(cfg, th, 0, tn)) + (120,),
                          lw=1.3, glow=gr * .6))

    n0 = neon_for(cfg, th, 0, tn)
    if cfg["bar"]:
        sec = now.second + now.microsecond / 1e6
        mode = cfg["bar_mode"]
        if mode == "hour":
            frac = (now.minute * 60 + sec) / 3600.0
        elif mode == "day":
            frac = (now.hour * 3600 + now.minute * 60 + sec) / 86400.0
        elif mode == "range":
            frac = range_fraction(now.hour * 3600 + now.minute * 60 + sec, cfg["bar_start"], cfg["bar_end"])
        else:
            frac = sec / 60.0
        custom = cfg["bar_color"]
        bar_neon = custom if custom else n0
        bar_core = mix(custom, "#ffffff", .25) if custom else mix(n0, "#ffffff", .6)
        items.append(dict(t="bar", x=x0, y=bar_y, w=time_end, h=bar_h, frac=frac, neon=bar_neon,
                          core=bar_core, gr=gr * .45))

    for sl in slots:
        neon = neon_for(cfg, th, sl["i"], tn)
        alpha, dy = 1.0, 0.0
        if sl["kind"] == "colon":
            alpha = colon_a
        elif sl["kind"] == "ms":
            alpha = 0.88
        elif cfg["fade"]:
            old = prev.get(sl["i"])
            if old is None:
                prev[sl["i"]] = (sl["ch"], tn - 1)
            elif old[0] != sl["ch"]:
                prev[sl["i"]] = (sl["ch"], tn)
                old = prev[sl["i"]]
            e = min(1.0, (tn - prev[sl["i"]][1]) / 0.26)
            if e < 1.0:
                ease = 1 - (1 - e) ** 3
                alpha, dy = 0.2 + 0.8 * ease, (1 - ease) * px * .09
                anim_until = max(anim_until, tn + 0.04)
        core_mix = .55 if sl["kind"] == "ms" else (.6 if sl["kind"] == "colon" else .82)
        key = (sl["ch"], sl["k"], neon, round(sl["gr"] * dpr, 2), 1.0, core_mix, dpr)
        items.append(dict(t="glyph", key=key, x=x0 + sl["cx"], y=yb + dy, alpha=alpha))
    st["anim"] = anim_until

    if badge:
        b = badge
        items.append(dict(t="rrect", x=x0 + b["x"], y=wm + pin, w=b["w"], h=b["h"], r=b["h"] * .30,
                          fill=rgb(n0) + (46,), line=rgb(n0) + (170,), lw=1.4, glow=gr * .35))
        key = (b["tag"], kFb, n0, round(gr * .3 * dpr, 2), .8, .7, dpr)
        items.append(dict(t="glyph", key=key, x=x0 + b["x"] + b["w"] / 2,
                          y=wm + pin + b["h"] / 2 + b["capb"] / 2, alpha=1.0))

    for (tx, k, col, g_scale, strength, base) in line_items:
        key = (tx, k, col, round(gr * g_scale * dpr, 2), strength, 0.0, dpr)  # crisp, no glow
        items.append(dict(t="glyph", key=key, x=W / 2, y=base, alpha=1.0))

    # glyphs worth pre-rendering in the background so nothing hitches later
    warm = []
    if cfg["theme"] != "Rainbow":
        for sl in slots:
            if sl["kind"] in ("digit", "ms"):
                core_mix = .55 if sl["kind"] == "ms" else .82
                for d in "0123456789":
                    warm.append((d, sl["k"], n0, round(sl["gr"] * dpr, 2), 1.0, core_mix, dpr))
    return dict(W=W, H=H, items=items, warm=list(dict.fromkeys(warm)), anim_until=anim_until, px=px)


# ==== QT PART ====================================================================
from PySide6.QtCore import QAbstractNativeEventFilter, QPointF, QRectF, Qt, QTime, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QImage, QPainter, QPen, QPixmap  # noqa: E402
from PySide6.QtWidgets import (QApplication, QColorDialog, QDialog, QFileDialog, QFormLayout, QLabel, QMenu,  # noqa: E402
                               QMessageBox, QPushButton, QSlider, QSystemTrayIcon, QTimeEdit,
                               QVBoxLayout, QWidget)

if SELFTEST:   # release check: Pillow and PySide6 load, the bundled font is found, a glyph renders
    _f = next((f for f in _FONTS if f[0] == "Montserrat ExtraBold"), None)
    ImageFont.truetype(_f[1], 40).getbbox("12:34") if _f else None
    sys.exit(0 if _f or not getattr(sys, "frozen", False) else 4)

STYLE = """
QMenu{background:#10131c;color:#dfe6f5;border:1px solid #2a3350;padding:6px;font-size:13px}
QMenu::item{padding:6px 26px 6px 22px;border-radius:5px}
QMenu::item:selected{background:#243055}
QMenu::separator{height:1px;background:#2a3350;margin:6px 8px}
QDialog{background:#10131c} QLabel{color:#cfd6e6;font-size:13px}
QTimeEdit{background:#1a2033;color:#e8fdff;border:1px solid #2a3350;border-radius:5px;padding:4px 8px;font-size:15px}
QPushButton{background:#243055;color:#e8fdff;border:0;border-radius:6px;padding:7px 18px;font-size:13px}
QPushButton:hover{background:#2f4170}
QSlider::groove:horizontal{height:6px;background:#252d40;border-radius:3px}
QSlider::sub-page:horizontal{background:#00e5ff;border-radius:3px}
QSlider::handle:horizontal{background:#e8fdff;width:16px;margin:-6px 0;border-radius:8px}
"""

HOTKEYS = {0x43: "click", 0x48: "hide", 0x4D: "ms", 0x54: "theme", 0x50: "pin",
           0xBB: "up", 0xBD: "down", 0xDB: "opdn", 0xDD: "opup"}


class HotkeyFilter(QAbstractNativeEventFilter):
    """Receives WM_HOTKEY messages for the hotkeys registered with RegisterHotKey."""

    def __init__(self, cb):
        super().__init__()
        self.cb = cb

    def nativeEventFilter(self, event_type, message):
        try:
            if bytes(event_type) == b"windows_generic_MSG":
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312:  # WM_HOTKEY
                    self.cb(int(msg.wParam))
                    return True, 0
        except Exception:
            pass
        return False, 0


def register_hotkeys():
    """Ctrl+Alt+<key> via the standard RegisterHotKey API. Returns ({id: name}, [names that failed])."""
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    u.RegisterHotKey.restype = wintypes.BOOL
    ok, failed = {}, []
    for i, (vk, name) in enumerate(HOTKEYS.items(), start=1):
        if u.RegisterHotKey(None, i, 0x0001 | 0x0002, vk):  # MOD_ALT | MOD_CONTROL
            ok[i] = name
        else:
            failed.append(name)
    return ok, failed


def unregister_hotkeys(ids):
    u = ctypes.windll.user32
    for i in ids:
        u.UnregisterHotKey(None, i)


def win_zorder(hwnd, topmost):
    """Force the window to the very top (or release it) using proper 64-bit-safe Win32 types."""
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u.SetWindowPos.restype = wintypes.BOOL
    after = wintypes.HWND(-1 if topmost else -2)  # HWND_TOPMOST / HWND_NOTOPMOST
    # NOSIZE | NOMOVE | NOACTIVATE | NOOWNERZORDER | NOSENDCHANGING
    u.SetWindowPos(wintypes.HWND(int(hwnd)), after, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0200 | 0x0400)


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP)
            return True
    except Exception:
        return False


def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def other_users_profile(path):
    """True when `path` is inside a DIFFERENT Windows user's profile (C:\\Users\\<someone else>\\...)."""
    if sys.platform != "win32" or not path:
        return False
    me = os.path.normcase(os.path.abspath(os.environ.get("USERPROFILE", os.path.expanduser("~"))))
    users = os.path.dirname(me)
    p = os.path.normcase(os.path.abspath(path))
    if not p.startswith(users + os.sep):
        return False
    return not (p == me or p.startswith(me + os.sep))


def repair_autostart():
    """Remove a "Start with Windows" entry that points at a missing program or into another user's profile
    (for example after that Windows account was deleted). Never raises."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
            try:
                cmd = winreg.QueryValueEx(k, APP)[0].strip()
            except FileNotFoundError:
                return
            target = cmd[1:].split('"', 1)[0] if cmd.startswith('"') else cmd.split(" ", 1)[0]
            if not os.path.exists(target) or other_users_profile(target):
                winreg.DeleteValue(k, APP)
    except Exception:
        pass


def set_autostart(on):
    import winreg
    if on and (_is_admin() or other_users_profile(sys.executable if getattr(sys, "frozen", False)
                                                    else os.path.abspath(__file__))):
        # never tie NeonClock to another Windows account: an elevated copy may be another user
        raise ValueError("Start with Windows can't be set from an administrator copy or another user's folder")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on and getattr(sys, "frozen", False):  # packaged NeonClock.exe: start the exe itself
            exe = sys.executable
            if '"' in exe:
                raise ValueError("Path contains a quote character")
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{exe}"')
        elif on:
            exe = sys.executable
            if exe.lower().endswith("python.exe"):
                alt = exe[:-10] + "pythonw.exe"
                if os.path.exists(alt):
                    exe = alt
            script = os.path.abspath(__file__)
            if '"' in exe or '"' in script:
                raise ValueError("Path contains a quote character")
            # -I = isolated mode: ignores PYTHONPATH/user site and the script folder on sys.path
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{exe}" -I "{script}"')
        else:
            try:
                winreg.DeleteValue(k, APP)
            except FileNotFoundError:
                pass


def to_pixmap(img, dpr):
    data = img.convert("RGBa").tobytes()
    q = QImage(data, img.width, img.height, img.width * 4,
               QImage.Format.Format_RGBA8888_Premultiplied).copy()
    pm = QPixmap.fromImage(q)
    pm.setDevicePixelRatio(dpr)
    return pm


def qcol(rgba):
    return QColor(*rgba) if len(rgba) == 4 else QColor(rgba[0], rgba[1], rgba[2])


class Clock(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = load_cfg()
        self.st = dict(prev={}, anim=0.0, local_name=self._local_tz_name())
        self.L = None
        self.pix_cache = {}
        self.warm_q = []
        self.hidden = False
        self.hk_ids = {}
        self.dlg = None
        self._drag = None
        self._zi = {}
        self.dpr = QGuiApplication.primaryScreen().devicePixelRatio()

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAcceptDrops(True)  # drop a setup file (.json) on the clock to use it
        self.apply_flags(show=False)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

        self.top = QTimer(self)
        self.top.timeout.connect(self.keep_top)
        self.save_t = QTimer(self)
        self.save_t.setSingleShot(True)
        self.save_t.timeout.connect(self.save)

        self.setWindowOpacity(self.cfg["opacity"])
        self.refresh()
        self.place()
        self.show()
        self.setup_tray()
        scr = QGuiApplication.primaryScreen()
        rate = scr.refreshRate() if scr else 60
        self.frame_ms = max(4, int(1000 / (rate if rate > 1 else 60)))
        self.tick()
        self.setup_hotkeys()
        self.top.start(250)

    # ------------------------------------------------------------ time
    def _local_tz_name(self):
        off = dt.datetime.now().astimezone().strftime("%z")
        return f"UTC{off[:3]}:{off[3:]}" if off else "Local"

    def now(self):
        tz = self.cfg["tz"]
        if tz == "local":
            return dt.datetime.now()
        if tz == "UTC":
            return dt.datetime.now(dt.timezone.utc)
        try:
            if tz not in self._zi:
                from zoneinfo import ZoneInfo
                self._zi[tz] = ZoneInfo(tz)
            return dt.datetime.now(self._zi[tz])
        except Exception:
            return dt.datetime.now()

    # ------------------------------------------------------------ window plumbing
    def apply_flags(self, show=True):
        f = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
             Qt.WindowType.WindowDoesNotAcceptFocus)
        if self.cfg["pin"]:
            f |= Qt.WindowType.WindowStaysOnTopHint
        if self.cfg["click_through"]:
            f |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(f)
        if show:
            self.show()
            self.setWindowOpacity(self.cfg["opacity"])

    def keep_top(self):
        """Re-assert the z-order. Windows (and other topmost apps) can knock us down; do it often."""
        if self.hidden or os.name != "nt" or not self.isVisible():
            return
        try:
            win_zorder(self.winId(), bool(self.cfg["pin"]))
        except Exception:
            pass

    def set_pin(self, on):
        self.cfg["pin"] = bool(on)
        pos = self.pos()
        self.apply_flags(show=True)  # recreates the native window with/without the topmost flag
        self.move(pos)
        self.keep_top()
        self.schedule_save()

    def place(self):
        c = self.cfg
        ok = False
        if c["x"] is not None and c["y"] is not None:
            pt = self.frameGeometry().translated(c["x"] - self.x(), c["y"] - self.y()).center()
            ok = any(s.geometry().contains(pt) for s in QGuiApplication.screens())
        if ok:
            self.move(int(c["x"]), int(c["y"]))
        else:
            self.snap("tr")

    def snap(self, where):
        scr = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        ag = scr.availableGeometry()
        m = 20
        x = ag.left() + m if "l" in where else ag.right() - self.width() - m
        y = ag.top() + m if "t" in where else ag.bottom() - self.height() - m
        self.move(x, y)
        self.schedule_save()

    # ------------------------------------------------------------ rendering
    def pix(self, key):
        v = self.pix_cache.get(key)
        if v is None:
            if len(self.pix_cache) > 900:
                self.pix_cache.clear()
            text, fkey, neon, gr, strength, core_mix, dpr = key
            img, ax, ay = neon_glyph(text, load_font(*fkey), neon, gr, strength, core_mix)
            v = self.pix_cache[key] = (to_pixmap(img, dpr), ax / dpr, ay / dpr)
        return v

    def refresh(self):
        self.dpr = self.devicePixelRatioF()
        L = build_layout(self.cfg, self.now(), self.dpr, self.st)
        w, h = int(math.ceil(L["W"])), int(math.ceil(L["H"]))
        if (w, h) != (self.width(), self.height()):
            if self.L is not None:  # keep the clock's centre fixed while it resizes
                self.move(self.x() - (w - self.width()) // 2, self.y() - (h - self.height()) // 2)
            self.setFixedSize(w, h)
        self.L = L
        if L["warm"] and not self.warm_q:
            self.warm_q = [k for k in L["warm"] if k not in self.pix_cache]
        self.repaint()

    def paintEvent(self, _):
        if not self.L:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        for it in self.L["items"]:
            t = it["t"]
            if t == "glyph":
                pm, ax, ay = self.pix(it["key"])
                p.setOpacity(it["alpha"])
                d = self.dpr or 1.0  # land on whole device pixels: no half-pixel smoothing
                p.drawPixmap(QPointF(round((it["x"] - ax) * d) / d, round((it["y"] - ay) * d) / d), pm)
                p.setOpacity(1.0)
            elif t == "rrect":
                self._rrect(p, it["x"], it["y"], it["w"], it["h"], it["r"], it["fill"], it["line"],
                            it["lw"], it["glow"])
            elif t == "bar":
                self._bar(p, it)
        p.end()

    def _rrect(self, p, x, y, w, h, r, fill, line, lw, glow):
        p.setBrush(Qt.BrushStyle.NoBrush)
        if glow > 0:
            for k in range(6, 0, -1):
                c = qcol(line[:3] + (int(line[3] * 0.10),))
                pen = QPen(c, lw + glow * 0.5 * k / 3)
                p.setPen(pen)
                p.drawRoundedRect(QRectF(x, y, w, h), r, r)
        p.setBrush(qcol(fill))
        p.setPen(QPen(qcol(line), lw))
        p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def _bar(self, p, it):
        x, y, w, h, frac = it["x"], it["y"], it["w"], it["h"], it["frac"]
        n = it["neon"]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qcol(rgb(n) + (55,)))
        p.drawRoundedRect(QRectF(x, y, w, h), h / 2, h / 2)
        fw = max(h, w * frac)
        if it["gr"] > 0:
            for k in range(5, 0, -1):
                e = it["gr"] * k / 5
                p.setBrush(qcol(rgb(n) + (26,)))
                p.drawRoundedRect(QRectF(x - e * .3, y - e, fw + e * .6, h + 2 * e), h / 2 + e, h / 2 + e)
        p.setBrush(qcol(rgb(it["core"]) + (255,)))
        p.drawRoundedRect(QRectF(x, y, fw, h), h / 2, h / 2)

    def tick(self):
        self.refresh()
        for _ in range(3):  # background pre-render, a few glyphs per frame
            if self.warm_q:
                self.pix(self.warm_q.pop())
        c = self.cfg
        tn = time.time()
        if c["ms"] and c["seconds"]:
            d = self.frame_ms
        elif c["bar"] or c["pulse"] or c["theme"] == "Rainbow" or tn < self.st.get("anim", 0) or self.warm_q:
            d = max(self.frame_ms, 16)
        else:
            d = int(1000 - (tn % 1) * 1000) + 6
        self.timer.start(max(1, d))

    # ------------------------------------------------------------ state
    def apply(self):
        self.setWindowOpacity(self.cfg["opacity"])
        self.refresh()
        self.schedule_save()

    def set(self, key, val):
        self.cfg[key] = val
        self.apply()

    def toggle(self, key):
        self.set(key, not self.cfg[key])

    def schedule_save(self):
        self.save_t.start(500)

    def save(self):
        self.cfg["x"], self.cfg["y"] = self.x(), self.y()
        try:
            os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
            tmp = CFG_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2)
            os.replace(tmp, CFG_PATH)  # atomic: never leaves a half-written file
        except Exception:
            pass

    def set_click_through(self, on):
        self.cfg["click_through"] = on
        pos = self.pos()
        self.apply_flags(show=True)
        self.move(pos)
        self.keep_top()
        self.schedule_save()

    def toggle_hidden(self):
        self.hidden = not self.hidden
        self.setVisible(not self.hidden)

    def hotkey(self, name):
        c = self.cfg
        if name == "click":
            self.set_click_through(not c["click_through"])
        elif name == "pin":
            self.set_pin(not c["pin"])
        elif name == "hide":
            self.toggle_hidden()
        elif name == "ms":
            self.toggle("ms")
        elif name == "theme":
            names = list(THEMES)
            self.set("theme", names[(names.index(c["theme"]) + 1) % len(names)] if c["theme"] in names else names[0])
        elif name == "up":
            self.set("scale", min(6.0, c["scale"] * 1.06))
        elif name == "down":
            self.set("scale", max(0.3, c["scale"] / 1.06))
        elif name == "opup":
            self.set("opacity", min(1.0, c["opacity"] + 0.05))
        elif name == "opdn":
            self.set("opacity", max(0.1, c["opacity"] - 0.05))

    def setup_hotkeys(self):
        if os.name != "nt":
            return
        self._hk_filter = HotkeyFilter(lambda i: self.hotkey(self.hk_ids[i]) if i in self.hk_ids else None)
        QApplication.instance().installNativeEventFilter(self._hk_filter)
        self.hk_ids, failed = register_hotkeys()
        if failed:
            self.tray.showMessage(APP, "Some hotkeys are already used by another app and are disabled: "
                                  + ", ".join(failed), QSystemTrayIcon.MessageIcon.Warning, 6000)

    # ------------------------------------------------------------ mouse
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.schedule_save()

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if not d:
            return
        up = d > 0
        if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.set("opacity", min(1.0, max(0.1, self.cfg["opacity"] + (0.05 if up else -0.05))))
        else:
            self.set("scale", min(6.0, max(0.3, self.cfg["scale"] * (1.06 if up else 1 / 1.06))))

    def contextMenuEvent(self, e):
        m = QMenu(self)
        self.populate(m)
        m.exec(e.globalPos())

    # ------------------------------------------------------------ menu / tray
    def populate(self, m):
        m.clear()
        c = self.cfg

        def add(menu, text, fn, checked=None):
            a = menu.addAction(text)
            if checked is not None:
                a.setCheckable(True)
                a.setChecked(bool(checked))
            a.triggered.connect(lambda _=False, f=fn: f())
            return a

        add(m, "Scale / opacity / glow sliders…", self.open_sliders)
        add(m, "Hide / show clock   (Ctrl+Alt+H)", self.toggle_hidden)
        m.addSeparator()
        for key, label in (("seconds", "Seconds"), ("ms", "Milliseconds   (Ctrl+Alt+M)"),
                           ("h24", "24-hour clock"), ("ampm", "AM / PM badge"),
                           ("pulse", "Pulsing colons"), ("fade", "Smooth digit transitions"),
                           ("bar", "Seconds progress bar")):
            add(m, label, lambda k=key: self.toggle(k), c[key])
        bm = m.addMenu("Progress bar shows")
        for mode, label in (("minute", "Minute (seconds fill it)"), ("hour", "Hour (minutes fill it)"),
                            ("day", "Day (hours fill it)")):
            add(bm, label, lambda mo=mode: self.set("bar_mode", mo), c["bar_mode"] == mode)
        add(bm, f"Custom range: {c['bar_start'][:5]} → {c['bar_end'][:5]}…", self.open_range,
            c["bar_mode"] == "range")
        add(bm, "Bar colour: follow theme", lambda: self.set("bar_color", ""), not c["bar_color"])
        add(bm, "Bar colour: choose…" + (f"  ({c['bar_color']})" if c["bar_color"] else ""),
            self.pick_bar_color, bool(c["bar_color"]))
        sm = m.addMenu("Millisecond digits")
        for n in (1, 2, 3):
            add(sm, f"{n} digit" + ("s" if n > 1 else ""), lambda n=n: self.set("ms_digits", n), c["ms_digits"] == n)
        m.addSeparator()
        for key, label in (("date", "Date"), ("hijri", "Hijri date (approx.)"), ("tz_label", "Timezone label")):
            add(m, label, lambda k=key: self.toggle(k), c[key])
        hm_ = m.addMenu("Hijri day adjustment")
        for n in (-2, -1, 0, 1, 2):
            add(hm_, f"{n:+d} day" if n else "0 (calculated)", lambda n=n: self.set("hijri_offset", n),
                c["hijri_offset"] == n)
        tm = m.addMenu("Timezone")
        for z in TIMEZONES:
            k = "local" if z == "Local" else z
            add(tm, z, lambda k=k: self.set_tz(k), c["tz"] == k)
        m.addSeparator()
        thm = m.addMenu("Theme   (Ctrl+Alt+T)")
        for n in THEMES:
            add(thm, n, lambda n=n: self.set("theme", n), c["theme"] == n)
        add(m, "Custom colour…", self.pick_color)
        fm = m.addMenu("Font")
        add(fm, "Auto (best available)", lambda: self.set("font", "auto"), c["font"] == "auto")
        for label, _, _ in _FONTS:
            add(fm, label, lambda l=label: self.set("font", l), c["font"] == label)
        add(m, "Glow", lambda: self.toggle("glow"), c["glow"])
        add(m, "Glass card background", lambda: self.toggle("card"), c["card"])
        m.addSeparator()
        sn = m.addMenu("Snap to corner")
        for label, w in (("Top-left", "tl"), ("Top-right", "tr"), ("Bottom-left", "bl"), ("Bottom-right", "br")):
            add(sn, label, lambda w=w: self.snap(w))
        add(m, "Pin on top - always on display   (Ctrl+Alt+P)", lambda: self.set_pin(not c["pin"]), c["pin"])
        add(m, "Click-through   (Ctrl+Alt+C to undo)",
            lambda: self.set_click_through(not c["click_through"]), c["click_through"])
        if os.name == "nt":
            add(m, "Start with Windows", self.toggle_autostart, autostart_enabled())
        m.addSeparator()
        add(m, "Load setup file…   (or drop it on the clock)", self.pick_setup)
        add(m, "Save setup file…", self.save_setup)
        add(m, "Reset settings", self.reset)
        add(m, "Exit", self.quit)

    def setup_tray(self):
        icon = QIcon()
        for size in (16, 24, 32, 48, 64, 128, 256):
            pm = QPixmap(size, size)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            s = size / 64.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#0a1220"))
            p.drawEllipse(QRectF(2 * s, 2 * s, 60 * s, 60 * s))
            for w, a in ((11, 50), (8, 110)):  # soft neon halo
                c = QColor("#00e5ff")
                c.setAlpha(a)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(c, w * s))
                p.drawEllipse(QRectF(8 * s, 8 * s, 48 * s, 48 * s))
            pen = QPen(QColor("#d6fbff"), 5 * s)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawEllipse(QRectF(8 * s, 8 * s, 48 * s, 48 * s))
            p.drawLine(int(32 * s), int(32 * s), int(32 * s), int(17 * s))
            p.drawLine(int(32 * s), int(32 * s), int(43 * s), int(38 * s))
            p.end()
            icon.addPixmap(pm)
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(f"{APP} - click: hide/show, double-click: sliders, right-click: menu")
        self.tray_menu = QMenu()
        self.tray_menu.aboutToShow.connect(lambda: self.populate(self.tray_menu))
        self.populate(self.tray_menu)
        self.tray.setContextMenu(self.tray_menu)
        R = QSystemTrayIcon.ActivationReason
        self._tray_click = QTimer(self)
        self._tray_click.setSingleShot(True)
        self._tray_click.timeout.connect(self.toggle_hidden)

        def on_tray(reason):
            if reason == R.Trigger:  # single click (wait to see if it becomes a double-click)
                self._tray_click.start(280)
            elif reason == R.DoubleClick:
                self._tray_click.stop()
                self.open_sliders()
        self.tray.activated.connect(on_tray)
        self.tray.show()
        self.tray.showMessage(APP, "Running. Find me in the tray (^ arrow). Right-click for settings.",
                              QSystemTrayIcon.MessageIcon.Information, 4000)

    def set_tz(self, key):
        if key not in ("local", "UTC"):
            try:
                from zoneinfo import ZoneInfo
                ZoneInfo(key)
            except Exception:
                QMessageBox.information(None, APP, "Named timezones need the tzdata package on Windows.\n\n"
                                                   "Open Command Prompt and run:   pip install tzdata\n"
                                                   "then restart the clock.")
                return
        self.set("tz", key)

    def pick_color(self):
        col = QColorDialog.getColor(QColor(self.cfg["custom"]), None, "Clock colour")
        if col.isValid():
            self.cfg["custom"] = col.name()
            self.set("theme", "Custom")

    def pick_bar_color(self):
        col = QColorDialog.getColor(QColor(self.cfg["bar_color"] or "#00e5ff"), None, "Progress bar colour")
        if col.isValid():
            self.set("bar_color", col.name())

    def toggle_autostart(self):
        try:
            set_autostart(not autostart_enabled())
        except Exception as ex:
            QMessageBox.warning(None, APP, f"Could not change startup setting:\n{ex}")

    # ------------------------------------------------------------ setup files
    @staticmethod
    def _setup_path(e):
        md = e.mimeData()
        if md.hasUrls() and len(md.urls()) == 1:
            u = md.urls()[0]
            if u.isLocalFile() and u.toLocalFile().lower().endswith(".json"):
                return u.toLocalFile()
        return None

    def dragEnterEvent(self, e):
        if self._setup_path(e):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if self._setup_path(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        path = self._setup_path(e)
        if path:
            e.acceptProposedAction()
            QTimer.singleShot(0, lambda: self.load_setup(path))

    def _setup_dir(self):
        home = os.path.expanduser("~")
        for d in (os.path.join(home, "Downloads"), os.path.join(home, "Desktop"), home):
            if os.path.isdir(d):
                return d
        return home

    def pick_setup(self):
        path, _ = QFileDialog.getOpenFileName(None, "Load a NeonClock setup", self._setup_dir(),
                                              "NeonClock setup (*.json)")
        if path:
            self.load_setup(path)

    def load_setup(self, path):
        raw = None
        try:
            if os.path.getsize(path) <= 65536:
                with open(path, "rb") as f:
                    raw = json.loads(f.read(65537).decode("utf-8-sig"))
        except Exception:
            raw = None
        cfg = setup_from_raw(raw, self.cfg)
        if cfg is None:
            QMessageBox.warning(None, APP, "This file is not a NeonClock setup.")
            return
        self.cfg.clear()
        self.cfg.update(cfg)
        self.st["prev"] = {}
        self.apply()
        if isinstance(raw, dict) and raw.get("snap") in SETUP_SNAPS:
            self.snap(raw["snap"])

    def save_setup(self):
        path, _ = QFileDialog.getSaveFileName(None, "Save this NeonClock setup",
                                              os.path.join(self._setup_dir(), "neonclock-setup.json"),
                                              "NeonClock setup (*.json)")
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(setup_to_raw(self.cfg), f, indent=2)
        except Exception as ex:
            QMessageBox.warning(None, APP, f"Could not save the setup:\n{ex}")

    def reset(self):
        x, y = self.cfg["x"], self.cfg["y"]
        was_ct, was_pin = self.cfg["click_through"], self.cfg["pin"]
        self.cfg.update(DEFAULTS)
        self.cfg["x"], self.cfg["y"] = x, y
        if was_ct or not was_pin:
            pos = self.pos()
            self.apply_flags(show=True)
            self.move(pos)
            self.keep_top()
        self.apply()

    def open_sliders(self):
        if self.dlg is not None and self.dlg.isVisible():
            self.dlg.raise_()
            return
        d = self.dlg = QDialog()
        d.setWindowTitle(f"{APP} settings")
        d.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        lay = QVBoxLayout(d)
        lay.setContentsMargins(18, 14, 18, 14)

        def slider(label, key, lo, hi):
            lab = QLabel()
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(lo, hi)
            s.setMinimumWidth(320)
            s.setValue(int(round(self.cfg[key] * 100)))
            lab.setText(f"{label}: {s.value()}%")

            def ch(v, k=key, lab=lab, label=label):
                lab.setText(f"{label}: {v}%")
                self.set(k, v / 100.0)
            s.valueChanged.connect(ch)
            lay.addWidget(lab)
            lay.addWidget(s)

        slider("Scale", "scale", 30, 400)
        slider("Opacity", "opacity", 10, 100)
        slider("Glow size", "glow_size", 0, 300)
        d.show()

    def open_range(self):
        d = self.dlg2 = QDialog()
        d.setWindowTitle("Progress bar range")
        d.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        form = QFormLayout(d)
        form.setContentsMargins(18, 14, 18, 14)

        def mk(val):
            te = QTimeEdit(QTime.fromString(val, "HH:mm:ss"))
            te.setDisplayFormat("HH:mm:ss")
            return te
        a, b = mk(self.cfg["bar_start"]), mk(self.cfg["bar_end"])
        form.addRow("From (24h):", a)
        form.addRow("To (24h):", b)
        form.addRow(QLabel("The bar fills between these two times each day.\n"
                           "Overnight ranges (e.g. 22:00 to 06:00) work too."))
        btn = QPushButton("Apply")
        form.addRow(btn)

        def ok():
            self.cfg["bar_start"] = a.time().toString("HH:mm:ss")
            self.cfg["bar_end"] = b.time().toString("HH:mm:ss")
            self.set("bar_mode", "range")
            d.close()
        btn.clicked.connect(ok)
        d.show()

    def quit(self):
        if os.name == "nt" and self.hk_ids:
            unregister_hotkeys(list(self.hk_ids))
        self.save()
        self.tray.hide()
        QApplication.quit()


def main():
    repair_autostart()            # drop an entry for a deleted account or a moved program
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(STYLE)
    clock = Clock()  # noqa: F841
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
