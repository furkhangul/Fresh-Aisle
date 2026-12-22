#!/bin/zsh
# Windowed screenshot batch for language QA. Opens a real window: run only with the owner's consent.
# usage: tools/qa/shots.sh <out_dir> [WxH] [ui_scale]
#   default 1600x900; for the small case use: tools/qa/shots.sh out/small 1280x720 1.5
# Writes <out_dir>/<lang>/NN_name.png for the 11 languages, then 2x2 contact sheets <out_dir>/sheets/<lang>_N.jpg
# (needs Python Pillow). Views: phone tabs, SupplyNet, price editor, day report, menu, settings (top and
# accessibility), pause, New Game, load, statistics, controls, credits, game over, tutorial arrows.
set -e
OUT=${1:?out dir}; RES=${2:-1600x900}; SCALE=${3:-}
cd "$(dirname "$0")/../.."
GODOT=${GODOT:-godot}
mkdir -p "$OUT/sheets"
for l in en tr de fr es it pt_BR ru ja zh_CN ko; do
  $GODOT --path . -- --autostart --lang=$l --shots="$OUT/$l" --uionly --res=$RES ${SCALE:+--uiscale=$SCALE} >/dev/null 2>&1
  python3 - "$OUT/$l" "$OUT/sheets/$l" <<'PY'
import sys,glob
from PIL import Image
d,out=sys.argv[1:3]
fs=sorted(glob.glob(d+"/*.png"))
for n in range(0,len(fs),4):
    sh=Image.new("RGB",(1600,900))
    for i,f in enumerate(fs[n:n+4]):
        sh.paste(Image.open(f).convert("RGB").resize((800,450)),((i%2)*800,(i//2)*450))
    sh.save(f"{out}_{n//4}.jpg",quality=78)
PY
  echo "done $l"
done
