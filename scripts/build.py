#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 <proj>/pages/*.html 拼接为 <proj>/index.html。

同时做标签配平检查（用 HTMLParser，不是数尖括号）。
书名等元信息来自 <proj>/book.json，不再写死。

用法: python3 build.py [project_dir]
"""
import os
import sys
import glob

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (load_config, check_tag_balance, split_sections,  # noqa: E402
                    read_geometry)


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def page_size(geo):
    """按几何算 @page 尺寸。style.css 里的 @page 是写死的默认值，
    这里按实际几何再声明一次，保证浏览器直接打印（Cmd+P）也一致。"""
    if geo["orientation"] == "landscape" and geo["paper"] == "A4":
        return "A4 landscape"
    if geo["orientation"] == "portrait" and geo["paper"] == "A4":
        return "A4 portrait"
    return "%gmm %gmm" % (geo["pw"], geo["ph"])


def build_head(cfg, geo, proj=None):
    title = cfg.get("title", "讲义")
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="generator" content="a4-notes-pdf">
<title>%s</title>
<link rel="stylesheet" href="assets/katex/katex.min.css">
%s
<link rel="stylesheet" href="assets/style.css">
<style>@page{size:%s;margin:0}</style>
</head>
<body>
<main>
""" % (_esc(title), '<link rel="stylesheet" href="assets/fonts/fonts.css">' if proj and os.path.exists(os.path.join(proj, "assets", "fonts", "fonts.css")) else "", page_size(geo))


TAIL = """
</main>
<script src="assets/katex/katex.min.js"></script>
<script src="assets/katex/auto-render.min.js"></script>
<script src="assets/math.js"></script>
<script src="assets/app.js"></script>
</body>
</html>
"""


def main():
    proj = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    pages_dir = os.path.join(proj, "pages")
    cfg = load_config(proj)
    geo = read_geometry(proj)

    files = sorted(glob.glob(os.path.join(pages_dir, "*.html")))
    if not files:
        sys.exit("pages/ 为空")

    chunks, total, problems = [], 0, []
    for f in files:
        s = open(f, encoding="utf-8").read()
        secs = split_sections(s)
        total += len(secs)
        name = os.path.basename(f)
        if not secs:
            problems.append('%s: 未找到 <section class="page">' % name)
        for i, sec in enumerate(secs, 1):
            for p in check_tag_balance(sec):
                problems.append("%s 第%d页: %s" % (name, i, p))
        chunks.extend(secs)
        if len(check_tag_balance(s)) > 0 and not any(check_tag_balance(sec) for sec in secs):
            problems.append("%s: 整个文件的标签未配平" % name)

    if problems:
        print("标签配平问题 %d 处：" % len(problems))
        for problem in problems[:30]:
            print("   " + problem)
        sys.exit(2)

    import fonts
    fonts.build(proj)
    html = build_head(cfg, geo, proj) + "\n".join(chunks) + TAIL
    out = os.path.join(proj, "index.html")
    with open(out, "w", encoding="utf-8") as file:
        file.write(html)
    print("合计 %d 个文件 / %d 页 -> %s" % (len(files), total, out))
    print("标签配平检查通过")


if __name__ == "__main__":
    main()
