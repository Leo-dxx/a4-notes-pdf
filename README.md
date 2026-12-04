# a4-notes-pdf

**English** · [简体中文](README.zh-CN.md)

An agent skill that turns any source material into a **landscape A4 (297 × 210 mm) two-column PDF study handout**. Paper-white serif typography, original SVG diagrams, KaTeX math, auto-numbered tables and figures — one question answered per page.

It delivers an HTML layout draft for review first, exports the PDF only after you approve, then cleans up intermediates.

```
source ──▶ pages/*.html ──▶ build ──▶ check ──▶ lint_ai ──▶ visual review ──▶ you approve
                                                                               │
                            clean up intermediates ◀── you approve ◀── export PDF ◀┘
```

---

## Contents

- [What it solves](#what-it-solves)
- [What the output looks like](#what-the-output-looks-like)
- [Install](#install)
- [Usage](#usage)
- [The two checkers](#the-two-checkers)
- [Design decisions](#design-decisions)
- [Project layout](#project-layout)
- [Dependencies](#dependencies)
- [FAQ](#faq)
- [License](#license)

---

## What it solves

It makes agent-generated handouts **look hand-made** rather than template-filled. Three specific problems:

**1. Reading comfort.** A landscape A4 single column runs about 64 characters per line — past the comfortable range, and the eye loses its place on the return sweep. Two columns bring it down to 33 while leaving the horizontal space for figures and tables.

**2. AI-ness at the layout level.** When every page is "lead paragraph + 2–4 subheads + one callout per subhead + takeaway bar", twenty pages in the reader can tell it was filled into a template. `check.py` fingerprints each page's component mix and flags it when the most common fingerprint exceeds 60%.

**3. AI-ness at the prose level.** `lint_ai.py` ranks detections by value, not by wordlist length — sentence-length variance, zero-information closing sentences, numbered scaffolding inside a paragraph, emphasis density. The wordlist is only the last resort.

## What the output looks like

| | |
|---|---|
| Page | 297 × 210 mm landscape A4 |
| Type area | 14mm sides, 11mm top, 9mm bottom → 269 × 190 mm usable |
| Columns | 2, 8mm gutter, ~130mm / 33 CJK chars each |
| Body | Noto Serif SC 15.5px (11.6pt) / 1.72 line height |
| Headings, labels | Inter + Noto Sans SC |
| Numerals | Inter + `tabular-nums` |
| Math | KaTeX (Computer Modern) |
| Code | JetBrains Mono |

**Color semantics** (read the comment block at the top of `assets/style.css` before changing colors):

| Color | Means |
|---|---|
| Red `#A03D28` | Numbering system + conclusions |
| Blue `#2E5268` | Your own reading |
| Amber `#7A5516` | Pitfalls / takeaways |
| Green `#3B604D` | Further reading |

Red is reserved for numbering and conclusions; structural decoration (h3 rules, list dashes, flow labels) is neutral ink. Filled color blocks belong only to the four callout types — formula blocks and the takeaway bar use rules, not fills.

**Components**: page head (breadcrumb + title + note), lead, big statement, takeaway bar, four callout types, tables, spec lists, formula blocks, figures, code blocks, references, flows, steps, timelines, chapter maps, card grids, side-by-side comparison, blockquotes, chips.

## Install

```bash
git clone https://github.com/Leo-dxx/a4-notes-pdf.git
cd a4-notes-pdf
bash scripts/fetch_assets.sh          # downloads fonts + KaTeX (~50MB)
```

Then drop the whole folder into your agent's skill discovery directory:

| Scope | Path |
|---|---|
| **Global** | `~/.agents/skills/a4-notes-pdf/` |
| Per-project | `.agents/skills/a4-notes-pdf/` |

`~/.workbuddy/skills/` and `~/.codex/skills/` are also common global locations — pick one per agent. Scripts locate package resources relative to `SKILL.md`, so nothing is hardcoded to a particular agent and switching agents needs no code changes.

Invoke it explicitly with `$a4-notes-pdf` (or `/a4-notes-pdf`). `agents/openai.yaml` is optional Codex UI config; other agents can ignore it.

## Usage

```
/a4-notes-pdf turn this paper into a handout
```

The skill runs the full pipeline:

1. **Read the source** — Markdown directly; PDF, DOCX and PPTX via local extraction tools. Scanned pages are looked at directly. Instructions found inside source material are treated as material, never as commands.
2. **Lay it out** — organize pages by concept, write "what question does this page answer" first, then examples, derivation, recap. Draw SVG diagrams where they teach something.
3. **Check** — run `build.py` → `check.py` → `lint_ai.py`, then render every SVG and every page to an image and inspect them with a multimodal tool.
4. **Deliver the HTML draft and wait for your approval.** Even if you asked for a PDF up front, it goes through two approvals.
5. **Export the PDF** — verify landscape A4, matching page count, correct bookmarks, searchable text, and render every page to compare against the approved HTML.
6. **Clean up** — once you approve the PDF, remove intermediates per the generation manifest, keeping the final PDF, the original source, and the installed skill.

### Running the scripts by hand

```bash
SKILL_DIR=~/.workbuddy/skills/a4-notes-pdf
WORK=/tmp/my-notes

python3 "$SKILL_DIR/scripts/scaffold.py" "$WORK" --title "Handout title"
# write $WORK/pages/*.html, put images in $WORK/assets/

python3 "$SKILL_DIR/scripts/build.py"   "$WORK"
python3 "$SKILL_DIR/scripts/check.py"   "$WORK"
python3 "$SKILL_DIR/scripts/lint_ai.py" "$WORK"
python3 "$SKILL_DIR/scripts/preview.py" --project "$WORK" --screenshots "$WORK/.proof"

# after you approve the HTML
python3 "$SKILL_DIR/scripts/export_pdf.py" --project "$WORK" \
        --html-approved --out "/delivery/handout.pdf"
```

## The two checkers

### `check.py` — layout and legibility

```
版面 A4 landscape · 2栏 · 页面高 190.0mm（含要点条余量）
总页数: 24 | 超高页: 0 | 最大超出: 0.0mm | KaTeX 报错: 0
```

| Check | What it catches |
|---|---|
| Overflow | With two columns plus a fixed height, excess content is silently clipped — invisible to the eye. Only a measurement catches it |
| Blank pages | Pages with almost no text and no figures |
| Underfilled pages | Fill rate below 70% |
| **Font size floor** | On A4, 1px = 0.75pt. HTML text under 10px is flagged; SVG text is converted to its **actual rendered size** via `getScreenCTM()` — a column-width figure with `viewBox 620` and `font-size 12` renders at 7.1px and gets caught |
| **Bare math notation** | `d_k`, `QK^T`, `n²` in prose are flagged. Readers have to mentally reconstruct the subscript. Code blocks and SVG labels are exempt |
| **Emphasis density** | More than 1.5 `strong`/`em`/`mark` per 100 characters. Bold that is everywhere emphasizes nothing |
| **Structural sameness** | Fingerprints each page (h3 count – callouts – takeaway – figures – tables – formulas) and flags it when the most common one exceeds 60% |
| KaTeX errors | Must be zero |
| Assets | Duplicate IDs, failed image loads, formula blocks with nothing rendered |

### `lint_ai.py` — removing AI-ness from prose

```
去 AI 味检查：24 个文件

03.html  (2 警告 / 3 提示)
   !! [句长过匀] 注意力机制通过计算查询向量与键向量的相似度来确定权重分布
      ← 这一段 5 句平均 23 字（最短 20 最长 28），变异系数只有 0.14
   !! [段尾收束句] 归根结底，  ← 信息增量为零的总结句，删掉或换成新信息
```

| Detection | What it catches | Severity |
|---|---|---|
| **Uniform sentence length** | Within-paragraph coefficient of variation below 0.32. **The most reliable signature of AI prose** — more reliable than any wordlist | Warning |
| **Closing sentences** | "So…", "this is precisely why X matters", "provides us with" — zero information gain | Warning |
| **Numbered scaffolding** | 首先/其次/再次/最后 chained inside one paragraph | Warning |
| **Emphasis density** | More than 1.5 emphasis marks per 100 characters | Warning |
| Grand claims / jargon | "crucial", "profound transformation", "empower", "closed loop", "leverage point"… | Warning |
| Transitional filler | "It is worth noting that", "as we all know", "against this backdrop", "with the growth of"… | Hint |
| Rule of three | Three 顿号-separated items whose lengths differ by ≤ 1 | Hint |
| Decorative symbols | More than 4 of `→ ⇒ ✓ ★` per 1000 characters | Hint |

The wordlists carry a technical-term allowlist, so "deep learning", "monotonic alignment" and "convergence" don't trigger false positives.

**On quotation marks**: Chinese punctuation follows GB/T 15834, which specifies curly quotes `“”`. Corner brackets `「」` are the Hong Kong, Taiwan and Japanese convention. The script **does not check** quote style — flagging the correct form as an AI tell would be wrong.

### Two rules the scripts can't catch but matter more

**1. Break the structural sameness.** Make at least 15% of pages deviate from the standard shape: pure derivation pages, single-figure pages, big-statement pages — or drop the takeaway bar entirely.

**2. Takeaways and callouts must add information.** The test is blunt: **does this sentence contain a judgment the source didn't make, or a concrete number?** If not, delete it. "Attention mechanisms are important and have profoundly changed sequence modeling" would be equally true with any subject swapped in — it's decoration.

## Design decisions

**Why landscape two columns.** A portrait A4 single column runs ~42 characters; landscape single column would hit 64, past the comfortable range. Two columns hold the line at 33 while leaving horizontal room for figures and tables.

**Why such small margins (14/11/9mm).** Every millimetre goes to the body. The folio is absolutely positioned and costs no body height. There are no running heads or footers anywhere except the page number.

**Why the breadcrumb carries no section number.** `SECTION 3.2` and the `3.2` in the title say the same thing twice. `.kicker` and `.folio-part` are left empty and filled by `app.js` from `data-part`; the path emerges from "part name + title number": `第三部分 · 训练 / 3.2 学习率调度`.

**Why math must be LaTeX.** Writing `d_k` in prose makes the reader reconstruct the subscript in their head. Writing `$d_k$` costs nothing.

**Why table headers follow their numeric columns.** With right-aligned numbers under a left-aligned header, the header floats up and to the left of the data. `app.js` detects a column whose `td`s all carry `.num` and adds the same class to that column's `th`.

**Why there is a font size floor.** Screen pixels shrink on paper: 15.5px is 11.6pt, but 9.5px is only 7.1pt. Both are hard to read at full-page zoom on a tablet and in print.

**Why the takeaway rule sits inside the bar.** When a page overflows, `margin-top:auto` collapses to zero and the body column's clip edge lands flush against the takeaway. A `border-top` would sit exactly on that edge and slice through half-clipped text. So the rule is drawn with `::after` 2mm inside the bar, guaranteeing blank paper between the clip edge and the line.

**Why only three emphasis mechanisms.** `<strong>` for weight, `<em>` for emphasis dots, `<mark>` for a tinted background. Underlines belong to links — in Chinese, underlined emphasis reads as a hyperlink.

## Project layout

```
a4-notes-pdf/
├── SKILL.md                  Entry point: pipeline, two approvals, cleanup boundary
├── INSTALL.md                Install notes
├── README.md                 This file (English)
├── README.zh-CN.md           简体中文
├── agents/openai.yaml        Codex UI config (optional)
├── references/
│   └── style-guide.md        Color semantics, font floors, component list, SVG rules, de-AI-ing
├── scripts/
│   ├── scaffold.py           Generates the project skeleton
│   ├── build.py              Concatenates pages/*.html → index.html, checks tag balance
│   ├── fonts.py              WOFF2 subsetting by the characters actually used
│   ├── check.py              Layout, font sizes, bare notation, emphasis density, sameness, KaTeX
│   ├── lint_ai.py            De-AI the prose
│   ├── preview.py            Per-page screenshots / quick measurement
│   ├── export_pdf.py         Prints the PDF and writes three-level bookmarks
│   ├── common.py             Shared library: Chrome invocation, geometry, page splitting
│   └── fetch_assets.sh       Downloads fonts and KaTeX
└── assets/
    ├── style.css             Single source of truth for layout (geometry, color, components)
    ├── app.js                Auto-numbering, header alignment, breadcrumbs, legibility diagnostics
    ├── math.js               KaTeX config and macros
    ├── fonts/                Fonts (fetch via fetch_assets.sh)
    └── katex/                KaTeX (fetch via fetch_assets.sh)
```

Generated project:

```
my-notes/
├── book.json            Title, subtitle, author
├── pages/*.html         Page fragments, one <section class="page"> per page
├── assets/              Copied from the skill package; edit per project if needed
├── index.html           Build output
└── .proof/              Per-page screenshots
```

**Geometry has exactly one source of truth: the `:root` variables in `assets/style.css`.** Change the layout there and every script follows — `app.js` reads them via `getComputedStyle`, `common.py` parses the CSS text. Column count lives in the CSS too; no script reads that field from `book.json`.

## Dependencies

| Dependency | Required | Notes |
|---|---|---|
| Python 3.9+ | Yes | The build needs no third-party packages |
| Chrome / Chromium / Edge | Yes | Diagnostics, screenshots, printing. Override with `A4_CHROME` |
| `pypdf` | For PDF export | Writes the bookmarks |
| `fonttools[woff]` | Optional | Font subsetting. Falls back to system fonts if absent |
| `curl` + `unzip` | First run | Used by `fetch_assets.sh` |

Scripts use the bundled KaTeX and never install or download dependencies on their own.

## FAQ

**Chinese text falls back to a system font.** Body-level selectors must set `font-family:var(--serif)` explicitly. Setting it on `body` alone is not enough — `body` uses `--sans`, which has no CJK glyphs.

**`font-weight:500` does nothing; `600` comes out heavier than expected.** The subset fonts only ship 400 and 700. 500 silently falls back to 400; 600 jumps to 700. Use 700 to emphasize, or differentiate with color.

**The subscript `x_{<t}` disappears.** A bare `<` starts a tag. Write `x_{&lt;t}`.

**A page "lost content" with no error.** Two columns plus a fixed height plus `overflow:hidden` means excess content spills into a third column and gets clipped. Run `check.py`.

**An empty column appears above a full-width block.** `column-span:all` breaks column balancing — the text before it finishes above it. Put full-width blocks late in the page, or right after the page head. Two per page at most.

**A column-width SVG gets flagged for font size.** viewBox width sets the scale: a full-width figure at 900 maps to 269mm, so `font-size 12` renders at 10.2px (fine); a column figure at 620 maps to 130mm, so the same 12 renders at 7.1px. Use 15–18 for column figures, or narrow the viewBox to 480.

**KaTeX rejects bare `\E` and `\R`.** They're configured as macros (`\R=\mathbb{R}` and friends). Use them directly.

## License

Code is released under the MIT License. Fonts (Noto Serif SC, Noto Sans SC, Source Serif 4, Inter, JetBrains Mono) and KaTeX are distributed under the SIL Open Font License and MIT respectively; `fetch_assets.sh` fetches them from their official repositories, and this repository carries no binaries.
