# Dev log (append only)

## 2026-12-18 Claude — setup
Project skeleton, GDD, TECH contracts, task files, seed product catalogue (62 products). Godot 4.8 installed at ~/Applications/Godot.app.

## 2026-12-18 ChatGPT — CHATGPT-01

Generated and visually reviewed 27 sRGB PNGs in `assets/art/` on `chatgpt/art`. The set includes a transparent wordmark, app icon, ten signs, seven posters, three storefront backgrounds and five Steam review drafts. The final Steam capsules still need human artwork. `assets/art/MANIFEST.md` records the prompts, references, generator, dates and source and export dimensions. No external artwork was downloaded.

Pillow verified all dimensions, profiles and wordmark transparency. A clean, isolated Godot 4.8 import and texture load verified all 27 files at their expected dimensions. Ran all four TECH §9 commands in the worktree. The import reported missing autoloads and `scenes/main.tscn`, and the main scene could not boot. The branch lacks `tests/run_tests.gd` and `tools/validate_assets.gd`, so neither suite ran. Godot also lacked write access to its default user log. No game files were changed to work around those errors.

Git could not lock the linked worktree index. Commits used a temporary index, leaving the default index at the starting revision. Refresh just these paths with `git restore --staged -- assets/art docs/LOG.md` from a writable terminal before further staging in this worktree.
