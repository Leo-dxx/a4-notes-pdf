#!/usr/bin/env python3
"""从用户已确认的 index.html 导出 PDF，保留页面和链接并生成书签。"""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from common import diag_failed, get_diag, headless_pdf, load_config, read_geometry


def add_outline(writer, pages):
    from pypdf.generic import Fit

    part = None
    active_part = ""
    count = 0
    for number, item in enumerate(pages):
        if item["cover"]:
            writer.add_outline_item("封面", number)
            count += 1
            continue
        label = item["part"]
        title = item["title"].strip()
        if item["opener"] or (label and label != active_part):
            part = writer.add_outline_item((title if item["opener"] else label) or label or "部分", number)
            active_part = label
            count += 1
        if item["opener"]:
            continue
        parent = part
        if title or item["headings"]:
            parent = writer.add_outline_item(title or ("第 %d 页" % (number + 1)), number, parent=part)
            count += 1
        for heading, x, y in item["headings"]:
            if heading:
                top = float(writer.pages[number].mediabox.top) - max(0, y - 12) * 0.75
                writer.add_outline_item(heading, number, parent=parent,
                                        fit=Fit.xyz(left=max(0, x - 12) * 0.75, top=top))
                count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--title", help="覆盖 PDF 元数据中的标题")
    parser.add_argument("--out", type=Path, default=Path("讲义.pdf"))
    parser.add_argument("--html-approved", action="store_true", help="仅在用户确认当前 HTML 后传入")
    args = parser.parse_args()
    if not args.html_approved:
        parser.error("请先取得用户对当前 HTML 的确认，再传入 --html-approved")
    project = args.project.resolve()
    destination = (project / args.out).resolve()
    if destination.suffix.lower() != ".pdf" or not destination.parent.is_dir():
        parser.error("输出应为现有目录下的 .pdf 文件")
    if destination.exists():
        parser.error("目标已存在，请选用新的 PDF 路径: %s" % destination)
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        parser.exit(1, "导出需要 pypdf，请使用已经提供该库的 Python 环境。\n")

    diag = get_diag(project)
    if diag_failed(diag):
        parser.exit(1, "HTML 检查未通过，请运行 check.py，修正并重新提交预览。\n")
    geo = read_geometry(project)
    expected_size = (geo["pw"] * 72 / 25.4, geo["ph"] * 72 / 25.4)
    config = load_config(project)

    with TemporaryDirectory(prefix=".a4-export-", dir=destination.parent) as temp:
        raw = Path(temp) / "raw.pdf"
        headless_pdf(project / "index.html", raw)
        reader = PdfReader(str(raw))
        if len(reader.pages) != diag["pages"]:
            parser.exit(1, "PDF 页数 %d 与 HTML 页数 %d 不一致。\n" % (len(reader.pages), diag["pages"]))
        for number, page in enumerate(reader.pages, 1):
            size = (float(page.mediabox.width), float(page.mediabox.height))
            if any(abs(actual - expected) > 2 for actual, expected in zip(size, expected_size)):
                parser.exit(1, "PDF 第 %d 页的纸张尺寸不符。\n" % number)
        writer = PdfWriter(clone_from=reader)
        writer.add_metadata({
            "/Title": str(args.title or config.get("title", "讲义")),
            "/Author": str(config.get("author", "")),
            "/Subject": str(config.get("subtitle", "")),
            "/Keywords": str(config.get("keywords", "")),
            "/Creator": "a4-notes-pdf",
        })
        count = add_outline(writer, diag["outline"])
        staged = Path(temp) / "final.pdf"
        writer.write(staged)
        try:
            os.link(staged, destination)
        except FileExistsError:
            parser.exit(1, "目标已存在，请选用新的 PDF 路径。\n")
    print("PDF 已生成，共 %d 页、%d 项书签: %s" % (diag["pages"], count, destination))


if __name__ == "__main__":
    main()
