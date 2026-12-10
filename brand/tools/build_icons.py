#!/usr/bin/env python3
"""Build the Jigfinch app icons, store graphics and previews from one geometry spec.

Every icon is drawn from filled paths on the 108 x 108 adaptive-icon canvas (safe zone:
a 66-unit circle in the middle). The same paths become the SVG sources, the Android
vector drawables and, through a headless Edge or Chrome render, every PNG.

Three directions are defined:
  A  Perch     a round finch on a perch; the wing carries the app's mark
               (clock hands for Alarm, a run chevron pair for Automations, four cards for Fourge)
  B  J-dial    a J monogram, inside a dial for Alarm and with steps for Automations
  C  Dial-eye  a large finch head whose eye is a clock (Alarm) or a run chevron (Automations)
Fourge was added after direction A was chosen, so it is drawn in direction A only.

  python brand/tools/build_icons.py                 # full export for direction A, samples for all
  python brand/tools/build_icons.py --direction B   # switch the exported direction
  python brand/tools/build_icons.py --app fourge    # export one app only, leave the others alone

Needs Pillow and Microsoft Edge or Google Chrome. Inter (SIL Open Font License) is used for
the store graphics when found (--font-dir or $JIGFINCH_FONT_DIR), otherwise the system UI font.
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "brand"
SITE_ASSETS = ROOT / "site" / "assets"

PALETTE = {
    "pine": "#163a31",
    "gold": "#f2b632",
    "paper": "#faf7f0",
    "ink": "#17302a",
    "on-pine": "#f4f1e6",
    "ember": "#a9431f",
}
APPS = {
    "alarm": {"name": "Jigfinch Alarm", "tagline": "Set a rule. See your next five alarms."},
    "automations": {"name": "Jigfinch Automations", "tagline": "Run your repeat tasks on Android."},
    "fourge": {"name": "Jigfinch Fourge", "tagline": "Make 24 from four numbers."},
}
# (background, glyph) per app: Alarm is gold with a pine glyph, Automations and the company mark the reverse,
# Fourge a paper glyph on ember.
SCHEME = {"alarm": ("gold", "pine"), "automations": ("pine", "gold"), "fourge": ("ember", "paper"), "mark": ("pine", "gold")}
# Text color of the feature graphic on each background.
TEXT_ON = {"gold": "ink", "pine": "on-pine", "ember": "paper"}
DIRECTIONS = {"A": "Perch", "B": "J-dial", "C": "Dial-eye"}
# Apps added after direction A was chosen have no B or C drawing.
LATER_APPS = {"fourge"}
# Inter file names: the release files, or the names Android apps use in res/font.
FONT_FILES = [("Inter-Regular.otf", "Inter-SemiBold.otf"), ("Inter-Regular.ttf", "Inter-SemiBold.ttf"),
              ("inter_regular.ttf", "inter_semibold.ttf")]
DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
TILE = 1080  # render size of the 108-unit canvas
BROWSERS = [
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "/usr/bin/microsoft-edge", "/usr/bin/google-chrome", "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

# ---------------------------------------------------------------- geometry


def f(n: float) -> str:
    s = f"{n:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def pt(p) -> str:
    return f"{f(p[0])} {f(p[1])}"


def polar(c, r, deg):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def angle(c, p) -> float:
    return math.degrees(math.atan2(p[1] - c[1], p[0] - c[0]))


def arc(c, r, a_from, a_to, a_via) -> str:
    """Arc around c from angle a_from to a_to, taking the way that passes a_via."""
    d = (a_to - a_from) % 360
    v = (a_via - a_from) % 360
    sweep, span = (1, d) if v < d else (0, 360 - d)
    return f"A {f(r)} {f(r)} 0 {1 if span > 180 else 0} {sweep} {pt(polar(c, r, a_to))}"


def circle(c, r) -> str:
    return (f"M {pt((c[0] - r, c[1]))} A {f(r)} {f(r)} 0 1 1 {pt((c[0] + r, c[1]))} "
            f"A {f(r)} {f(r)} 0 1 1 {pt((c[0] - r, c[1]))} Z ")


def capsule(p1, p2, h) -> str:
    """A bar with round ends from p1 to p2, half width h."""
    a = angle(p1, p2)
    return (f"M {pt(polar(p1, h, a - 90))} L {pt(polar(p2, h, a - 90))} {arc(p2, h, a - 90, a + 90, a)} "
            f"L {pt(polar(p1, h, a + 90))} {arc(p1, h, a + 90, a - 90, a + 180)} Z ")


def stroke2(p1, p0, p2, h) -> str:
    """Outline of a two-segment stroke p1-p0-p2 with round caps and a round outer join, as one contour."""
    a1, a2 = angle(p0, p1), angle(p0, p2)
    turn = (a2 - a1) % 360
    sgn = 1 if turn < 180 else -1
    theta = turn if turn < 180 else 360 - turn
    bis = a1 + sgn * theta / 2
    inner = polar(p0, h / math.sin(math.radians(theta / 2)), bis)
    return (f"M {pt(inner)} L {pt(polar(p1, h, a1 + sgn * 90))} {arc(p1, h, a1 + sgn * 90, a1 - sgn * 90, a1)} "
            f"L {pt(polar(p0, h, a1 - sgn * 90))} {arc(p0, h, a1 - sgn * 90, a2 + sgn * 90, bis + 180)} "
            f"L {pt(polar(p2, h, a2 + sgn * 90))} {arc(p2, h, a2 + sgn * 90, a2 - sgn * 90, a2)} Z ")


def band(c, r_in, r_out, a_from, a_to, a_via) -> str:
    """An arc-shaped band with round ends."""
    rm, hc = (r_in + r_out) / 2, (r_out - r_in) / 2
    positive = (a_via - a_from) % 360 < (a_to - a_from) % 360
    t = 90 if positive else -90
    end_c, start_c = polar(c, rm, a_to), polar(c, rm, a_from)
    return (f"M {pt(polar(c, r_out, a_from))} {arc(c, r_out, a_from, a_to, a_via)} "
            f"{arc(end_c, hc, a_to, a_to + 180, a_to + t)} {arc(c, r_in, a_to, a_from, a_via)} "
            f"{arc(start_c, hc, a_from + 180, a_from, a_from - t)} Z ")


def body(c, r, spikes) -> str:
    """A circle with triangular spikes (beak, tail): spikes = [(start_deg, end_deg, tip)], in drawing order."""
    out = [f"M {pt(polar(c, r, spikes[0][0]))}"]
    for i, (s, e, tip) in enumerate(spikes):
        nxt = spikes[(i + 1) % len(spikes)][0]
        gap = (nxt - e) % 360
        out.append(f"L {pt(tip)} L {pt(polar(c, r, e))} {arc(c, r, e, nxt, e + gap / 2)}")
    return " ".join(out) + " Z "


def rounded(x, y, w, h, r) -> str:
    """A rectangle with round corners of radius r."""
    return (f"M {pt((x + r, y))} H {f(x + w - r)} A {f(r)} {f(r)} 0 0 1 {pt((x + w, y + r))} V {f(y + h - r)} "
            f"A {f(r)} {f(r)} 0 0 1 {pt((x + w - r, y + h))} H {f(x + r)} A {f(r)} {f(r)} 0 0 1 {pt((x, y + h - r))} "
            f"V {f(y + r)} A {f(r)} {f(r)} 0 0 1 {pt((x + r, y))} Z ")


RECT = "M 0 0 H 108 V 108 H 0 Z"


@dataclass
class El:
    d: str
    color: str  # palette key
    evenodd: bool = False


@dataclass
class Icon:
    bg: str
    fg: list
    mono: list


def direction_a(app: str) -> Icon:
    c, r = (53, 51), 19
    bird = body(c, r, [(140, 164, polar(c, 31, 152)), (326, 350, polar(c, 29, 338))])
    eye = circle(polar(c, 10.5, 302), 2.5)
    perch = capsule((37, 72.5), (73, 72.5), 2.5)
    if app == "alarm":
        marks = stroke2((41.5, 60.8), (50.5, 54.5), (50.5, 46), 2.6)
    elif app == "automations":
        marks = stroke2((41.5, 47.5), (47.5, 54), (41.5, 60.5), 2.4) + stroke2((49.5, 47.5), (55.5, 54), (49.5, 60.5), 2.4)
    elif app == "fourge":
        # Four upright cards in a 2 x 2 grid, the game's table; no digits and no playing-card marks.
        w, h, gap, cx, cy = 6.2, 7.2, 2.0, 47.5, 54
        marks = "".join(rounded(x, y, w, h, 1.4) for y in (cy - gap / 2 - h, cy + gap / 2) for x in (cx - gap / 2 - w, cx + gap / 2))
    else:
        marks = ""
    bg, ink = SCHEME[app]
    shapes = [El(bird + eye + marks, ink, True), El(perch, ink)]
    return Icon(bg, shapes, shapes)


def direction_b(app: str) -> Icon:
    bg, ink = SCHEME[app]
    if app == "alarm":
        shapes = [El(circle((54, 54), 25) + circle((54, 54), 19.5), ink, True),
                  El(capsule((58.5, 41), (58.5, 58), 3.2), ink),
                  El(band((52, 58), 3.3, 9.7, 0, 180, 90), ink)]
    else:
        shapes = [El(capsule((61, 34), (61, 62), 3.6), ink),
                  El(band((51.5, 62), 5.9, 13.1, 0, 180, 90), ink),
                  El(capsule((40, 40), (52, 40), 2.4), ink),
                  El(capsule((44, 48), (52, 48), 2.4), ink),
                  El(capsule((48, 56), (52, 56), 2.4), ink)]
    return Icon(bg, shapes, shapes)


def direction_c(app: str) -> Icon:
    c, r = (50, 56), 24
    head = body(c, r, [(336, 4, polar(c, 36, 350))])
    eye_c, eye_r = (58, 47.5), 8.5
    if app == "alarm":
        detail = stroke2((58, 42.2), eye_c, (62.3, 50), 1.6)
    else:
        detail = stroke2((56, 43.5), (60.5, 47.5), (56, 51.5), 1.7)
    bg, ink = SCHEME[app]
    fg = [El(head, ink), El(circle(eye_c, eye_r), "paper"), El(detail, "pine")]
    mono = [El(head + circle(eye_c, eye_r), ink, True), El(detail, ink)]
    return Icon(bg, fg, mono)


BUILDERS = {"A": direction_a, "B": direction_b, "C": direction_c}

# ---------------------------------------------------------------- writers


def svg(elements, bg=None, mono=False, view="0 0 108 108", size=108, rx=None) -> str:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" width="{size}" height="{size}">']
    if bg:
        x, y, w, h = view.split()
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}"' + (f' rx="{f(rx)}"' if rx else "") + f' fill="{PALETTE[bg]}"/>')
    for e in elements:
        fill = "#000000" if mono else PALETTE[e.color]
        out.append(f'<path d="{e.d.strip()}" fill="{fill}"' + (' fill-rule="evenodd"' if e.evenodd else "") + "/>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def vector_xml(elements, note, mono=False, solid=None) -> str:
    head = ('<?xml version="1.0" encoding="utf-8"?>\n'
            f"<!-- {note} Generated by brand/tools/build_icons.py; edit the script, not this file. -->\n"
            '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    android:width="108dp"\n    android:height="108dp"\n'
            '    android:viewportWidth="108"\n    android:viewportHeight="108">\n')
    body_xml = []
    if solid:
        body_xml.append(f'    <path\n        android:fillColor="#FF{PALETTE[solid][1:].upper()}"\n        android:pathData="{RECT}" />\n')
    for e in elements:
        color = "#FFFFFFFF" if mono else "#FF" + PALETTE[e.color][1:].upper()
        body_xml.append(f'    <path\n        android:fillColor="{color}"\n'
                        + ('        android:fillType="evenOdd"\n' if e.evenodd else "")
                        + f'        android:pathData="{e.d.strip()}" />\n')
    return head + "".join(body_xml) + "</vector>\n"


ADAPTIVE = ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '    <background android:drawable="@drawable/ic_launcher_background" />\n'
            '    <foreground android:drawable="@drawable/ic_launcher_foreground" />\n'
            '    <monochrome android:drawable="@drawable/ic_launcher_monochrome" />\n'
            "</adaptive-icon>\n")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- rendering


def feature_svg(app: str, icon: Icon) -> str:
    a = APPS[app]
    text = PALETTE[TEXT_ON[icon.bg]]
    glyph = "".join(f'<path d="{e.d.strip()}" fill="{PALETTE[e.color]}"' + (' fill-rule="evenodd"' if e.evenodd else "") + "/>"
                    for e in icon.fg)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 500" width="1024" height="500">
  <!-- Google Play feature graphic template: 1024 x 500, exported as 24-bit PNG without alpha.
       Edit the two text lines; keep text inside x 80 - 944. Generated by brand/tools/build_icons.py. -->
  <rect width="1024" height="500" fill="{PALETTE[icon.bg]}"/>
  <g transform="translate(48 66) scale(3.42) translate(-18 -18)">{glyph}</g>
  <text x="340" y="236" font-family="Inter, 'Segoe UI', Roboto, Arial, sans-serif" font-weight="600" font-size="58" letter-spacing="-1.6" fill="{text}">{a['name']}</text>
  <text x="342" y="298" font-family="Inter, 'Segoe UI', Roboto, Arial, sans-serif" font-weight="400" font-size="30" fill="{text}" fill-opacity="0.85">{a['tagline']}</text>
</svg>
"""


def render_atlas(tiles, font_dir: Path | None, scratch: Path) -> Image.Image:
    """tiles: [(key, svg_markup, w, h, x, y)]; renders all on one transparent page with headless Edge/Chrome."""
    exe = next((b for b in BROWSERS if Path(b).exists()), None)
    if not exe:
        sys.exit("No Edge or Chrome found")
    width = max(x + w for _, _, w, h, x, y in tiles)
    height = max(y + h for _, _, w, h, x, y in tiles)
    faces = ""
    files = font_files(font_dir)
    if files:
        for weight, fp in zip((400, 600), files):
            faces += f'@font-face{{font-family:"Inter";font-weight:{weight};src:url("file:///{quote(fp.as_posix())}");}}\n'
    parts = [f"<!doctype html><html><head><meta charset='utf-8'><style>{faces}html,body{{margin:0;background:transparent}}"
             "div{position:absolute}svg{display:block}</style></head><body>"]
    for key, markup, w, h, x, y in tiles:
        markup = markup.replace(' width="108" height="108"', f' width="{w}" height="{h}"', 1)
        parts.append(f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{markup}</div>')
    parts.append("</body></html>")
    page = scratch / "atlas.html"
    page.write_text("".join(parts), encoding="utf-8")
    out = scratch / "atlas.png"
    profile = scratch / "profile"
    cmd = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
           "--allow-file-access-from-files", "--default-background-color=00000000", "--no-first-run",
           "--virtual-time-budget=4000", f"--user-data-dir={profile}", f"--window-size={width},{height}",
           f"--screenshot={out}", page.as_uri()]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, check=False)
    if not out.exists():
        sys.exit("Browser render failed")
    img = Image.open(out).convert("RGBA")
    if img.size != (width, height):
        sys.exit(f"Unexpected render size {img.size}, wanted {(width, height)}")
    return img


def solid(color: str, size: int) -> Image.Image:
    return Image.new("RGBA", (size, size), PALETTE[color])


def compose(icon_bg: str, fg: Image.Image) -> Image.Image:
    base = solid(icon_bg, fg.width)
    base.alpha_composite(fg)
    return base


def visible(img: Image.Image) -> Image.Image:
    """Crop the 72-unit visible area out of the 108-unit canvas."""
    s = img.width
    m = round(s * 18 / 108)
    return img.crop((m, m, s - m, s - m))


def shape_mask(kind: str, size: int) -> Image.Image:
    ss = 4
    big = size * ss
    m = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(m)
    if kind == "circle":
        d.ellipse((0, 0, big - 1, big - 1), fill=255)
    elif kind == "squircle":
        n, pts = 4.0, []
        for i in range(720):
            t = 2 * math.pi * i / 720
            ct, st = math.cos(t), math.sin(t)
            x = math.copysign(abs(ct) ** (2 / n), ct)
            y = math.copysign(abs(st) ** (2 / n), st)
            pts.append(((x + 1) / 2 * (big - 1), (y + 1) / 2 * (big - 1)))
        d.polygon(pts, fill=255)
    elif kind.startswith("round"):
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * float(kind[5:]) / 100, fill=255)
    elif kind == "teardrop":
        d.ellipse((0, 0, big - 1, big - 1), fill=255)
        d.rectangle((big // 2, big // 2, big - 1, big - 1), fill=255)
        m2 = Image.new("L", (big, big), 0)
        ImageDraw.Draw(m2).rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 0.12, fill=255)
        m = ImageChops.darker(m, m2)
    return m.resize((size, size), Image.LANCZOS)


def masked(img: Image.Image, kind: str, size: int) -> Image.Image:
    out = img.resize((size, size), Image.LANCZOS)
    out.putalpha(ImageChops.multiply(out.getchannel("A"), shape_mask(kind, size)))
    return out


def tint(alpha_src: Image.Image, color: str) -> Image.Image:
    out = Image.new("RGBA", alpha_src.size, color)
    out.putalpha(alpha_src.getchannel("A"))
    return out


def legacy(full: Image.Image, size: int, round_: bool) -> Image.Image:
    inner = round(size * 0.92)
    tile = masked(visible(full), "circle" if round_ else "round16", inner)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(tile, ((size - inner) // 2, (size - inner) // 2))
    return out


# ---------------------------------------------------------------- preview sheets


class Sheet:
    def __init__(self, w, h, font_dir):
        self.img = Image.new("RGBA", (w, h), PALETTE["paper"])
        self.d = ImageDraw.Draw(self.img)
        self.fonts = {}
        self.font_dir = font_dir

    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self.fonts:
            files = font_files(self.font_dir)
            try:
                self.fonts[key] = ImageFont.truetype(str(files[1] if bold else files[0]), size)
            except Exception:
                self.fonts[key] = ImageFont.load_default()
        return self.fonts[key]

    def text(self, xy, s, size=20, bold=False, color=None):
        self.d.text(xy, s, font=self.font(size, bold), fill=color or PALETTE["ink"])

    def paste(self, im, xy):
        self.img.alpha_composite(im, xy)

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.img.convert("RGB").save(path, optimize=True)


# ---------------------------------------------------------------- main


def font_files(font_dir: Path | None) -> tuple[Path, Path] | None:
    """(regular, semibold) Inter files in font_dir, under any of the names in FONT_FILES."""
    for regular, semibold in FONT_FILES if font_dir else []:
        if (font_dir / regular).exists() and (font_dir / semibold).exists():
            return font_dir / regular, font_dir / semibold
    return None


def find_font_dir(given: Path | None) -> Path | None:
    """Inter is optional: look in --font-dir, $JIGFINCH_FONT_DIR, then the usual font folders."""
    candidates = [given] if given else []
    env = os.environ.get("JIGFINCH_FONT_DIR")
    if env:
        candidates.append(Path(env))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    candidates += [Path("C:/Windows/Fonts"), Path.home() / ".fonts", Path.home() / "Library" / "Fonts",
                   Path("/usr/share/fonts/opentype/inter")]
    for c in candidates:
        if c and font_files(c):
            return c
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--direction", choices=sorted(DIRECTIONS), default="A")
    ap.add_argument("--font-dir", type=Path, default=None,
                    help="folder with Inter-Regular.otf and Inter-SemiBold.otf (default: $JIGFINCH_FONT_DIR)")
    ap.add_argument("--compare", type=Path, help="an existing app icon (PNG) to show next to the new ones")
    ap.add_argument("--compare-out", type=Path, help="where to write the comparison sheet")
    ap.add_argument("--no-site", action="store_true", help="do not update site/assets")
    ap.add_argument("--app", choices=sorted(APPS),
                    help="export this app only; direction samples, the company mark and the other apps stay as they are")
    args = ap.parse_args()
    font_dir = find_font_dir(args.font_dir)
    chosen = args.direction
    if args.app in LATER_APPS and chosen != "A":
        sys.exit(f"{args.app} is drawn in direction A only")
    full_run = args.app is None
    # Apps exported in full this run, and the apps shown in the direction samples (all three directions drawn).
    targets = [a for a in APPS if (a == args.app or full_run) and (chosen == "A" or a not in LATER_APPS)]
    sampled = [a for a in APPS if a not in LATER_APPS]

    icons = {(d, app): BUILDERS[d](app) for app in APPS for d in DIRECTIONS if d == "A" or app not in LATER_APPS}
    mark = BUILDERS[chosen]("mark")

    # Tiles for one render pass.
    tiles, col, x, y = [], 0, 0, 0
    def add(key, markup, w=TILE, h=TILE):
        nonlocal col, x, y
        if x + w > 4 * TILE:
            x, y = 0, y + TILE
        tiles.append((key, markup, w, h, x, y))
        x += w
    for (d, app), icon in icons.items():
        if full_run and app in sampled or app in targets:
            add(("fg", d, app), svg(icon.fg))
        if d == chosen and app in targets:
            add(("mono", d, app), svg(icon.mono, mono=True))
    add(("fg", chosen, "mark"), svg(mark.fg))
    for app in targets:
        add(("feature", chosen, app), feature_svg(app, icons[(chosen, app)]), 1024, 500)

    scratch = Path(tempfile.mkdtemp(prefix="jigfinch-icons-"))
    try:
        atlas = render_atlas(tiles, font_dir, scratch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    crops = {key: atlas.crop((x, y, x + w, y + h)) for key, _, w, h, x, y in tiles}

    written = []
    def save_png(img, path: Path, rgb=False):
        path.parent.mkdir(parents=True, exist_ok=True)
        (img.convert("RGB") if rgb else img).save(path, optimize=True)
        written.append(path)

    # Direction samples (vector) for every direction.
    for (d, app), icon in icons.items():
        if not full_run or app not in sampled:
            continue
        p = BRAND / "directions" / f"{d}-{DIRECTIONS[d].lower()}-{app}.svg"
        write(p, svg(icon.fg, bg=icon.bg, view="18 18 72 72", size=72))
        written.append(p)

    # Full export for the chosen direction.
    for app in targets:
        icon = icons[(chosen, app)]
        out = BRAND / app
        for old in (out / "svg", out / "android", out / "play"):
            shutil.rmtree(old, ignore_errors=True)
        note = f"{APPS[app]['name']} launcher icon, direction {chosen} ({DIRECTIONS[chosen]})."
        files = {
            out / "svg" / "ic_launcher_background.svg": svg([El(RECT, icon.bg)]),
            out / "svg" / "ic_launcher_foreground.svg": svg(icon.fg),
            out / "svg" / "ic_launcher_monochrome.svg": svg(icon.mono, mono=True),
            out / "svg" / "icon.svg": svg(icon.fg, bg=icon.bg),
            out / "android" / "res" / "drawable" / "ic_launcher_background.xml": vector_xml([], note + " Background layer.", solid=icon.bg),
            out / "android" / "res" / "drawable" / "ic_launcher_foreground.xml": vector_xml(icon.fg, note + " Foreground layer."),
            out / "android" / "res" / "drawable" / "ic_launcher_monochrome.xml": vector_xml(icon.mono, note + " Monochrome layer (themed icons, Android 13+).", mono=True),
            out / "android" / "res" / "mipmap-anydpi-v26" / "ic_launcher.xml": ADAPTIVE,
            out / "android" / "res" / "mipmap-anydpi-v26" / "ic_launcher_round.xml": ADAPTIVE,
            out / "play" / "feature-graphic.svg": feature_svg(app, icon),
        }
        for p, text in files.items():
            write(p, text)
            written.append(p)
        full = compose(icon.bg, crops[("fg", chosen, app)])
        for dens, px in DENSITIES.items():
            save_png(legacy(full, px, False), out / "android" / "res" / f"mipmap-{dens}" / "ic_launcher.png")
            save_png(legacy(full, px, True), out / "android" / "res" / f"mipmap-{dens}" / "ic_launcher_round.png")
        store = visible(full).resize((512, 512), Image.LANCZOS)
        save_png(store, out / "play" / "icon-512.png")
        save_png(crops[("feature", chosen, app)], out / "play" / "feature-graphic.png", rgb=True)
        if not args.no_site:
            save_png(store.resize((192, 192), Image.LANCZOS), SITE_ASSETS / f"icon-{app}.png")

    if not args.no_site and full_run:
        mark_full = compose(mark.bg, crops[("fg", chosen, "mark")])
        save_png(visible(mark_full).resize((180, 180), Image.LANCZOS), SITE_ASSETS / "apple-touch-icon.png")
        p = SITE_ASSETS / "mark.svg"
        write(p, svg(mark.fg, bg=mark.bg, view="18 18 72 72", size=72, rx=16))
        written.append(p)

    # Preview: the three directions side by side.
    if full_run:
        sh = Sheet(1500, 1240, font_dir)
        sh.text((40, 28), "Jigfinch icon directions", 34, True)
        sh.text((40, 76), f"Exported direction: {chosen} ({DIRECTIONS[chosen]}). Circle and squircle masks at 200 px, and at 48 px.", 20)
        for row, d in enumerate(DIRECTIONS):
            y0 = 140 + row * 360
            sh.text((40, y0 + 6), f"{d}  {DIRECTIONS[d]}" + ("  (exported)" if d == chosen else ""), 26, True)
            for i, app in enumerate(sampled):
                full = compose(icons[(d, app)].bg, crops[("fg", d, app)])
                x0 = 40 + i * 730
                sh.text((x0, y0 + 50), APPS[app]["name"], 20, False, PALETTE["ember"])
                sh.paste(masked(visible(full), "circle", 200), (x0, y0 + 90))
                sh.paste(masked(visible(full), "squircle", 200), (x0 + 230, y0 + 90))
                sh.paste(masked(visible(full), "circle", 48), (x0 + 460, y0 + 166))
                sh.paste(masked(visible(full), "round20", 48), (x0 + 530, y0 + 166))
        p = BRAND / "previews" / "directions.png"
        sh.save(p)
        written.append(p)

    # Preview: masks, layers and themed icons for the exported direction.
    shapes = [("circle", "Circle"), ("squircle", "Squircle"), ("round20", "Rounded square"), ("teardrop", "Teardrop"), ("round30", "Google Play (30%)")]
    for app in targets:
        icon = icons[(chosen, app)]
        fg = crops[("fg", chosen, app)]
        full = compose(icon.bg, fg)
        sh = Sheet(1500, 940, font_dir)
        sh.text((40, 28), f"{APPS[app]['name']}: direction {chosen} ({DIRECTIONS[chosen]})", 34, True)
        sh.text((40, 76), "Launcher masks (adaptive icon, 72-unit visible area)", 22, True)
        for i, (kind, label) in enumerate(shapes):
            x0 = 40 + i * 290
            sh.paste(masked(visible(full), kind, 240), (x0, 120))
            sh.text((x0, 370), label, 20)
        sh.text((40, 430), "Layers on the 108-unit canvas (dashed: 66-unit safe zone)", 22, True)
        layer_bg = solid(icon.bg, 240)
        layer_fg = Image.new("RGBA", (240, 240), "#d9d4c7")
        layer_fg.alpha_composite(fg.resize((240, 240), Image.LANCZOS))
        for j, im in enumerate((layer_bg, layer_fg)):
            dd = ImageDraw.Draw(im)
            r = 240 * 33 / 108
            for k in range(0, 360, 10):
                dd.arc((120 - r, 120 - r, 120 + r, 120 + r), k, k + 5, fill=PALETTE["ember"], width=2)
            sh.paste(im, (40 + j * 290, 470))
        sh.text((40, 720), "Background", 20)
        sh.text((330, 720), "Foreground", 20)
        mono = crops[("mono", chosen, app)]
        for j, (bgc, fgc, label) in enumerate((("#dfe6d8", "#24402f", "Themed (light)"), ("#1f2b25", "#c4dcc5", "Themed (dark)"))):
            tile = Image.new("RGBA", (TILE, TILE), bgc)
            tile.alpha_composite(tint(mono, fgc))
            x0 = 620 + j * 290
            sh.paste(masked(visible(tile), "circle", 240), (x0, 470))
            sh.text((x0, 720), label, 20)
        sh.text((1200, 430), "Legacy icons, actual size", 22, True)
        x0 = 1200
        for dens in ("mdpi", "xhdpi", "xxxhdpi"):
            im = legacy(full, DENSITIES[dens], False)
            sh.paste(im, (x0, 470))
            x0 += DENSITIES[dens] + 16
        x0 = 1200
        for dens in ("mdpi", "xhdpi"):
            im = legacy(full, DENSITIES[dens], True)
            sh.paste(im, (x0, 680))
            x0 += DENSITIES[dens] + 16
        sh.text((40, 790), f"Store icon: play/icon-512.png (full square; Google Play rounds it). Feature graphic: play/feature-graphic.png (1024 x 500).", 18)
        sh.text((40, 830), f"Vector sources: brand/{app}/svg/. Android resources: brand/{app}/android/res/.", 18)
        p = BRAND / "previews" / f"masks-{app}.png"
        sh.save(p)
        written.append(p)

    if args.compare and args.compare_out:
        other = Image.open(args.compare).convert("RGBA")
        sh = Sheet(420 + 360 * len(targets), 420, font_dir)
        sh.text((40, 28), "Distinctness check: existing icon vs. new icons (circle mask, 240 px)", 26, True)
        sh.paste(masked(visible(other.resize((TILE, TILE), Image.LANCZOS)), "circle", 240), (40, 100))
        sh.text((40, 360), "Existing icon", 20)
        for i, app in enumerate(targets):
            full = compose(icons[(chosen, app)].bg, crops[("fg", chosen, app)])
            sh.paste(masked(visible(full), "circle", 240), (420 + i * 360, 100))
            sh.text((420 + i * 360, 360), APPS[app]["name"], 20)
        sh.save(args.compare_out)
        written.append(args.compare_out)

    print(f"Direction {chosen} ({DIRECTIONS[chosen]}) exported; font: {'Inter' if font_dir else 'system fallback'}")
    for p in written:
        try:
            print("  " + p.relative_to(ROOT).as_posix())
        except ValueError:
            print("  " + str(p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
