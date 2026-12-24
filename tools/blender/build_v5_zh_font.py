#!/usr/bin/env python3
"""Build fuller subsetted NotoSansSC-{Regular,Bold}.otf fonts for Fresh Aisle V5.

Includes:
  - All 6,763 GB2312 Level 1 + Level 2 hanzi (covers 莓, 橄, 榄, 鳕, 呃, 嗯, etc.)
  - Every non-ASCII character appearing in i18n/zh_CN.po (including −, ☾, etc.)
  - Curated food, grocery, produce, seafood, bakery, beverage, household, and UI hanzi
  - Standard ASCII, Latin-1, General Punctuation, Currency, Arrows/Math/Shapes/Dingbats,
    CJK Symbols & Punctuation, and Halfwidth/Fullwidth forms.

Source fonts (SIL OFL 1.1, Google & Adobe):
  https://github.com/notofonts/noto-cjk/tree/main/Sans/OTF/SimplifiedChinese

Run:
  python3 tools/blender/build_v5_zh_font.py
"""

from __future__ import annotations

import pathlib
import re
from fontTools import subset
from fontTools.ttLib import TTFont

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC_DIR = pathlib.Path("/tmp/fa_v5_fonts")
OUT_DIR = REPO_ROOT / "assets" / "fonts"
PO_PATH = REPO_ROOT / "i18n" / "zh_CN.po"

# Extra food, supermarket, packaging, seasonal, and conversational hanzi
EXTRA_FOOD_AND_UI = (
    # Berries & fruits
    "莓蓝草蔓覆盆树黑红白桑杨醋栗橄榄椰牛油鳄梨猕猴桃榴莲柚柠檬青柠橙橘柑桔"
    "葡萄提子樱桃荔枝龙眼芒果木瓜百香果菠萝凤梨西瓜哈密瓜蜜瓜甜瓜桃李杏梅枣柿"
    "石榴无花果山楂枇杷梨苹果香蕉芭蕉火龙果椰子"
    # Seafood & meat
    "鳕鲑鳗鲈鲷鲐鲭秋刀吞拿三文鱼金枪鱼带鱼黄花鱼鲫鲤草青鲢鳙鲳比目沙丁"
    "虾蟹贝蛎蛤蚝螺鱿墨章鲍参翅扇贝牡蛎淡菜贻贝牛羊猪鸡鸭鹅火鸡培根香肠腊肠"
    "火腿肉排牛排肋排里脊五花绞肉肉丸"
    # Produce & veggies
    "芦笋菠菜生菜油麦菜茼蒿韭菜芥兰西兰花菜花包菜甘蓝羽衣甘蓝紫甘蓝芹菜"
    "番茄西红柿黄瓜丝瓜冬瓜南瓜西葫芦苦瓜茄子青椒彩椒辣椒灯笼椒小米辣"
    "洋葱大葱小葱蒜头生姜土豆马铃薯红薯紫薯地瓜山药芋头莲藕萝卜胡萝卜白萝卜"
    "蘑菇香菇平菇金针菇杏鲍菇口蘑木耳银耳竹笋豌豆毛豆四季豆豆角秋葵玉米"
    # Dairy, bakery & breakfast
    "奶酪芝士黄油淡奶油鲜奶油酸奶炼乳奶粉豆奶燕麦奶椰奶杏仁奶蛋黄蛋白鸡蛋鸭蛋鹌鹑蛋"
    "吐司法棍牛角可颂贝果麦芬松饼华夫曲奇饼干蛋糕慕斯提拉米苏布丁蛋挞派"
    "泡芙马卡龙甜甜圈薄饼煎饼麦片谷物格兰诺拉粥面粉酵母苏打"
    # Drinks & coffee
    "拿铁卡布奇诺摩卡美式浓缩意式玛奇朵抹茶乌龙普洱铁观音碧螺春红茶绿茶花茶"
    "果汁汽水可乐雪碧苏打水气泡水矿泉水纯净水椰子水运动饮料能量饮料啤酒红酒白酒清酒威士忌"
    # Pantry, spices & condiments
    "橄榄油菜籽油花生油葵花籽油玉米油香油芝麻油黄油酱油生抽老抽蚝油鱼露"
    "米醋陈醋果醋香醋料酒味淋味精鸡精白糖红糖冰糖黑糖蜂蜜枫糖果酱花生酱"
    "芥末辣椒酱番茄酱沙拉酱蛋黄酱豆瓣酱甜面酱咖喱孜然八角桂皮花椒胡椒"
    "迷迭香百里香罗勒牛至月桂叶肉桂丁香姜黄蒜粉洋葱粉芝麻核桃杏仁腰果开心果"
    "夏威夷果榛子松子栗子花生瓜子南瓜子葵花子枸杞葡萄干蔓越莓干无花果干"
    "意面通心粉意大利面拉面乌冬荞麦面米粉河粉粉丝挂面饺子馄饨汤圆年糕豆腐豆皮腐竹"
    "披萨汉堡薯条鸡块寿司饭团三明治沙拉汤罐头"
    # Cooking & texture words
    "卤熏烤焗焖炖腌渍焙烘煎炒炸蒸煮涮拌酥脆嫩滑糯醇香甜酸苦辣咸鲜淡浓郁爽"
    # Household & retail
    "皂香皂肥皂洗洁精洗衣液洗衣粉柔顺剂漂白剂消毒液洁厕灵纸巾抽纸卷纸湿巾"
    "厨纸厨房纸保鲜膜保鲜袋锡纸垃圾袋海绵抹布刷子拖把扫把簸箕电池灯泡"
    "牙膏牙刷漱口水洗发水护发素沐浴露洗手液洗面奶棉签创可贴尿布奶粉猫粮狗粮"
    # UI, V5 features & casual words
    "嗯呃啊呀呢吧嘛哦嘿哇啦喔咯哟嗨呗勋徽奖章成就挑战任务目标进度连胜"
    "愿望心愿清单精选亮点提醒警告低库存补货一键重购建议定价推荐促销折扣"
    "酷暑寒潮晴阴雨雪雾风"
)


def collect_codepoints() -> set[int]:
    cps: set[int] = set()

    # ASCII + Latin-1
    cps.update(range(0x0020, 0x007F))
    cps.update(range(0x00A0, 0x0100))

    # Punctuation, Currency, Arrows, Math, Box/Shapes, Misc Symbols, Dingbats
    for lo, hi in (
        (0x2000, 0x2070),
        (0x20A0, 0x20D0),
        (0x2190, 0x2300),
        (0x25A0, 0x27C0),
        (0x3000, 0x3040),
        (0xFF00, 0xFFF0),
    ):
        cps.update(range(lo, hi))

    # Full GB2312 hanzi set (Level 1 + Level 2: 0xB0..0xF7 x 0xA1..0xFE)
    for lead in range(0xB0, 0xF8):
        for trail in range(0xA1, 0xFF):
            try:
                ch = bytes([lead, trail]).decode("gb2312")
                if len(ch) == 1:
                    cps.add(ord(ch))
            except UnicodeDecodeError:
                pass

    # Curated food/retail/UI hanzi
    for ch in EXTRA_FOOD_AND_UI:
        if not ch.isspace():
            cps.add(ord(ch))

    # Every non-ASCII character currently in i18n/zh_CN.po msgstr lines
    if PO_PATH.exists():
        po_text = PO_PATH.read_text(encoding="utf-8")
        in_msgstr = False
        for line in po_text.splitlines():
            if line.startswith("msgstr"):
                in_msgstr = True
            elif line.startswith("msgid") or line.startswith("#"):
                in_msgstr = False
            if in_msgstr:
                for quoted in re.findall(r'"((?:\\.|[^"\\])*)"', line):
                    for ch in quoted:
                        if ord(ch) > 127:
                            cps.add(ord(ch))

    return cps


def subset_font(src: pathlib.Path, dst: pathlib.Path, cps: set[int]) -> tuple[int, int]:
    opts = subset.Options()
    opts.flavor = None
    opts.desubroutinize = False  # Keep CFF subroutines for compact OTF size
    opts.drop_tables += ["DSIG"]
    opts.layout_features = ["kern", "mark", "mkmk", "palt", "vert", "vrt2"]
    opts.notdef_glyph = True
    opts.notdef_outline = True
    opts.recommended_glyphs = True
    opts.name_IDs = ["*"]

    font = TTFont(str(src))
    subsetter = subset.Subsetter(options=opts)
    subsetter.populate(unicodes=sorted(cps))
    subsetter.subset(font)
    font.save(str(dst))

    check = TTFont(str(dst))
    return dst.stat().st_size, len(check.getGlyphOrder())


def verify_font(src: pathlib.Path, dst: pathlib.Path, po_chars: set[str], req_words: list[str]) -> None:
    src_cmap = TTFont(str(src)).getBestCmap()
    font = TTFont(str(dst))
    cmap = font.getBestCmap()
    missing_po = sorted(ch for ch in po_chars if ord(ch) not in cmap)
    missing_po_in_src = [ch for ch in missing_po if ord(ch) not in src_cmap]
    missing_po_dropped = [ch for ch in missing_po if ord(ch) in src_cmap]
    missing_req = sorted({ch for w in req_words for ch in w if ord(ch) not in cmap})
    missing_req_dropped = [ch for ch in missing_req if ord(ch) in src_cmap]
    print(f"  Verify {dst.name}: size={dst.stat().st_size:,} B, glyphs={len(font.getGlyphOrder())}, "
          f"missing_po_dropped={len(missing_po_dropped)}, absent_from_upstream={''.join(missing_po_in_src) or 'none'}, "
          f"missing_req_dropped={len(missing_req_dropped)}")
    if missing_po_dropped:
        raise RuntimeError(f"{dst.name} dropped zh_CN.po chars present in source: {''.join(missing_po_dropped)}")
    if missing_req_dropped:
        raise RuntimeError(f"{dst.name} dropped required chars present in source: {''.join(missing_req_dropped)}")


def main() -> None:
    cps = collect_codepoints()
    print(f"Target Unicode set: {len(cps):,} codepoints (GB2312 L1+L2 + food/UI + zh_CN.po + symbols)")

    po_chars: set[str] = set()
    po_text = PO_PATH.read_text(encoding="utf-8")
    in_msgstr = False
    for line in po_text.splitlines():
        if line.startswith("msgstr"):
            in_msgstr = True
        elif line.startswith("msgid") or line.startswith("#"):
            in_msgstr = False
        if in_msgstr:
            for quoted in re.findall(r'"((?:\\.|[^"\\])*)"', line):
                for ch in quoted:
                    if ord(ch) > 127:
                        po_chars.add(ch)

    req_words = [
        "莓", "蓝莓", "草莓", "蔓越莓", "覆盆子",
        "橄榄", "橄榄油", "鳕鱼", "三文鱼", "金枪鱼",
        "鳄梨", "牛油果", "猕猴桃", "榴莲", "芦笋", "菠菜",
        "芝士", "奶酪", "酸奶", "拿铁", "抹茶", "咖喱",
        "吐司", "可颂", "贝果", "曲奇", "华夫", "布丁",
        "芥末", "蚝油", "孜然", "嗯", "呃", "−", "★", "☆", "✓",
    ]

    for src_name, dst_name in (
        ("NotoSansCJKsc-Regular.otf", "NotoSansSC-Regular.otf"),
        ("NotoSansCJKsc-Bold.otf", "NotoSansSC-Bold.otf"),
    ):
        src = SRC_DIR / src_name
        dst = OUT_DIR / dst_name
        if not src.exists() or src.stat().st_size < 5_000_000:
            raise FileNotFoundError(f"Missing source font: {src}")
        size_b, n_glyphs = subset_font(src, dst, cps)
        print(f"Built {dst.relative_to(REPO_ROOT)}: {size_b / 1048576:.2f} MB ({n_glyphs:,} glyphs)")
        verify_font(src, dst, po_chars, req_words)


if __name__ == "__main__":
    main()
