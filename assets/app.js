/* a4-notes-pdf · 横版双栏 PDF 排版与诊断 */
(function () {
  "use strict";

  var MM_PER_IN = 25.4;
  var PX_PER_IN = 96;

  /* ---------- 0. 从 CSS 变量读取几何（单一真源） ---------- */
  function readGeometry() {
    var cs = getComputedStyle(document.documentElement);
    function v(name, fallback) {
      var raw = cs.getPropertyValue(name);
      if (!raw) return fallback;
      raw = raw.trim();
      var m = raw.match(/^(-?[\d.]+)\s*(mm|px|cm|in|pt)?$/);
      if (!m) return fallback;
      var n = parseFloat(m[1]);
      switch (m[2]) {
        case "mm": return n;
        case "cm": return n * 10;
        case "in": return n * MM_PER_IN;
        case "pt": return n * MM_PER_IN / 72;
        case "px": return n * MM_PER_IN / PX_PER_IN;
        default: return n;
      }
    }
    var pw = v("--pw", 297);
    var ph = v("--ph", 210);
    var padX = v("--pad-x", 14);
    var padT = v("--pad-t", 11);
    var padB = v("--pad-b", 9);
    var gap = v("--col-gap", 8);
    var cols = v("--cols", 2);
    return {
      pwMm: pw, phMm: ph,
      padXMm: padX, padTMm: padT, padBMm: padB,
      colGapMm: gap, cols: Math.max(1, Math.round(cols)),
      bodyMm: ph - padT - padB,
      bodyWMm: pw - padX * 2
    };
  }

  var GEO = null;

  /* 公式渲染见 assets/math.js（独立文件，避免模板插值破坏 JS 字面量） */

  var MIN_HTML_PX = 10;   // HTML 文本字号下限（7.5pt）
  var MIN_SVG_PX = 10;    // SVG 文字渲染后的实际字号下限（7.5pt）
  var EMPHASIS_PER_100 = 1.5;  // 每百字强调标记上限

  /* 裸数学记号：正文里不该出现 d_k、QK^T、n² 这类拼凑写法，一律用 $…$。
     要求前一个字符不是字母数字或路径字符，避免误报 lint_ai.py、build.py。 */
  var BARE_MATH = /(?<![A-Za-z0-9_.\/\\-])[A-Za-z][_^]\{?[A-Za-z0-9]{1,4}\}?/g;
  var UNICODE_SCRIPT = /[⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉ᵀᵏⁿ]/g;

  /* ---------- 2. 自动编号（图 / 表 / 页码） ---------- */
  /* 表头跟随数据列对齐：某列的 td 全是 .num / .c，就给同列 th 补上同样的类。
     否则表头会悬在右对齐数字的左上方。 */
  function alignHeaders(root) {
    root.querySelectorAll("table.tbl").forEach(function (table) {
      var headRow = table.querySelector("thead tr") || table.querySelector("tr");
      if (!headRow) return;
      var ths = headRow.querySelectorAll("th");
      var bodyRows = Array.prototype.slice.call(table.querySelectorAll("tbody tr"));
      if (!bodyRows.length) bodyRows = Array.prototype.slice.call(table.querySelectorAll("tr")).filter(function (r) {
        return r !== headRow;
      });
      if (!bodyRows.length) return;
      Array.prototype.forEach.call(ths, function (th, col) {
        var kinds = bodyRows.map(function (row) {
          var cell = row.children[col];
          if (!cell) return "";
          if (cell.classList.contains("num")) return "num";
          if (cell.classList.contains("c")) return "c";
          return "";
        });
        if (kinds.every(function (k) { return k === "num"; })) th.classList.add("num");
        else if (kinds.every(function (k) { return k === "c"; })) th.classList.add("c");
      });
    });
  }

  function autoNumber(pages) {
    var figCount = Object.create(null), tblCount = Object.create(null), pn = 0;

    pages.forEach(function (page) {
      var ch = page.getAttribute("data-chapter") || "";

      var figs = page.querySelectorAll("figure.fig[data-cap]");      Array.prototype.forEach.call(figs, function (fig) {
        var n = (figCount[ch] = (figCount[ch] || 0) + 1);
        var capEl = fig.querySelector("figcaption");
        if (!capEl) {
          capEl = document.createElement("figcaption");
          fig.appendChild(capEl);
        }
        // 用 textContent 拼接，caption 内容不当作 HTML 解析
        var b = document.createElement("b");
        b.textContent = "图 " + (ch ? ch + "." : "") + n;
        capEl.textContent = "";
        capEl.appendChild(b);
        capEl.appendChild(document.createTextNode(fig.getAttribute("data-cap")));
      });

      var tbls = page.querySelectorAll(".tbl-wrap[data-cap]");
      Array.prototype.forEach.call(tbls, function (wrap) {
        var n = (tblCount[ch] = (tblCount[ch] || 0) + 1);
        var capEl = wrap.querySelector(".tbl-cap");
        if (!capEl) {
          capEl = document.createElement("div");
          capEl.className = "tbl-cap";
          wrap.insertBefore(capEl, wrap.firstChild);
        }
        var b = document.createElement("b");
        b.textContent = "表 " + (ch ? ch + "." : "") + n;
        capEl.textContent = "";
        capEl.appendChild(b);
        capEl.appendChild(document.createTextNode(wrap.getAttribute("data-cap")));
      });

      if (!page.classList.contains("page--cover")) {
        pn += 1;
        page.setAttribute("data-pn", pn);
        var folio = page.querySelector(".folio-no");
        if (folio) folio.textContent = String(pn).padStart(2, "0");
        // 页码旁的章节线索：翻页时不用回目录就能知道自己在哪一部分
        var partEl = page.querySelector(".folio-part");
        if (partEl && !partEl.textContent.trim()) {
          partEl.textContent = page.getAttribute("data-part") || "";
        }
      }

      // 眉标改成面包屑：只显示所属部分，编号留给标题。
      // 「SECTION 1.1」和标题里的「1.1」是同一信息说两遍，没有意义。
      // 现在路径由「部分名 + 标题编号」自然拼出：第三部分 · 训练 / 3.2 学习率调度。
      var kicker = page.querySelector(".page-head .kicker");
      if (kicker && !kicker.textContent.trim()) {
        var part = page.getAttribute("data-part") || "";
        if (part) {
          kicker.textContent = "";
          var segs = part.split("·").map(function (s) { return s.trim(); }).filter(Boolean);
          segs.forEach(function (seg, idx) {
            var span = document.createElement(idx === 0 ? "b" : "span");
            span.textContent = seg;
            kicker.appendChild(span);
            if (idx < segs.length - 1) {
              kicker.appendChild(document.createTextNode(" · "));
            }
          });
        }
      }
    });
  }

  /* ---------- 3. 可读性审计 ----------
     字号按 A4 物理尺寸算：1px = 0.75pt。9.5px 只有 7.1pt，iPad 整页看或打印都吃力。
     SVG 文字要看渲染后的实际大小——栏内图 viewBox 620 映射到 130mm，
     同样写 font-size 12 只有 7.1pt，必须按 getScreenCTM 的缩放系数换算。 */
  function auditPage(page) {
    var small = [];
    var seen = new Set();

    function hasOwnText(el) {
      for (var i = 0; i < el.childNodes.length; i++) {
        if (el.childNodes[i].nodeType === 3 && el.childNodes[i].textContent.trim()) return true;
      }
      return false;
    }

    page.querySelectorAll("p,li,h2,h3,h4,h5,td,th,figcaption,blockquote,code,div,span,label").forEach(function (el) {
      if (!hasOwnText(el)) return;
      if (el.closest("svg")) return;               // SVG 内部单独处理
      if (el.closest(".katex")) return;            // KaTeX 内部有 1px 的 strut 撑高元素
      if (el.classList.contains("folio-label")) return;
      var fs = parseFloat(getComputedStyle(el).fontSize);
      if (!fs || fs >= MIN_HTML_PX) return;
      var key = el.className + "|" + fs;
      if (seen.has(key)) return;
      seen.add(key);
      small.push({
        kind: "html", px: Math.round(fs * 10) / 10,
        cls: el.className || el.tagName.toLowerCase(),
        text: el.textContent.trim().slice(0, 18)
      });
    });

    page.querySelectorAll("svg text").forEach(function (el) {
      var raw = parseFloat(el.getAttribute("font-size"));
      if (!raw) raw = parseFloat(getComputedStyle(el).fontSize);
      var ctm = el.getScreenCTM();
      if (!raw || !ctm) return;
      var k = Math.sqrt(ctm.a * ctm.a + ctm.b * ctm.b);
      var px = raw * k;
      if (px >= MIN_SVG_PX) return;
      var key = "svg|" + Math.round(px);
      if (seen.has(key)) return;
      seen.add(key);
      small.push({
        kind: "svg", px: Math.round(px * 10) / 10, raw: raw,
        cls: "svg text", text: el.textContent.trim().slice(0, 18)
      });
    });

    // 裸数学记号：正文里 d_k、QK^T、n² 这类拼凑写法读起来很费劲，必须用 $…$
    var notation = [];
    var walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        if (!node.textContent.trim()) return NodeFilter.FILTER_REJECT;
        var el = node.parentElement;
        if (!el) return NodeFilter.FILTER_REJECT;
        // .formula 里的 .formula-note 是散文，不豁免；只豁免已渲染成 KaTeX 的部分
        if (el.closest(".katex, pre, code, svg, script, style")) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var seenNote = new Set();
    var node;
    while ((node = walker.nextNode())) {
      var t = node.textContent;
      BARE_MATH.lastIndex = 0;
      UNICODE_SCRIPT.lastIndex = 0;
      var m;
      while ((m = BARE_MATH.exec(t))) {
        notation.push({ kind: "bare", token: m[0], ctx: t.trim().slice(0, 26) });
      }
      while ((m = UNICODE_SCRIPT.exec(t))) {
        var key = "u|" + m[0];
        if (seenNote.has(key)) continue;
        seenNote.add(key);
        notation.push({ kind: "unicode", token: m[0], ctx: t.trim().slice(0, 26) });
      }
    }

    // 强调密度：AI 写讲义最典型的习惯是每段加粗一两个词
    var chars = (page.innerText || "").replace(/\s+/g, "").length;
    var marks = page.querySelectorAll("strong,em,mark").length;
    var per100 = chars ? Math.round((marks / chars) * 1000) / 10 : 0;

    // 组件指纹：用于跨页结构同构检测
    var sig = [
      page.querySelectorAll("h3").length,
      page.querySelectorAll(".callout").length,
      page.querySelector(":scope > .takeaway") ? 1 : 0,
      page.querySelectorAll("figure.fig").length,
      page.querySelectorAll("table.tbl").length,
      page.querySelectorAll(".formula").length
    ].join("-");

    return { small: small, chars: chars, marks: marks, per100: per100, sig: sig, notation: notation };
  }

  /* ---------- 6. 诊断模式 ----------
     关键：双栏下「固定高度 + overflow:hidden」会让超量内容静默生成第 3 栏并被裁掉。
     因此测量时解除高度约束，读取浏览器自然平衡后的真实高度，与可用高度比较。

     可用高度要扣掉页底要点条（.takeaway）占用的空间，因为它已移出正文栏，
     单独用 margin-top:auto 锚在页底。 */
  function diag(pages) {
    var rows = [];
    var issues = [];
    var ids = new Set();
    document.querySelectorAll("[id]").forEach(function (element) {
      if (ids.has(element.id)) issues.push("重复的 ID: " + element.id);
      ids.add(element.id);
    });
    if (!document.documentElement.hasAttribute("data-math-errors")) {
      issues.push("KaTeX 未就绪，请检查本地资源");
    }

    var smallText = [];
    var emphasis = [];
    var notation = [];
    var signatures = Object.create(null);

    pages.forEach(function (page, i) {
      var body = page.querySelector(".page-body");
      var pageBox = page.getBoundingClientRect();
      var frame = body ? body.getBoundingClientRect() : pageBox;
      function issue(message) { issues.push("P" + (i + 1) + " " + message); }
      var widthOverflow = false, heightOverflow = false;
      function measureRect(rect, bounds) {
        if (!rect.width || !rect.height) return;
        widthOverflow ||= rect.left < bounds.left - 1 || rect.right > bounds.right + 1;
        heightOverflow ||= rect.top < bounds.top - 1 || rect.bottom > bounds.bottom + 1;
      }
      if (body && body.scrollWidth > body.clientWidth + 1) widthOverflow = true;
      if (body && body.scrollHeight > body.clientHeight + 1) heightOverflow = true;
      page.querySelectorAll("figure, table, .tbl-wrap, .formula, pre.code, .takeaway, .cover-mid, .cover-bot, .part-wrap").forEach(function (element) {
        if (element.scrollWidth > element.clientWidth + 1 && element.matches(".formula, pre.code, .tbl-wrap")) {
          widthOverflow = true;
        }
        var bounds = body && body.contains(element) ? frame : pageBox;
        Array.from(element.getClientRects()).forEach(function (rect) { measureRect(rect, bounds); });
      });
      page.querySelectorAll(".formula").forEach(function (element) {
        if (!element.querySelector(".katex")) issue("公式块中没有完成渲染的公式");
      });
      page.querySelectorAll("img").forEach(function (img) {
        if (!img.complete || !img.naturalWidth) issue("图片加载失败: " + (img.getAttribute("src") || "缺少地址"));
      });
      if (widthOverflow) issue("内容超宽或进入额外栏");
      if (heightOverflow) issue("实际排版超出可用高度");
      var txt = (page.innerText || "").replace(/\s+/g, "");

      var audit = auditPage(page);
      var structural = /page--(part|cover)/.test(page.className);
      if (!structural) {
        audit.small.forEach(function (s) {
          smallText.push({
            i: i + 1, kind: s.kind, px: s.px, raw: s.raw || null,
            cls: s.cls, text: s.text
          });
        });
        audit.notation.forEach(function (n) {
          notation.push({ i: i + 1, kind: n.kind, token: n.token, ctx: n.ctx });
        });
        if (audit.per100 > EMPHASIS_PER_100 && audit.chars > 200) {
          emphasis.push({ i: i + 1, per100: audit.per100, marks: audit.marks, chars: audit.chars });
        }
        if (audit.chars > 200) {
          signatures[audit.sig] = (signatures[audit.sig] || 0) + 1;
        }
      }

      var naturalMm = null, overMm = 0, fill = 0;
      if (body && GEO) {
        // 要点条在正文栏之外，需要扣掉它的高度
        var take = page.querySelector(":scope > .takeaway");
        var takeMm = 0;
        if (take) {
          var tm = take.getBoundingClientRect().height * MM_PER_IN / PX_PER_IN;
          var tmarg = parseFloat(getComputedStyle(take).marginTop) || 0;
          takeMm = tm + tmarg * MM_PER_IN / PX_PER_IN;
        }
        var avail = GEO.bodyMm - takeMm;

        var prevFlex = body.style.flex;
        var prevMinH = body.style.minHeight;
        body.style.flex = "0 0 auto";
        body.style.minHeight = "0";
        // 解除固定高度后，浏览器按 column-fill:balance 自然分配
        var rect = body.getBoundingClientRect();
        naturalMm = rect.height * MM_PER_IN / PX_PER_IN;
        body.style.flex = prevFlex;
        body.style.minHeight = prevMinH;

        overMm = naturalMm - avail;
        fill = Math.round((naturalMm / avail) * 100);
      }

      rows.push({
        i: i + 1,
        id: page.id,
        toc: page.getAttribute("data-toc") || "",
        cls: page.className,
        naturalMm: naturalMm === null ? 0 : Math.round(naturalMm * 10) / 10,
        overMm: Math.round(overMm * 10) / 10,
        fill: fill,
        txt: txt.length,
        figs: page.querySelectorAll("figure.fig").length,
        tbls: page.querySelectorAll("table.tbl").length,
        spans: page.querySelectorAll(".span-all, .page-head, .takeaway").length,
        kerr: page.querySelectorAll(".katex-error").length,
        structural: /page--(part|cover)/.test(page.className)
      });
    });

    var out = {
      pages: rows.length,
      bodyMm: GEO ? Math.round(GEO.bodyMm * 10) / 10 : 0,
      pwMm: GEO ? GEO.pwMm : 0,
      phMm: GEO ? GEO.phMm : 0,
      cols: GEO ? GEO.cols : 0,
      totalOver: rows.filter(function (r) { return r.overMm > 0.3; }).length,
      maxOver: Math.max.apply(null, rows.map(function (r) { return r.overMm; })),
      empty: rows.filter(function (r) { return r.txt < 60 && !r.structural && !r.figs && !r.tbls; }).map(function (r) { return r.i; }),
      katexErr: Number(document.documentElement.dataset.mathErrors || 0),
      issues: issues,
      smallText: smallText,
      emphasis: emphasis,
      notation: notation,
      structure: (function () {
        var total = Object.keys(signatures).reduce(function (a, k) { return a + signatures[k]; }, 0);
        var top = Object.keys(signatures).sort(function (a, b) { return signatures[b] - signatures[a]; })[0];
        return {
          total: total,
          distinct: Object.keys(signatures).length,
          topSig: top || "",
          topCount: top ? signatures[top] : 0,
          ratio: total ? Math.round((top ? signatures[top] / total : 0) * 100) : 0
        };
      })(),
      outline: pages.map(function (page) {
        return {
          cover: page.classList.contains("page--cover"),
          opener: page.classList.contains("page--part"),
          part: page.dataset.part || "",
          title: page.dataset.toc || (page.querySelector(".part-title, .sec-title") || {}).textContent || "",
          headings: Array.from(page.querySelectorAll("h3")).map(function (heading) {
            var copy = heading.cloneNode(true);
            copy.querySelectorAll(".idx, .katex-mathml").forEach(function (el) { el.remove(); });
            var box = heading.getBoundingClientRect();
            var pageBox = page.getBoundingClientRect();
            return [copy.textContent.trim(), box.left - pageBox.left, box.top - pageBox.top];
          })
        };
      }),
      detail: rows.filter(function (r) { return r.overMm > 0.3; })
        .map(function (r) {
          return { i: r.i, toc: r.toc.slice(0, 30), over: r.overMm, txt: r.txt };
        }),
      thin: rows.filter(function (r) {
        return r.overMm <= 0.3 && r.fill < 70 && !r.structural;
      }).map(function (r) {
        return { i: r.i, toc: r.toc.slice(0, 26), fill: r.fill };
      }),
      all: rows.map(function (r) {
        return [r.i, r.naturalMm, r.fill, r.txt, r.figs, r.tbls, r.kerr, r.overMm];
      })
    };
    var pre = document.createElement("pre");
    pre.id = "__diag";
    pre.style.display = "none";
    pre.textContent = "DIAG:" + JSON.stringify(out);
    document.body.appendChild(pre);
    document.title = "DIAG " + out.pages + " pages, over=" + out.totalOver;
  }

  /* ---------- 启动 ---------- */
  function boot() {
    GEO = readGeometry();
    var pages = Array.from(document.querySelectorAll("main > section.page"));
    alignHeaders(document);
    autoNumber(pages);
    var ready = document.fonts ? document.fonts.ready : Promise.resolve();
    ready.then(function () {
      if (location.hash === "#diag") diag(pages);
      var proof = location.hash.match(/^#proof=(\d+)$/);
      if (proof && pages[Number(proof[1]) - 1]) {
        document.body.classList.add("proof");
        pages[Number(proof[1]) - 1].classList.add("proof-page");
      }
    });
  }
  if (document.readyState === "complete") boot();
  else window.addEventListener("load", boot, { once: true });
})();
