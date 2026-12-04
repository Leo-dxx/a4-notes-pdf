#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""a4-notes-pdf 共享工具库。

设计原则：
- 几何唯一真源是 assets/style.css 的 :root 变量，所有脚本从 CSS 读取，不各自硬编码
- 项目配置集中在 <proj>/book.json（书名/副标题/作者/目录前缀等），脚本不再写死书名
- 页面切分用 HTMLParser，不用正则切 <section>
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(SKILL_DIR, "assets")

# ---------------------------------------------------------------- Chrome

def find_chrome():
    """定位 Chrome：环境变量 > 常见安装路径。"""
    env = os.environ.get("A4_CHROME")
    if env and os.path.exists(env):
        return env
    cands = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
        "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    which = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("microsoft-edge")
    return which


# ---------------------------------------------------------------- 几何

_CSS_VAR_RE = re.compile(r"(--[a-z-]+)\s*:\s*([^;]+);")


def read_geometry(proj_dir):
    """从 <proj>/assets/style.css 的 :root 读取几何变量（毫米）。"""
    css_path = os.path.join(proj_dir, "assets", "style.css")
    if not os.path.exists(css_path):
        css_path = os.path.join(ASSETS_DIR, "style.css")
    css = open(css_path, encoding="utf-8").read()
    m = re.search(r":root\s*\{(.*?)\}", css, re.S)
    block = m.group(1) if m else css
    vals = {}
    for name, raw in _CSS_VAR_RE.findall(block):
        vals[name.strip()] = raw.strip()

    def num(name, default):
        raw = vals.get(name)
        if not raw:
            return default
        mm = to_mm(raw)
        return mm if mm is not None else default

    pw = num("--pw", 297.0)
    ph = num("--ph", 210.0)
    pad_x = num("--pad-x", 14.0)
    pad_t = num("--pad-t", 11.0)
    pad_b = num("--pad-b", 9.0)
    cols_raw = vals.get("--cols", "2")
    try:
        cols = max(1, int(float(cols_raw)))
    except ValueError:
        cols = 2
    return {
        "pw": pw,
        "ph": ph,
        "pad_x": pad_x,
        "pad_t": pad_t,
        "pad_b": pad_b,
        "cols": cols,
        "body_h": ph - pad_t - pad_b,
        "body_w": pw - pad_x * 2,
        "orientation": "landscape" if pw > ph else "portrait",
        "paper": "A4" if abs(pw - 297) < 2 and abs(ph - 210) < 2 else
                 ("A4" if abs(pw - 210) < 2 and abs(ph - 297) < 2 else "custom"),
    }


def to_mm(raw):
    """'210mm' / '793.7px' / '8.27in' -> 毫米数值。"""
    m = re.match(r"^\s*(-?[\d.]+)\s*(mm|px|cm|in|pt)?\s*$", str(raw))
    if not m:
        return None
    n = float(m.group(1))
    unit = m.group(2) or "mm"
    if unit == "mm":
        return n
    if unit == "cm":
        return n * 10
    if unit == "in":
        return n * 25.4
    if unit == "pt":
        return n * 25.4 / 72
    return n * 25.4 / 96


# ---------------------------------------------------------------- 项目配置

DEFAULT_CONFIG = {
    "title": "未命名讲义",
    "subtitle": "LEARNING EDITION",
    "author": "",
    "brand": "",
    "toc_prefix": "",
    "pdf_meta": {},
}


def load_config(proj_dir):
    path = os.path.join(proj_dir, "book.json")
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(path):
        try:
            user = json.load(open(path, encoding="utf-8"))
            if isinstance(user, dict):
                cfg.update(user)
        except (ValueError, OSError) as e:
            print("!! 读取 book.json 失败: %s（使用默认配置）" % e)
    return cfg


# ---------------------------------------------------------------- 页面切分

_SECTION_RE = re.compile(
    r'<section\b[^>]*\bclass="[^"]*\bpage\b[^"]*"[^>]*>.*?</section>',
    re.S | re.I,
)


def split_sections(html_text):
    """切出所有 <section class="page ..."> 片段。

    用 HTMLParser 做深度计数，避免正则被嵌套 section 截断。
    """
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            # convert_charrefs=False：保留 &lt; 等实体的原始写法。
            # 数学公式里 x_{&lt;t} 若被还原成 x_{<t}，浏览器会当标签吞掉。
            super().__init__(convert_charrefs=False)
            self.out = []
            self.depth = 0
            self.buf = []
            self.in_page = False

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            cls = (a.get("class") or "").split()
            if tag == "section" and "page" in cls and not self.in_page:
                self.in_page = True
                self.depth = 1
                self.buf = [self.get_starttag_text()]
                return
            if self.in_page:
                if tag == "section":
                    self.depth += 1
                self.buf.append(self.get_starttag_text())

        def handle_startendtag(self, tag, attrs):
            if self.in_page:
                self.buf.append(self.get_starttag_text())

        def handle_endtag(self, tag):
            if not self.in_page:
                return
            if tag == "section":
                self.depth -= 1
                if self.depth == 0:
                    # 闭合标签本身也要留在片段里
                    self.buf.append("</section>")
                    self.out.append("".join(self.buf))
                    self.in_page = False
                    self.buf = []
                    return
            self.buf.append("</%s>" % tag)

        def handle_data(self, data):
            if self.in_page:
                self.buf.append(data)

        def handle_entityref(self, name):
            if self.in_page:
                self.buf.append("&%s;" % name)

        def handle_charref(self, name):
            if self.in_page:
                self.buf.append("&#%s;" % name)

        def handle_comment(self, data):
            if self.in_page:
                self.buf.append("<!--%s-->" % data)

    p = P()
    p.feed(html_text)
    p.close()
    if p.out:
        return p.out
    # 兜底：HTMLParser 失败时退回正则
    return _SECTION_RE.findall(html_text)


def check_tag_balance(fragment):
    """检查片段标签是否配对。返回问题列表。"""
    from html.parser import HTMLParser

    VOID = {"br", "img", "meta", "link", "hr", "input", "source", "area",
            "base", "col", "embed", "param", "track", "wbr"}

    class P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack = []
            self.problems = []

        def handle_starttag(self, tag, attrs):
            if tag not in VOID:
                self.stack.append(tag)

        def handle_startendtag(self, tag, attrs):
            pass

        def handle_endtag(self, tag):
            if tag in VOID:
                return
            if not self.stack:
                self.problems.append("多余闭合 </%s>" % tag)
                return
            if self.stack[-1] == tag:
                self.stack.pop()
            else:
                if tag in self.stack:
                    while self.stack and self.stack[-1] != tag:
                        bad = self.stack.pop()
                        self.problems.append("未闭合 <%s>" % bad)
                    if self.stack:
                        self.stack.pop()
                else:
                    self.problems.append("多余闭合 </%s>" % tag)

    p = P()
    p.feed(fragment)
    p.close()
    for t in p.stack:
        p.problems.append("未闭合 <%s>" % t)
    return p.problems


def strip_tags(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
           .replace("&quot;", '"').replace("&nbsp;", " ").replace("&#39;", "'"))
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- Chrome 调用

def chrome_run(args, url, timeout=90):
    chrome = find_chrome()
    if not chrome:
        sys.exit("未找到 Chrome、Chromium 或 Edge，可用 A4_CHROME 指定路径")
    with TemporaryDirectory(prefix="a4-chrome-") as profile:
        cmd = [chrome, "--headless", "--disable-background-networking", "--no-first-run",
               "--user-data-dir=" + profile, *args, url]
        try:
            proc = subprocess.run(cmd, capture_output=True, encoding="utf-8",
                                  errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            sys.exit("浏览器运行超时，请检查资源和页面复杂度")
    if proc.returncode:
        sys.exit("浏览器运行失败 (退出码 %d): %s" % (proc.returncode, proc.stderr[-2000:]))
    return proc.stdout


def headless_dom(url, window="1700,1300"):
    return chrome_run(["--window-size=" + window, "--virtual-time-budget=12000", "--dump-dom"], url)


def headless_pdf(html_path, out_pdf):
    chrome_run(["--print-to-pdf=" + str(out_pdf), "--no-pdf-header-footer",
                "--virtual-time-budget=12000"], Path(html_path).resolve().as_uri(), timeout=180)
    if not Path(out_pdf).is_file():
        sys.exit("Chrome 未生成 PDF")


def get_diag(proj_dir):
    index = Path(proj_dir).resolve() / "index.html"
    if not index.is_file():
        sys.exit("找不到 index.html，请先运行 build.py")
    dom = headless_dom(index.as_uri() + "#diag")
    match = re.search(r'<pre id="__diag"[^>]*>DIAG:(\{.*?\})</pre>', dom, re.S)
    if not match:
        return None
    from html import unescape
    return json.loads(unescape(match.group(1)))


def diag_failed(diag):
    return not diag or not diag["pages"] or any(
        diag[key] for key in ("totalOver", "katexErr", "issues"))
