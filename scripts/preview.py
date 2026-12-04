#!/usr/bin/env python3
"""测量页面片段，或为已构建讲义生成逐页截图。"""
import argparse
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

from common import chrome_run, diag_failed, get_diag, load_config, read_geometry
from build import build_head, TAIL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, help="要快速测量的页面片段")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--screenshots", type=Path, help="为 index.html 生成逐页 PNG")
    args = parser.parse_args()
    project = args.project.resolve()
    geo = read_geometry(project)

    if args.screenshots:
        if args.files:
            parser.error("--screenshots 使用完整 index.html，不接受页面片段")
        diag = get_diag(project)
        if not diag or not diag["pages"]:
            parser.exit(1, "无法读取 index.html 页数\n")
        folder = args.screenshots.resolve()
        folder.mkdir(parents=True, exist_ok=True)
        window = "%d,%d" % tuple(math.ceil(geo[k] * 96 / 25.4) + 60 for k in ("pw", "ph"))
        index_url = (project / "index.html").as_uri()
        for page in range(1, diag["pages"] + 1):
            image = folder / ("page-%03d.png" % page)
            if image.exists():
                parser.exit(1, "截图已存在，请使用新目录: %s\n" % image)
            chrome_run(["--window-size=" + window, "--hide-scrollbars", "--virtual-time-budget=12000",
                        "--screenshot=" + str(image)], index_url + "#proof=%d" % page)
            if not image.is_file():
                parser.exit(1, "未生成截图: %s\n" % image)
        print("%d 页截图: %s" % (diag["pages"], folder))
        return

    from common import headless_dom
    from html import unescape
    import json
    import re

    files = [project / file for file in args.files] or sorted((project / "pages").glob("*.html"))
    if not files:
        parser.exit(1, "找不到页面片段\n")
    source = "\n".join(file.read_text(encoding="utf-8") for file in files)
    with NamedTemporaryFile(prefix=".preview-", suffix=".html", dir=project, mode="w", encoding="utf-8") as temp:
        temp.write(build_head(load_config(project), geo, project) + source + TAIL)
        temp.flush()
        dom = headless_dom(Path(temp.name).as_uri() + "#diag")
    match = re.search(r'<pre id="__diag"[^>]*>DIAG:(\{.*?\})</pre>', dom, re.S)
    if not match:
        parser.exit(1, "无法测量预览\n")
    diag = json.loads(unescape(match.group(1)))
    for i, height, fill, chars, figures, tables, errors, overflow in diag["all"]:
        print("P%-3d 高 %.1fmm | 填充 %d%% | %d 字 | %d 图 / %d 表 | 超高 %.1fmm"
              % (i, height, fill, chars, figures, tables, max(0, overflow)))
    for issue in diag["issues"]:
        print(issue)
    if diag_failed(diag):
        parser.exit(1, "布局或公式有误，请运行完整 check.py\n")


if __name__ == "__main__":
    main()
