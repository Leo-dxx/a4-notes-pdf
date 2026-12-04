#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""创建一个横版 A4 讲义项目脚手架。

用法:
    python3 scaffold.py <project_dir> [--title "书名"] [--subtitle "副标题"]
                         [--author "作者"] [--cols 2]

生成:
    <project_dir>/book.json        项目配置（书名/副标题/作者/栏数…）
    <project_dir>/assets/style.css 风格核心
    <project_dir>/assets/app.js    编号与排版诊断
    <project_dir>/assets/katex/    本地 KaTeX（离线可用）
    <project_dir>/assets/fonts/fonts.css 字体子集（首次 build 时生成）
    <project_dir>/pages/           页面片段目录
    <project_dir>/pages/00-cover.html  封面模板（可直接改）
"""
import os
import sys
import json
import re
import shutil
import argparse
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SKILL_DIR, ASSETS_DIR  # noqa: E402


COVER_TEMPLATE = """<section class="page page--cover" id="cover">
  <div class="cover-top">
    <span>{{SUBTITLE}}</span>
    <span>{{AUTHOR}}</span>
  </div>
  <div class="cover-mid">
    <h1>{{TITLE}}</h1>
    <div class="cover-rule"></div>
    <p class="sub">{{SUB}}</p>
  </div>
  <div class="cover-bot">
    <span>{{DATE}}</span>
    <span class="cover-mark">{{MARK}}</span>
  </div>
</section>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("proj")
    ap.add_argument("--title", default="新讲义")
    ap.add_argument("--subtitle", default="LEARNING EDITION")
    ap.add_argument("--author", default="")
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--sub", default="用一句话说清这本书解决什么问题。")
    ap.add_argument("--force", action="store_true", help="目录非空时也继续")
    a = ap.parse_args()
    if a.cols < 1:
        ap.error("--cols 必须为正整数")

    proj = os.path.abspath(a.proj)
    if os.path.exists(proj) and os.listdir(proj) and not a.force:
        sys.exit("目录非空: %s（加 --force 强制写入）" % proj)

    os.makedirs(os.path.join(proj, "pages"), exist_ok=True)
    dst = os.path.join(proj, "assets")
    os.makedirs(dst, exist_ok=True)

    for name in ("style.css", "app.js", "math.js"):
        shutil.copy(os.path.join(ASSETS_DIR, name), dst)
    shutil.copytree(os.path.join(ASSETS_DIR, "katex"), os.path.join(dst, "katex"),
                    dirs_exist_ok=True)

    # 栏数写进项目自己的 style.css（几何唯一真源，脚本都从这里读）。
    # 只写进 book.json 是不够的——脚本不读那个字段，参数会形同虚设。
    css_path = os.path.join(dst, "style.css")
    css = open(css_path, encoding="utf-8").read()
    css = re.sub(r"(--cols\s*:\s*)\d+", r"\g<1>%d" % a.cols, css, count=1)
    open(css_path, "w", encoding="utf-8").write(css)

    # 项目配置：书名等元信息，脚本不再硬编码
    cfg = {
        "title": a.title,
        "subtitle": a.subtitle,
        "author": a.author,
        "brand": a.title,
        "keywords": "",
    }
    with open(os.path.join(proj, "book.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    cover = os.path.join(proj, "pages", "00-cover.html")
    if not os.path.exists(cover):
        with open(cover, "w", encoding="utf-8") as f:
            f.write(COVER_TEMPLATE
                    .replace("{{TITLE}}", escape(a.title))
                    .replace("{{SUBTITLE}}", escape(a.subtitle))
                    .replace("{{AUTHOR}}", escape(a.author))
                    .replace("{{SUB}}", escape(a.sub))
                    .replace("{{DATE}}", "")
                    .replace("{{MARK}}", escape(a.title[:2])))


    print("脚手架完成:", proj)
    print("下一步：写 pages/*.html → build.py → check.py → export_pdf.py")


if __name__ == "__main__":
    main()
