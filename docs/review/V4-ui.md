# V4 Lead-UI report

Branch `feat/v4-ui` (merged with `feat/v4-codex` and `main`).

## Rule change during the track
Windowed Godot runs were blocked part-way through, so **no screenshots exist** (`docs/media/i18n/` is not filled).
Instead: a headless layout checker and a ready-to-run screenshot batch (see below).

## What changed
- **P0 sleep fix** (R4 playtester): the fade/sleep tween lived in `PhoneApp`, which is freed when it closes, so the callback never ran. It now lives in `UIRoot.start_sleep()`. New itest step `_sleep_test` presses the real phone button and checks the day advances. The sleep and Statistics buttons are pinned under the scrolling Today summary (the new goals card pushed the sleep button out of reach).
- **P1 wrong-language prompt**: `Settings.load_all()` now runs first in `main._ready`, and `Interactable` prompts (bin, computer, till, spill) are stored as English and translated when shown. Other early-built strings: the three 3D sign labels in `store_builder.gd` and the till display still translate once at build (right at start-up now; they do not follow a live language switch).
- **P1 payment clicks**: card = Enter, Enter (or "Fill the total", OK); cash = "Suggest change", "Give change" (or Enter, Enter). Typing and counting denominations still work. The itest uses the short path, plus typing in the full-belt run.
- **Next goals** card on the phone Today screen (open first-day steps).
- **New Game window** (`new_game_screen.gd`): store name, Relaxed/Normal/Hard (start cash and bills shown), sandbox with start cash, 3 save slots with metadata and an overwrite warning/confirm. **Load window** for Continue (direct when one valid save). Uses `Sim.configure_new_game`, `SaveGame.slots()`.
- **Statistics** (`stats_screen.gd`, `ui_chart.gd`): daily/weekly, revenue+profit lines, customers bars, satisfaction line, waste bars, best-sellers bars, drawn in `Control._draw`, series differ by marker and dash too. Opens from pause, the phone Today tab and the game-over window.
- **Bankruptcy**: warning toast on `Stats.bankruptcy_warning`, game-over summary window (new store / statistics / main menu) on `Stats.game_over` and when a bankrupt save is loaded.
- **Tutorial overlay** (`tutorial_overlay.gd`): tip card + bobbing arrow at the case, matching shelf, bin, till, computer; edge arrows when off-screen; F1 hides; Settings toggle. Replaces the toast chain in `main.gd`.
- **Gamepad**: new windows focus their first button, B closes the top window, LB/RB flip phone apps, D-pad/stick use built-in focus navigation. Not tested on hardware.
- **Accessibility** (Settings > Accessibility): text size (x1.0/1.15/1.3 on top of UI scale), colour-blind palette (`UIKit.good()/bad()/series_color()`, Okabe-Ito), reduce motion (`Settings.reduced_motion()`: no fades, no menu camera sway, static tutorial arrow; the world track can read it for camera bob).
- **Controls reference** (`controls_screen.gd`) from pause and Settings: click an action, press a key; conflicts swap; saved as `keys` in settings.cfg; reset button; mouse, gamepad and photo-mode (F2) rows. **Credits** now list all 11 languages. Pause shows a photo-mode tip.
- HUD: staff chips wrap under the status card; the bottom hint is one line. Stat tile captions wrap. Tofu fixes: `✕` -> `×`, `☾` dropped (no font has them). zh_CN: replaced 冰淇淋/焗/沐浴 by characters the bundled SC font has.
- i18n: 94 new strings translated in all 10 languages; `check.py` shows 0 untranslated (733 entries).

## Headless layout QA (no window)
`godot --headless --path . -- --autostart --layout [--uiscale=1.5] [--langs=de,ja]` opens 25 windows x 11 languages and reports truncated text, undersized controls, off-screen controls and glyphs no font has (`scripts/game/layout_tool.gd`, extends the shot tool; report in `user://layout_report.txt`, settings are restored afterwards).
Result at scale 1.0 and 1.5 (logical 1280x720 worst case): 0 clipped/undersized/off-screen after the fixes; remaining lines are 14 zh_CN tofu characters.
**Not fixable here:** the bundled `NotoSansSC` is a common-character subset and lacks 莓 (berries), 橄榄 (olive), 鳕 (cod) used in product names. Needs a fuller SC font (agy/assets).

## Screenshot batch for later (needs a window and the owner's consent)
`tools/qa/shots.sh <out> [1600x900|1280x720] [ui_scale]` renders all 11 languages (`--uionly --res=WxH --uiscale=`), then builds 2x2 JPEG contact sheets; copy the best to `docs/media/i18n/`. ShotTool views added: New Game, Load, Statistics (sample data), weekly, Controls, Settings bottom, Credits, Game over, Tutorial, full Pause.

## Verification (headless)
import 0 SCRIPT ERROR; `run_tests.gd` 86/86; `--itest` 106 checks 0 failed; `--wtest` 24/0; `--bot --days=7` 7 reports; `validate_assets` 0 errors; `i18n/check.py` 0 untranslated.

## Not done
- No screenshots / contact sheets under `docs/media/i18n/`; visual QA of the new windows is unreviewed by eye.
- Gamepad right-stick look and HUD gamepad glyphs (player/HUD hints still show keyboard keys); not tested with a pad.
- Photo mode itself is the world track's; the controls screen reads `photo_mode` if defined, else shows F2.
- Store name is saved/exposed by Codex (`Sim.store_name`) but not yet shown on the HUD or fascia.
- 3D sign labels do not re-translate on live language change.
