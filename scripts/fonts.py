#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字体子集化：把全量字体裁成「这本书实际用到的字」。

为什么需要：
- 思源宋体全量 14MB，直接内嵌进每本书不现实
- 按实际用字子集化后通常每本 < 300KB，且 PDF 里每个字都是嵌入的

字体分工：
- 中文正文  Noto Serif SC（思源宋体）
- 拉丁正文  Source Serif 4（与思源宋体同属 Adobe Source 家族，中西混排协调）
- 无衬线    Inter（拉丁）+ 系统 PingFang / Noto Sans SC
- 等宽      JetBrains Mono
- 数学      KaTeX 自带（Computer Modern 系），不需子集化

用法:
    python3 fonts.py <project_dir> [--force]
"""
import os
import sys
import glob
import hashlib
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ASSETS_DIR  # noqa: E402

FONT_DIR = os.path.join(ASSETS_DIR, "fonts")

# 字体家族 → @font-face 里用的名字
FAMILY = {
    "NotoSerifSC": "Noto Serif SC",
    "NotoSansSC": "Noto Sans SC",
    "SourceSerif4": "Source Serif 4",
    "Inter": "Inter",
    "JetBrainsMono": "JetBrains Mono",
}

# 每个家族要生成哪些字重：家族 → [(字重, 文件名后缀)]
WEIGHTS = {
    "NotoSerifSC": [(400, "Regular"), (700, "Bold")],
    "NotoSansSC": [(400, "Regular"), (700, "Bold")],
    "SourceSerif4": [(400, "Regular"), (700, "Bold")],
    "Inter": [(400, "Regular"), (600, "SemiBold")],
    "JetBrainsMono": [(400, "Regular"), (700, "Bold")],
}

# 始终保留的基础字符
BASE = (
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    " .,:;!?()[]{}<>\"'`~@#$%^&*-_=+|\\/"
    "，。、；：？！（）【】《》“”‘’—…·「」『』〈〉～￥°±×÷→←↑↓≈≠≤≥∝∑∫√∞"
    "αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ"
)


def font_rule(key, weight, filename, fmt):
    return ("@font-face{font-family:'%s';font-style:normal;font-weight:%d;"
            "font-display:block;src:url('%s') format('%s');}"
            % (FAMILY[key], weight, filename, fmt))


# ---------------------------------------------------------------- 收集字符

def collect_chars(proj_dir):
    from html.parser import HTMLParser
    from common import load_config

    class Text(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for key, value in attrs:
                if value and key in {"data-cap", "data-toc", "data-part", "data-toc-n", "title", "alt"}:
                    text.append(value)

        def handle_data(self, data):
            text.append(data)

    cfg = load_config(proj_dir)
    text = [str(cfg.get(k, "")) for k in ("title", "subtitle", "brand")]
    for f in sorted(glob.glob(os.path.join(proj_dir, "pages", "*.html"))):
        parser = Text()
        with open(f, encoding="utf-8") as source:
            parser.feed(source.read())
        parser.close()
    return "".join(text)


# ---------------------------------------------------------------- 子集化

def subset(src, out, chars):
    from fontTools import subset as ftsubset
    from fontTools.ttLib import TTFont

    f = TTFont(src)
    opts = ftsubset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.notdef_outline = True
    opts.recalc_bounds = True
    opts.drop_tables = ["DSIG"]
    opts.flavor = "woff2"
    subsetter = ftsubset.Subsetter(options=opts)
    subsetter.populate(text=chars)
    subsetter.subset(f)
    f.save(out)


# ---------------------------------------------------------------- 主流程

def build(proj_dir, force=False):
    try:
        import fontTools  # noqa: F401
        import brotli  # noqa: F401
    except ImportError:
        print("未检测到可选 fonttools[woff]，使用系统字体回退。")
        return
    chars = collect_chars(proj_dir)
    if not chars.strip():
        print("!! 未从 pages/ 收集到任何文字，跳过字体处理")
        return None
    chars = BASE + chars

    out_dir = os.path.join(proj_dir, "assets", "fonts")
    os.makedirs(out_dir, exist_ok=True)

    manifest_path = os.path.join(out_dir, "fonts.css")
    stamp_path = os.path.join(out_dir, ".charset")
    # 用 sha1 而不是 hash()：Python 的字符串 hash 每进程随机化（PYTHONHASHSEED），
    # 跨运行比对必然失败，"字符集未变则跳过"的优化会永远失效。
    stamp = hashlib.sha1("".join(sorted(set(chars))).encode("utf-8")).hexdigest()
    if not force and os.path.exists(stamp_path) and os.path.exists(manifest_path):
        if open(stamp_path, encoding="utf-8").read().strip() == stamp:
            print("字体子集已是最新（字符集未变），跳过。用 --force 强制重建。")
            return manifest_path

    rules = []
    total = 0
    missing = []
    for name in FAMILY:
        for wght, suffix in WEIGHTS[name]:
            src = os.path.join(FONT_DIR, "%s-%s.ttf" % (name, suffix))
            out = os.path.join(out_dir, "%s-%s.woff2" % (name, suffix))
            if not os.path.exists(src):
                missing.append(os.path.basename(src))
                continue
            try:
                subset(src, out, chars)
            except Exception as e:
                print("  !! %s %d 子集化失败: %s" % (name, wght, e))
                missing.append(os.path.basename(src))
                continue
            size = os.path.getsize(out)
            total += size
            print("  %-14s %-4s -> %-28s %6.1f KB"
                  % (name, wght, os.path.basename(out), size / 1024))
            rules.append(font_rule(name, wght, os.path.basename(out), "woff2"))

    if missing:
        print("  缺少字体文件 %d 个：%s" % (len(missing), "、".join(missing)))
        print("  跑 scripts/fetch_assets.sh 下载；缺失的家族会回退到系统字体。")

    if not rules:
        print("!! 未生成任何子集字体（系统字体仍可正常排版与打印）")
        return None

    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：字体子集。用 fonts.py 重建 */\n")
        f.write("\n".join(rules) + "\n")
    open(stamp_path, "w", encoding="utf-8").write(stamp)
    print("  合计 %.1f KB -> %s" % (total / 1024, manifest_path))
    return manifest_path


if __name__ == "__main__":
    proj = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    proj = os.path.abspath(proj)
    force = "--force" in sys.argv
    print("字体子集化:", proj)
    build(proj, force=force)
