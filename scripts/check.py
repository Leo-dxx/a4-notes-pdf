#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""渲染 index.html，检查每页高度、留白、字号、强调密度、KaTeX 报错。

双栏下的关键点：
    固定高度 + overflow:hidden 时，内容超量会被静默挤到第 3 栏并裁掉，肉眼难察觉。
    因此测量时解除高度约束，读取浏览器 column-fill:balance 自然排布后的真实高度，
    再与「可用高度 = 页高 − 上下边距」比较。

用法: python3 check.py [project_dir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import diag_failed, get_diag, read_geometry  # noqa: E402

# 结构同构阈值：超过这个比例说明每页长得一样，是版式层最大的 AI 味
STRUCTURE_LIMIT = 60
EMPHASIS_LIMIT = 1.5


def main():
    proj = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    geo = read_geometry(proj)

    d = get_diag(proj)
    if not d:
        print("未捕获诊断数据（确认 assets/app.js 已就位、index.html 已构建）")
        sys.exit(1)

    import json
    open(os.path.join(proj, ".diag.json"), "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False))

    print("版面 %s %s · %d栏 · 页面高 %.1fmm（含要点条余量）"
          % (geo["paper"], geo["orientation"], geo["cols"], geo["body_h"]))
    print("总页数: %d | 超高页: %d | 最大超出: %.1fmm | KaTeX 报错: %d"
          % (d["pages"], d["totalOver"], d["maxOver"], d["katexErr"]))

    if d["empty"]:
        print("\n内容过少(可能空白页):", d["empty"])
    if d["detail"]:
        print("\n需要压缩的页 (超出 > 0.3mm):")
        for x in d["detail"]:
            print("  P%-3d +%5.1fmm  %-30s (%d 字)" % (x["i"], x["over"], x["toc"], x["txt"]))
    if d["thin"]:
        print("\n留白较多的页 (填充 < 70%):")
        for x in d["thin"]:
            print("  P%-3d %4d%%  %s" % (x["i"], x.get("fill", 0), x["toc"]))
    if d["katexErr"]:
        print("\n!! KaTeX 公式渲染错误 %d 处，检查公式语法" % d["katexErr"])

    # ---- 字号审计：A4 上 1px = 0.75pt，低于 10px 只有 7.5pt ----
    small = d.get("smallText") or []
    if small:
        print("\n!! 字号低于可读下限 (%d 处)：1px = 0.75pt，低于 10px 打印和整页阅读都吃力"
              % len(small))
        for s in small[:25]:
            if s.get("kind") == "svg":
                print("  P%-3d SVG 文字 %5.1fpx（源码写 %s，viewBox 缩放后）  %s"
                      % (s["i"], s["px"], s.get("raw"), s.get("text", "")))
            else:
                print("  P%-3d %5.1fpx  .%-22s %s"
                      % (s["i"], s["px"], s.get("cls", ""), s.get("text", "")))
        if len(small) > 25:
            print("  …… 另有 %d 处" % (len(small) - 25))

    # ---- 裸数学记号：正文里 d_k、QK^T、n² 读起来费劲，必须用 $…$ ----
    note = d.get("notation") or []
    bare = [n for n in note if n.get("kind") == "bare"]
    uni = [n for n in note if n.get("kind") == "unicode"]
    if bare or uni:
        print("\n!! 正文里有裸数学记号 %d 处：读者要自己把 d_k 脑补成下标，很累"
              % (len(bare) + len(uni)))
        seen = set()
        for n in bare + uni:
            key = (n["i"], n["token"])
            if key in seen:
                continue
            seen.add(key)
            kind = "下标/上标" if n.get("kind") == "bare" else "Unicode 上下标"
            print("  P%-3d %-12s %-8s ← %s" % (n["i"], kind, n["token"], n.get("ctx", "")))
            if len(seen) >= 30:
                print("  …… 另有 %d 处" % (len(bare) + len(uni) - len(seen)))
                break
        print("   改法：行内写 $d_k$、$QK^\\top$、$n^2$；独立公式放 .formula 里的 $$…$$。")
        print("   SVG 内的标签无法渲染 KaTeX，豁免；但要写成 dₖ 或直接写「键维度」。")

    # ---- 强调密度：AI 写讲义最典型的习惯是每段加粗一两个词 ----
    emph = d.get("emphasis") or []
    if emph:
        print("\n!! 强调标记过密（每百字 > %.1f 处，共 %d 页）："
              "加粗和着重号用多了就不再强调" % (EMPHASIS_LIMIT, len(emph)))
        for e in emph[:15]:
            print("  P%-3d %.1f 处/百字（%d 处 / %d 字）" % (e["i"], e["per100"], e["marks"], e["chars"]))

    # ---- 结构同构：版式层的 AI 味 ----
    st = d.get("structure") or {}
    if st.get("total", 0) >= 4 and st.get("ratio", 0) > STRUCTURE_LIMIT:
        print("\n!! 页面结构同构 %d%%：%d 页里有 %d 页组件组合完全相同（指纹 %s）"
              % (st["ratio"], st["total"], st["topCount"], st["topSig"]))
        print("   指纹格式 = h3数-callout数-takeaway-图数-表数-公式数")
        print("   每一页都长一个样是 AI 味最重的版式信号。至少让 15% 的页缺 takeaway，")
        print("   或改成纯推导页 / 单图专页 / 大字观点页。")

    hs = [r[1] for r in d["all"] if r[1] > 0]
    if hs:
        print("\n正文自然高: min %.0f / 中位 %.0f / max %.0f mm"
              % (min(hs), sorted(hs)[len(hs) // 2], max(hs)))

    for issue in d["issues"]:
        print("!! " + issue)
    if diag_failed(d):
        print("\n请检查宽度、高度、资源和公式，调整后重新构建及预览。")
        sys.exit(1)


if __name__ == "__main__":
    main()
