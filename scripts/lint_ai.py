#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""去 AI 味检查器：扫描页面文案里的 AI 写作痕迹。

设计思路（按检测价值排序，不是按实现难度）：

1. 句长方差 —— AI 味最稳定的特征是句子长度均匀。人写东西会突然来一句短的。
2. 收束句   —— 段尾的「所以…」「这正是…的意义」，信息增量为零。
3. 强调密度 —— AI 极爱每段加粗一两个词。
4. 词表     —— 空洞的宏大判断、互联网黑话、结构化套话。
5. 句式     —— 三段式排比、「不是…而是…」「不仅仅是…更是…」。

注意：中文标点按 GB/T 15834 用弯引号 “”，直角引号「」是港台日文习惯。
本脚本不检查引号类型。

用法:
    python3 lint_ai.py [project_dir] [--strict]
    python3 lint_ai.py pages/01.html
"""
import os
import re
import sys
import glob

# ---------------------------------------------------------------- 词表

# 空洞的宏大判断：换成「具体影响了什么」
GRAND = [
    "至关重要", "极其重要", "举足轻重", "不可或缺", "不可忽视",
    "深刻变革", "深远影响", "里程碑", "开创性", "革命性", "颠覆性", "前所未有",
    "重要里程碑", "重要的发展", "全新的", "奠定了基础", "具有重要意义",
    "扮演着重要角色", "发挥着重要作用", "起到了", "极大地提升", "有效地提升",
    "充分释放", "深入探讨", "深入剖析", "洞见", "打开了新的大门",
    "提供了新的思路", "注入了", "带来了深远",
]

# 互联网黑话：说人话
JARGON = [
    "底层逻辑", "核心逻辑", "方法论", "闭环", "生态位", "护城河", "势能",
    "抓手", "颗粒度", "拉通", "组合拳", "飞轮效应", "赋能", "助力", "护航",
    "保驾护航", "注入动能", "释放潜力", "痛点", "复盘", "拉齐", "打法",
    "心智", "破局", "提效", "一站式", "无缝", "重磅", "王炸",
]

# 过渡套话：直接说那件事
FILLER = [
    "值得注意的是", "需要注意的是", "值得一提的是", "需要指出的是",
    "不难发现", "不难看出", "众所周知", "毋庸置疑", "毫无疑问",
    "综上所述", "总而言之", "一言以蔽之", "总的来说", "简而言之",
    "让我们", "我们可以看到", "我们不难", "换句话说", "也就是说",
    "在这样的背景下", "随着", "应运而生", "层出不穷", "日新月异",
    "如火如荼", "方兴未艾", "某种程度上", "从某种意义上说",
    "由此可见", "总体而言", "具体来说", "不难想象",
]

# 段内序列套话：一段里连用两个以上的序号连接词
SEQ_CONNECTOR = ["首先", "其次", "再次", "最后", "另外", "此外", "同时", "第一", "第二", "第三"]

# 空洞形容词：换成可验证的事实
HOLLOW = [
    "切实", "充分", "多元", "优质", "卓越", "优异", "极致", "强大",
]

# 「深度」在技术写作里常是术语（深度学习 / 深度优先），走白名单
HOLLOW_CONTEXTUAL = ["深度"]

# 结构化连接词（出现在段首时才算）
STRUCTURAL = ["首先", "其次", "再次", "此外", "另一方面"]

# 固定术语白名单：命中 HOLLOW 词但属于术语，不报
TERM_WHITELIST = [
    "深度学习", "深度优先", "深度缓冲", "深度神经网络", "深度可分离",
    "充分条件", "充分必要", "充分统计量",
]

# 这些词在业务语境里是黑话，但在技术语境里是正经术语。
# 只有出现在 TECH_COLLOCATION 之外才报。
CONTEXTUAL_JARGON = ["对齐", "收敛", "聚焦", "落地", "拆解", "链路"]
TECH_COLLOCATION = [
    "单调对齐", "对齐任务", "序列对齐", "对齐方式", "严格对齐", "对齐精度",
    "时间对齐", "对齐算法", "收敛性", "收敛速度", "收敛到", "全局收敛",
    "收敛判据", "不收敛", "收敛误差", "聚焦区域", "聚焦透镜", "聚焦离子束",
    "拆解为", "拆解成", "链路层", "链路预算", "通信链路",
]

# 段尾收束句：信息增量为零的总结
CLOSING = [
    r"所以[，,]?\s*$", r"因此[，,]?\s*$", r"可见[，,]?\s*$", r"由此[，,]?\s*$",
    r"这正是[^。]{0,20}(意义|价值|关键|核心)所在",
    r"这一点(对于|在)[^。]{0,24}(至关重要|非常重要|尤为关键)",
    r"归根结底[，,]", r"本质上[，,]", r"换句话说[，,]?\s*$",
    r"这意味着我们", r"为我们提供了", r"从而实现了",
]

# 装饰性符号：讲义正文不该靠符号撑结构
DECOR = "→⇒✓★▶●◆■✦⚡"

# ---------------------------------------------------------------- 规则

# (名称, 正则, 说明, 级别 0=提示 1=警告)
RULES = [
    ("破折号过多", r"——",
     "中文破折号 AI 用得很密集；一段里出现两次以上基本可以断定是生成的", 0),
    ("段首套话", r"(?:^|\n)\s*(首先|其次|再次|最后|另外|此外|同时)[，,]",
     "段首位置的结构化连接词", 0),
    ("万能收尾", r"(综上所述|总而言之|总的来说|一言以蔽之|简而言之)[，。]?\s*$",
     "段尾的总结套话", 1),
    ("不是…而是…", r"不是[^，。；！？]{4,}[，,]?而是", "「不是X，而是Y」句式滥用", 0),
    ("不仅仅是…更是…", r"不仅仅?是[^，。；！？]{2,}[，,]?更[是兼]", "「不仅仅是X，更是Y」", 1),
    ("这不仅仅是…更是…", r"这不仅仅?是[^，。；！？]{2,}[，,]?更[是兼]", "「这不仅仅是X，更是Y」", 1),
    ("表情符号", r"[\U0001F300-\U0001FAFF☀-➿]", "讲义正文不该有 emoji", 1),
]

# 整篇允许的命中上限，超过才报。
# 一次破折号、一次「不是…而是…」在正常写作里很常见，见一次报一次就是噪音。
RULE_BUDGET = {
    "破折号过多": 2,
    "段首套话": 1,
    "万能收尾": 0,
    "不是…而是…": 1,
    "不仅仅是…更是…": 0,
    "这不仅仅是…更是…": 0,
    "表情符号": 0,
}

WORD_BUDGET = {"空洞判断": 0, "互联网黑话": 0, "过渡套话": 0, "空洞形容词": 2}

# 句长变异系数低于此值，说明句子长度太均匀
SENT_CV_LIMIT = 0.32
# 强调标记密度上限（每百字）
EMPHASIS_LIMIT = 1.5
# 装饰符号密度上限（每千字）
DECOR_LIMIT = 4.0
# 只对有足够文字的页做统计
MIN_CHARS = 220


# ---------------------------------------------------------------- 提取文本

def extract_text(html_text):
    """抽出可见文本片段，保留段落边界。

    SVG 的 <text>/<title>/<desc> 不算正文，跳过；KaTeX 源码保留（数学不算 AI 味）。
    """
    s = re.sub(r"<!--.*?-->", " ", html_text, flags=re.S)
    s = re.sub(r"<script\b.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style\b.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<svg\b.*?</svg>", " ", s, flags=re.S | re.I)
    s = re.sub(r"</(p|div|li|h2|h3|h4|section|figure|tr|blockquote)>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
           .replace("&quot;", '"').replace("&nbsp;", " ").replace("&#39;", "'"))
    return s


def strip_terms(text):
    """把固定术语挖掉，避免「深度学习」被当成空洞形容词。"""
    for t in TERM_WHITELIST:
        text = text.replace(t, "\x00" * len(t))
    return text


def strip_collocations(text):
    """把技术搭配挖掉，让「单调对齐」不会被当成黑话「对齐」。"""
    for t in TECH_COLLOCATION:
        text = text.replace(t, "\x00" * len(t))
    return text


# ---------------------------------------------------------------- 统计

SENT_SPLIT = re.compile(r"[。！？；\n]+")


def sentence_stats(text):
    """返回 (句数, 平均句长, 变异系数, 最短句, 最长句)。"""
    sents = [s.strip() for s in SENT_SPLIT.split(text)]
    sents = [s for s in sents if len(s) >= 4]
    if len(sents) < 5:
        return None
    lens = [len(re.sub(r"\s+", "", s)) for s in sents]
    n = len(lens)
    mean = sum(lens) / n
    if mean == 0:
        return None
    var = sum((x - mean) ** 2 for x in lens) / n
    return n, mean, (var ** 0.5) / mean, min(lens), max(lens)


def emphasis_density(html_text, chars):
    """strong/em/mark 每百字出现次数。"""
    if not chars:
        return 0.0, 0
    marks = len(re.findall(r"<(strong|em|mark)\b", html_text, flags=re.I))
    return marks / chars * 100, marks


def decor_density(text, chars):
    if not chars:
        return 0.0, 0
    cnt = sum(text.count(c) for c in DECOR)
    return cnt / chars * 1000, cnt


TRIPLE = re.compile(r"([一-鿿]{2,7})、([一-鿿]{2,7})、([一-鿿]{2,16})")


def triple_parallel(text):
    """三项顿号并列，且三项字数相差不超过 1。

    只报「字数整齐」的三项并列：技术写作里枚举三个不同长度的名词很正常，
    但三项字数几乎一样、还带节奏感的，是排比凑数。

    第三项用贪婪匹配（中文没有词边界，会把后面的字吞进来），所以再按前两项
    的长度反推第三项该切在哪——「标准注意力、稀疏注意力、线性注意力各有」
    实际第三项是 5 字，不是 7 字。
    """
    out = []
    for m in TRIPLE.finditer(text):
        a, b, c = m.group(1), m.group(2), m.group(3)
        la, lb = len(a), len(b)
        if abs(la - lb) > 1:
            continue
        target = (la + lb) // 2
        cut = None
        for k in (target, target - 1, target + 1):
            if 2 <= k <= len(c):
                cut = k
                break
        if cut:
            out.append("%s、%s、%s" % (a, b, c[:cut]))
    return out


def seq_connectors(paras):
    """一段里连用两个以上序号连接词。"""
    out = []
    for p in paras:
        used = [w for w in SEQ_CONNECTOR if w in p]
        if len(used) >= 2:
            out.append((used, p[:30]))
    return out


# ---------------------------------------------------------------- 检查

def lint_text(text, html_text=""):
    """返回 [(规则名, 说明, 命中片段, 级别)]"""
    hits = []
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    chars = len(re.sub(r"\s+", "", text))

    for name, pattern, note, level in RULES:
        rx = re.compile(pattern, re.M)
        found = list(rx.finditer(text))
        if not found:
            continue
        budget = RULE_BUDGET.get(name, 0)
        if len(found) <= budget:
            continue
        for m in found[budget:]:
            hits.append((name, note, m.group(0)[:60], level))

    probe = strip_terms(text)
    for label, words, note, lvl in (
        ("空洞判断", GRAND, "换成具体影响了什么", 1),
        ("互联网黑话", JARGON, "说人话", 1),
        ("过渡套话", FILLER, "直接说那件事", 0),
        ("空洞形容词", HOLLOW + HOLLOW_CONTEXTUAL, "换成可验证的事实", 0),
    ):
        budget = WORD_BUDGET.get(label, 0)
        for w in words:
            cnt = probe.count(w)
            if cnt > budget:
                hits.append((label, "「%s」出现 %d 次，%s" % (w, cnt, note), w, lvl))

    # 技术语境下的双义词：挖掉技术搭配后再数
    ctx_probe = strip_collocations(probe)
    for w in CONTEXTUAL_JARGON:
        cnt = ctx_probe.count(w)
        if cnt > 0:
            hits.append(("互联网黑话", "「%s」出现 %d 次，业务黑话语境下建议换说法；"
                         "技术语境（%s）已豁免" % (w, cnt, "、".join(TECH_COLLOCATION[:3])),
                         w, 0))

    for w in STRUCTURAL:
        n = sum(1 for p in paras if p.startswith(w))
        if n > 1:
            hits.append(("段首套话", "「%s」作为段首 %d 次" % (w, n), w, 0))

    # 段内连用序号连接词：AI 最典型的段落骨架
    for used, ctx in seq_connectors(paras):
        hits.append(("段内序号套话",
                     "一段里连用 %s，凑段落的痕迹很重。按逻辑顺序自然展开，"
                     "不要给每一点编号" % "、".join(used), ctx, 1))

    # 字数整齐的三项并列
    triples = triple_parallel(text)
    if len(triples) > 1:
        for t in triples[1:]:
            hits.append(("三段式排比", "三项并列且字数几乎一样，是排比凑数", t, 0))
    elif len(triples) == 1 and chars >= MIN_CHARS:
        hits.append(("三段式排比", "三项并列且字数几乎一样，是排比凑数", triples[0], 0))

    for pat in CLOSING:
        for m in re.finditer(pat, text, flags=re.M):
            hits.append(("段尾收束句", "信息增量为零的总结句，删掉或换成新信息",
                         m.group(0)[:40], 1))

    # 句长方差：整页 + 逐段。AI 的均匀是段内的，页级平均会把它抹掉。
    if chars >= MIN_CHARS:
        st = sentence_stats(text)
        if st:
            n, mean, cv, lo, hi = st
            if cv < SENT_CV_LIMIT:
                hits.append(("句长过匀",
                             "整页句长变异系数 %.2f（阈值 %.2f），%d 句平均 %.0f 字、"
                             "最短 %d 最长 %d。插入一句短句或把长句拆开"
                             % (cv, SENT_CV_LIMIT, n, mean, lo, hi), "CV=%.2f" % cv, 1))
        for p in paras:
            if len(re.sub(r"\s+", "", p)) < 60:
                continue
            pst = sentence_stats(p)
            if not pst:
                continue
            pn, pmean, pcv, plo, phi = pst
            if pcv < SENT_CV_LIMIT:
                hits.append(("句长过匀",
                             "这一段 %d 句平均 %.0f 字（最短 %d 最长 %d），变异系数只有 "
                             "%.2f。句子长度太均匀是 AI 味最稳定的特征"
                             % (pn, pmean, plo, phi, pcv), p[:28], 1))

    # 强调密度
    if html_text and chars >= MIN_CHARS:
        per100, marks = emphasis_density(html_text, chars)
        if per100 > EMPHASIS_LIMIT:
            hits.append(("强调过密",
                         "每百字 %.1f 处 strong/em/mark（上限 %.1f），共 %d 处。"
                         "加粗用多了就不再强调" % (per100, EMPHASIS_LIMIT, marks),
                         "%d 处" % marks, 1))

    # 装饰符号
    if chars >= MIN_CHARS:
        per1k, cnt = decor_density(text, chars)
        if per1k > DECOR_LIMIT:
            hits.append(("符号装饰",
                         "每千字 %.1f 个箭头/勾/星（上限 %.1f），共 %d 个。"
                         "用文字或结构表达关系，别靠符号" % (per1k, DECOR_LIMIT, cnt),
                         "%d 个" % cnt, 0))

    return hits


def lint_file(path):
    html = open(path, encoding="utf-8").read()
    return lint_text(extract_text(html), html)


# ---------------------------------------------------------------- 主流程

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    strict = "--strict" in sys.argv

    if args:
        targets = []
        for a in args:
            p = os.path.abspath(a)
            if os.path.isdir(p):
                targets += sorted(glob.glob(os.path.join(p, "pages", "*.html")))
            else:
                targets.append(p)
    else:
        proj = os.path.abspath(os.getcwd())
        targets = sorted(glob.glob(os.path.join(proj, "pages", "*.html")))

    if not targets:
        print("没有找到 pages/*.html")
        return

    total_warn = 0
    total_hint = 0
    print("去 AI 味检查：%d 个文件\n" % len(targets))
    for t in targets:
        hits = lint_file(t)
        if not hits:
            continue
        warns = [h for h in hits if h[3] >= 1]
        hints = [h for h in hits if h[3] == 0]
        total_warn += len(warns)
        total_hint += len(hints)
        rel = os.path.basename(t)
        print("%s  (%d 警告 / %d 提示)" % (rel, len(warns), len(hints)))
        seen = set()
        for name, note, frag, lvl in warns + hints:
            key = (name, frag)
            if key in seen:
                continue
            seen.add(key)
            mark = "!!" if lvl >= 1 else "  "
            print("   %s [%s] %s  ← %s" % (mark, name, frag, note))
        print()

    print("=" * 56)
    print("合计：%d 个警告 / %d 个提示" % (total_warn, total_hint))
    if total_warn == 0:
        print("没有硬性 AI 味问题。")
    else:
        print("\n优先处理顺序：句长过匀 > 段尾收束句 > 强调过密 > 词表。")
        print("词表只能抓到表面，真正的 AI 味是「每段都在收束、每句一样长」。")
    if strict and total_warn:
        sys.exit(1)


if __name__ == "__main__":
    main()
