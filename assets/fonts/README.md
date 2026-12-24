# Game Fonts (`assets/fonts/`)

All fonts in this directory are licensed under the **SIL Open Font License 1.1**:
- **Poppins** (`Poppins-*.ttf`) — licence in `OFL.txt`
- **Noto Sans & Noto Sans CJK** (`NotoSans-*.ttf`, `NotoSansJP-*.otf`, `NotoSansSC-*.otf`, `NotoSansKR-*.otf`) — licence in `OFL-Noto.txt`

The Noto Sans fonts are subsetted with `fontTools` to keep the total `assets/fonts/` footprint compact (**8.7 MB** total, target < 25 MB) while covering all 11 supported game languages plus Greek and currency/UI symbols.

## Language-to-Font Mapping

| Locale | Language | Regular Font | Bold Font | Notes |
|---|---|---|---|---|
| `en` | English | `Poppins-Regular.ttf` (fallback: `NotoSans-Regular.ttf`) | `Poppins-Bold.ttf` / `Poppins-SemiBold.ttf` | Latin headings/UI use Poppins |
| `tr` | Türkçe | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Covers `ğ Ğ ş Ş ı İ ç Ç ö Ö ü Ü` and `₺` |
| `de` | Deutsch | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Covers `ä ö ü Ä Ö Ü ß` and `€` |
| `fr` | Français | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Covers French accents, `œ æ` and `€` |
| `es` | Español | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Covers `ñ ¡ ¿` accents and `€` |
| `it` | Italiano | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Covers Italian accents and `€` |
| `pt_BR` | Português (BR) | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Covers `ã õ ç â ê ô` accents |
| `ru` | Русский | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Full Cyrillic (`U+0400–04FF`) and `₽` |
| `el` | Ελληνικά | `NotoSans-Regular.ttf` | `NotoSans-Bold.ttf` | Full Greek (`U+0370–03FF`) and `€` |
| `ja` | 日本語 | `NotoSansJP-Regular.otf` | `NotoSansJP-Bold.otf` | Hiragana, Katakana, JIS X 0208 Level 1 kanji, CJK punctuation |
| `zh_CN` | 简体中文 | `NotoSansSC-Regular.otf` | `NotoSansSC-Bold.otf` | Full GB2312 Level 1 + Level 2 (6,764 hanzi), food/retail vocabulary, CJK punctuation |
| `ko` | 한국어 | `NotoSansKR-Regular.otf` | `NotoSansKR-Bold.otf` | Hangul Compatibility Jamo, KS X 1001 (2,350 syllables) |

## Recommended Godot Fallback Chain

To guarantee every script and UI symbol (including `★`, `☆`, `✓`, `€`, `₺`, `₽`, `₩`, `£`, `¥`) renders with zero missing glyphs, configure `FontFile.fallbacks` in `UIKit` as:

- **Regular:** `Poppins-Regular.ttf` → `NotoSans-Regular.ttf` → `NotoSansJP-Regular.otf` → `NotoSansSC-Regular.otf` → `NotoSansKR-Regular.otf`
- **Bold:** `Poppins-SemiBold.ttf` (or `Poppins-Bold.ttf`) → `NotoSans-Bold.ttf` → `NotoSansJP-Bold.otf` → `NotoSansSC-Bold.otf` → `NotoSansKR-Bold.otf`

When the active locale is `ja`, `zh_CN`, or `ko`, place the matching CJK font first (ahead of the other CJK fonts) so locale-specific Han glyph forms are preferred.

> **Note:** `★`, `☆`, and `✓` are provided by `NotoSansJP`, `NotoSansSC`, and `NotoSansKR`. Currency glyphs `€`, `₺`, `₽`, `₩`, `£`, `¥` are provided by `NotoSans-Regular.ttf` / `NotoSans-Bold.ttf`.

## File Inventory & Subsetted Ranges

| File | Size | Glyphs | Subsetted Unicode Ranges |
|---|---:|---:|---|
| `NotoSans-Regular.ttf` | 223.5 KB (228,832 B) | 1,713 | Basic Latin & Latin-1 (`U+0020–00FF`), Latin Ext-A/B (`U+0100–024F`), Greek (`U+0370–03FF`), Cyrillic (`U+0400–04FF`), Latin Ext Additional (`U+1E00–1EFF`), Punctuation (`U+2000–206F`), Currency (`U+20A0–20CF`), Arrows/Shapes/Dingbats (`U+2190–21FF`, `U+25A0–27BF`) |
| `NotoSans-Bold.ttf` | 224.3 KB (229,688 B) | 1,713 | Same as `NotoSans-Regular.ttf` |
| `NotoSansJP-Regular.otf` | 1.65 MB (1,727,136 B) | 8,413 | Common ASCII/symbols, CJK Symbols (`U+3000–303F`), Hiragana (`U+3040–309F`), Katakana (`U+30A0–30FF`, `U+31F0–31FF`), Halfwidth/Fullwidth (`U+FF00–FFEF`), JIS X 0208 Level 1 kanji + retail UI kanji |
| `NotoSansJP-Bold.otf` | 1.66 MB (1,736,596 B) | 8,413 | Same as `NotoSansJP-Regular.otf` |
| `NotoSansSC-Regular.otf` | 1.77 MB (1,860,472 B) | 7,536 | ASCII/Latin-1, Punctuation/Currency/Shapes/Symbols, CJK Symbols (`U+3000–303F`), Halfwidth/Fullwidth (`U+FF00–FFEF`), full GB2312 Level 1 + Level 2 (6,764 hanzi) + curated food/retail hanzi + `i18n/zh_CN.po` (rebuilt in V5 via `tools/blender/build_v5_zh_font.py`) |
| `NotoSansSC-Bold.otf` | 1.81 MB (1,897,912 B) | 7,536 | Same as `NotoSansSC-Regular.otf` |
| `NotoSansKR-Regular.otf` | 353.7 KB (362,184 B) | 3,374 | Common ASCII/symbols, CJK Symbols (`U+3000–303F`), Halfwidth/Fullwidth (`U+FF00–FFEF`), Hangul Compatibility Jamo (`U+3130–318F`), KS X 1001 syllables + retail UI Hangul |
| `NotoSansKR-Bold.otf` | 354.7 KB (363,168 B) | 3,374 | Same as `NotoSansKR-Regular.otf` |
| `Poppins-Regular.ttf` | 156.6 KB | — | Existing English/Latin UI font (unchanged) |
| `Poppins-SemiBold.ttf` | 153.6 KB | — | Existing English/Latin UI font (unchanged) |
| `Poppins-Bold.ttf` | 152.3 KB | — | Existing English/Latin UI font (unchanged) |
| `Poppins-ExtraBold.ttf` | 151.2 KB | — | Existing English/Latin UI font (unchanged) |
| `OFL.txt` | 4.3 KB | — | Poppins SIL Open Font License 1.1 |
| `OFL-Noto.txt` | 4.2 KB | — | Noto Sans & CJK SIL Open Font License 1.1 |
