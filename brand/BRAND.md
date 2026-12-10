# Jigfinch brand assets

App icons, store graphics, and the color and type rules for Jigfinch Alarm, Jigfinch Automations, Jigfinch Fourge and the Jigfinch company mark. Everything here comes from one script, `brand/tools/build_icons.py`. Edit the script and re-export; don't edit the outputs by hand.

## Icon directions

| Direction | Idea | Status |
| --- | --- | --- |
| A, Perch | A round finch on a perch. The wing carries the app's mark: clock hands for Alarm, a run chevron pair (`>>`) for Automations, four cards in a 2 x 2 grid (the game's table) for Fourge. The company mark is the plain finch. | Exported |
| B, J-dial | A J monogram, inside a dial for Alarm and next to three steps for Automations. | Sample only |
| C, Dial-eye | A large finch head whose eye is a clock face (Alarm) or a run chevron (Automations). | Sample only |

Fourge was added after direction A was chosen and is drawn in direction A only. Samples of all three directions for Alarm and Automations are in `directions/`, and `previews/directions.png` shows them side by side. `previews/masks-alarm.png`, `previews/masks-automations.png` and `previews/masks-fourge.png` show the exported direction under circle, squircle, rounded-square, teardrop and Google Play masks, as themed icons, and as legacy icons at real size.

To switch direction, re-export with `--direction` (see "Re-export" below). Every file listed under "Files" is rewritten. Nothing else changes.

## Color

| Name | Hex | Use |
| --- | --- | --- |
| Pine | `#163a31` | Automations icon background, the company mark, dark sections of the site. Glyph color on the Alarm icon. |
| Gold | `#f2b632` | Alarm icon background, glyph color on the Automations icon and company mark, the site's primary buttons. |
| Paper | `#faf7f0` | Site background, light surfaces. |
| Ink | `#17302a` | Body text on Paper and Gold. |
| On-pine | `#f4f1e6` | Text on Pine. |
| Ember | `#a9431f` | Fourge icon background. On the site: accent and focus outline on light backgrounds, used sparingly. |

Each app has one fixed pairing: Alarm is a Pine glyph on Gold, Automations and the company mark are a Gold glyph on Pine, and Fourge is a Paper glyph on Ember (Paper text on Ember in its feature graphic). Keep the pairing when the icon appears next to its name, in store graphics and on the site.

Contrast (WCAG 2.x): Pine on Gold 6.8:1, Ink on Gold 7.7:1, Ink on Paper 13.2:1, On-pine on Pine 11.0:1, Ember on Paper and Paper on Ember 5.6:1. Gold on Paper is only 1.7:1, so never use Gold for text or thin lines on a light background.

The site's own tones (muted text, lines, chips, dark mode) are defined at the top of `site/assets/site.css`.

## Type

- Store graphics and other raster artwork use **Inter**: SemiBold (600) for names, Regular (400) for taglines. Inter is under the SIL Open Font License 1.1. The font files are not kept in this repository. Install Inter, or point the script at a folder that holds `Inter-Regular.otf` and `Inter-SemiBold.otf` (`.ttf` works too, and so do the Android names `inter_regular.ttf` and `inter_semibold.ttf`, so an app's `res/font` folder can be used). Without them the script falls back to the system UI font, and the store graphics should not be published that way.
- The website loads no web fonts. It uses Inter only if the visitor already has it installed; otherwise it uses the system UI font (Segoe UI, San Francisco, Roboto).
- Write the product names in full: "Jigfinch Alarm", "Jigfinch Automations", "Jigfinch Fourge". The company is "Jigfinch".

## Icon construction

- Each icon is drawn on the 108 x 108 adaptive-icon canvas. Launchers show the middle 72 units, and the foreground stays inside the 66-unit safe circle so every mask keeps all of it.
- Shapes are filled paths only, with no strokes or gradients. The SVG sources and the Android vector drawables therefore render the same.
- The monochrome layer (Android 13+ themed icons) is the foreground shapes in a single color. The launcher tints it.
- The legacy PNGs (`mipmap-*dpi`) are for Android 7.1 and below: the square icon has rounded corners, and the round icon is a circle.
- The store icon is the full 512 x 512 square with no rounding or shadow; Google Play adds both. It is a 32-bit PNG with alpha, as Play requires.
- The feature graphic is 1024 x 500, a 24-bit PNG with no alpha. Its SVG is the editable template: keep text between x = 80 and x = 944.

## Files

For each app (`alarm/`, `automations/`, `fourge/`):

| Path | What it is |
| --- | --- |
| `svg/icon.svg` | Full icon, background and foreground, on the 108-unit canvas |
| `svg/ic_launcher_background.svg`, `svg/ic_launcher_foreground.svg`, `svg/ic_launcher_monochrome.svg` | Adaptive-icon layers as SVG |
| `android/res/drawable/ic_launcher_background.xml`, `ic_launcher_foreground.xml`, `ic_launcher_monochrome.xml` | The same layers as Android vector drawables |
| `android/res/mipmap-anydpi-v26/ic_launcher.xml`, `ic_launcher_round.xml` | Adaptive icon (background, foreground, monochrome) |
| `android/res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/ic_launcher.png`, `ic_launcher_round.png` | Legacy icons, 48 to 192 px |
| `play/icon-512.png` | Google Play store icon |
| `play/feature-graphic.svg`, `play/feature-graphic.png` | Google Play feature graphic: editable template and export |

The script also writes the site's copies: `site/assets/icon-alarm.png`, `site/assets/icon-automations.png` (192 px), `site/assets/apple-touch-icon.png` (180 px) and `site/assets/mark.svg`. To leave the site alone, add `--no-site`.

## Using the icons in an app

1. Copy everything under `brand/<app>/android/res/` into the app module's `src/main/res/`, keeping the folder names.
2. Delete any other `ic_launcher` or `ic_launcher_round` resource in the module: template `.webp` files, or a PNG in a folder with a qualifier such as `-night`. A night-qualified PNG outranks `mipmap-anydpi-v26`, so the new adaptive icon would not show in dark mode.
3. In `AndroidManifest.xml` set `android:icon="@mipmap/ic_launcher"` and `android:roundIcon="@mipmap/ic_launcher_round"`.
4. If the app's minimum SDK is 26 or higher, the `mipmap-*dpi` PNGs can be left out.
5. In Google Play Console, upload `brand/<app>/play/icon-512.png` as the app icon and `brand/<app>/play/feature-graphic.png` as the feature graphic.

## Re-export

```
python brand/tools/build_icons.py --font-dir <folder with the Inter .otf files>
python brand/tools/build_icons.py --direction C --font-dir <folder>
python brand/tools/build_icons.py --app fourge --no-site --font-dir ../Jigfinch-Make24/app/src/main/res/font
```

`--app <name>` exports one app and leaves the direction samples, the company mark and the other apps untouched. The font folder can also be set with the `JIGFINCH_FONT_DIR` environment variable. The script needs Python 3.10 or later with Pillow, and Microsoft Edge or Google Chrome, which renders the PNGs headlessly. `--compare <png> --compare-out <png>` adds a sheet that sets another icon next to the new ones, for checking that they look different.
