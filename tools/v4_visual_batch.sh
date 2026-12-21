#!/bin/sh
# V4 world: visual check and frame-time batch. WINDOWED: it takes over the screen, so run it only
# with the user's consent (the godot wrapper needs FA_ALLOW_WINDOW=1 for windowed runs).
#   tools/v4_visual_batch.sh <out-dir>
# Writes shots (views 01..44 incl. shafts, wet street, trolley, decor, season) and perf_q{0..3}.txt
# (frame ms, fps, GPU ms per view for each graphics tier at 1080p). Look at the PNGs before merging.
set -e
OUT="${1:?output dir}"
mkdir -p "$OUT"
GODOT="${GODOT:-$HOME/.local/bin/godot}"
"$GODOT" --path . --resolution 1600x900 -- --autostart --shots="$OUT/shots"
for q in 3 0 1 2; do
  "$GODOT" --path . --resolution 1920x1080 -- --autostart --perf="$OUT/perf_q$q.txt" --quality=$q
done
cat "$OUT"/perf_q*.txt
