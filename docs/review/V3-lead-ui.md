# V3 Lead-UI report

Branch `feat/lead-ui` (already merged with `feat/codex-sim` and `feat/agy-assets`).

## What changed
- `ui_kit.gd`: design system (spacing S1..S5, type scale T_*, card/chip/stat/progress/kv helpers, button kinds primary/secondary/danger/nav/icon, hover/pressed/focus states, themed sliders, popups, scrollbars). Fonts are persistent `FontVariation`s: Poppins with Noto fallbacks picked from `assets/fonts` (language-specific Han font first); switching language updates all labels live. Missing files are skipped.
- HUD: status card with OPEN/CLOSED chip, staff chips, promotion banner, loan reminder, achievement toast.
- Menu, pause, settings (Language, Interface: UI scale 80-150 %, speech-bubble subtitles, Sound, Game, Graphics), price editor, day report, payment panel redesigned.
- Phone: vertical device, nine tabs (Today, Stock, Prices, Staff, Promotions, Finance, Achievements, Reviews, News) wired to Staff, Promotions, Loan, Achievements.
- SupplyNet: department sidebar (built from the catalogue), search, sort (4), suggested order, Store expansion tab (Expansion autoload).
- Language: 11 languages in their own names, default from `OS.get_locale()`, saved as `lang`; `UIRoot.relocalize()` rebuilds open windows/menu live; HUD refreshes on `NOTIFICATION_TRANSLATION_CHANGED`.
- All strings in `scripts/ui/*` and `objectives.gd` use `tr()`. Static code uses `TranslationServer.translate("...")`; I extended `tools/i18n/extract.py` to recognise the `translate` token, and ran `--sync` (562 keys). `UIStrings.all_keys()` lists dynamic names (weather, departments, ledger lines, staff roles) so the extractor sees them.
- `UIData` is the only place that knows the optional autoload APIs.
- `Settings.subtitles()` is honoured by a one-line hook in `customer.gd say()`.
- Test locale: user arg `--pseudo` (locale `xx`, +40 % text, Cyrillic/Greek/CJK letters).
- `shot_tool.gd`: extra UI shots (phone tabs, settings, pause).

## Verification
- `--import`: 0 SCRIPT ERROR. `run_tests.gd`: 62/62. `--autostart --itest`: 100 checks, 0 failed (it clicks the new Staff tab and Hire).
- Screenshots in English and `--pseudo` checked: nothing overflows; long text wraps or ellipsizes (sidebar and tab labels have tooltips).

## Not done / notes
- `python3 tools/i18n/check.py` still reports untranslated entries (Phase B).
- Phase C: real-language overflow screens with the CJK fonts; pseudo CJK letters showed tofu only before the Noto files were merged.
- `Clock.format_date`, review and news text are Codex strings; they translate if keyed.
- Achievement/department SVG icons from agy are not used yet (text glyphs instead).
- Expansion tab and loan repay path not clicked in an itest.
