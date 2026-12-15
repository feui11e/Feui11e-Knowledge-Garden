#!/usr/bin/env python3
"""把霞鹜文楷裁剪成只含本站用字的 woff2 子集。

用法:
    uv run --with fonttools --with brotli python scripts/subset_fonts.py
    uv run --with fonttools --with brotli python scripts/subset_fonts.py --common

--common: 额外带上 GB2312 一级常用字（3755 个），站点大量扩写时更稳，体积约 1.8MB。

原理: 扫描 content/**/*.md 与已构建的 public/**/*.html（含 Quartz 界面文案），
取所有出现过的字符，裁剪 LXGWWenKai-Regular 与 LXGWWenKaiScreen 两个字体。
Regular → font-weight 400，Screen → 700（这就是作者推荐的"加粗用屏幕版"）。
"""

import argparse
import glob
import os
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "quartz", "static", "fonts")

DEFAULT_SRC = [
    os.path.join(os.path.expanduser("~"), "Downloads", "lxgw-fonts"),
    r"D:\Downloads\lxgw-fonts",
]

REGULAR = "LXGWWenKai-Regular.ttf"
SCREEN = "LXGWWenKaiScreen.ttf"

# 排版必需的兜底字符：ASCII、中英标点、全角空格
BASE = set(chr(i) for i in range(32, 127))
EXTRA = set(
    "，。、；：？！“”‘’（）【】《》〈〉「」『』…—～·￥％＃＠＆＊＋－＝／＼｜＾｀｛｝［］＜＞　"
    "・─━│┃┄┅┆┇┈┉┊┋　’‘“”"
)


def find_src(explicit: str | None) -> str:
    candidates = [explicit] if explicit else []
    candidates += [os.environ.get("LXGW_SRC", ""), *DEFAULT_SRC]
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, REGULAR)):
            return c
    sys.exit(
        "找不到源字体。请用 --src 指定含 %s 的目录，"
        "或从 https://github.com/lxgw/LxgwWenKai/releases 下载。" % REGULAR
    )


def collect_chars() -> set[str]:
    chars: set[str] = set()
    patterns = (
        "content/**/*.md",
        "content/**/*.canvas",
        "public/**/*.html",
        # 界面文案（搜索、标签、返回等）来自 Quartz 的本地化文件，
        # 这样在首次构建之前跑脚本也不会漏字
        "quartz/i18n/locales/zh-CN.ts",
        "quartz/i18n/locales/en-US.ts",
    )
    for pattern in patterns:
        for path in glob.glob(os.path.join(ROOT, pattern), recursive=True):
            try:
                with open(path, encoding="utf-8", errors="ignore") as fh:
                    chars |= set(fh.read())
            except OSError:
                pass
    return chars


def gb2312_level1() -> set[str]:
    out = set()
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            try:
                out.add(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return out


def build(charset: set[str], src_font: str, out_path: str) -> int:
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    opts.hinting = False
    opts.desubroutinize = True

    font = TTFont(src_font)
    sub = subset.Subsetter(options=opts)
    sub.populate(text="".join(sorted(charset)))
    sub.subset(font)
    font.flavor = "woff2"
    font.save(out_path)
    font.close()
    return os.path.getsize(out_path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="含 LXGWWenKai-Regular.ttf 的目录")
    ap.add_argument("--common", action="store_true", help="额外带上 GB2312 一级常用字")
    args = ap.parse_args()

    src = find_src(args.src)
    charset = collect_chars() | BASE | EXTRA
    site_cjk = len([c for c in charset if "\u4e00" <= c <= "\u9fff"])
    if args.common:
        charset |= gb2312_level1()

    os.makedirs(OUT_DIR, exist_ok=True)
    total = 0
    for ttf, name, weight in ((REGULAR, "lxgw-wenkai-regular.woff2", 400),
                              (SCREEN, "lxgw-wenkai-screen.woff2", 700)):
        src_font = os.path.join(src, ttf)
        out = os.path.join(OUT_DIR, name)
        size = build(charset, src_font, out)
        total += size
        print(f"  {name:<28} {size/1024:8.1f} KB  (weight {weight})")

    print(f"字符集: {len(charset)} 个（站点自带汉字 {site_cjk} 个"
          f"{'，+一级常用字' if args.common else ''}）")
    print(f"合计: {total/1024/1024:.2f} MB  →  {os.path.relpath(OUT_DIR, ROOT)}")


if __name__ == "__main__":
    main()