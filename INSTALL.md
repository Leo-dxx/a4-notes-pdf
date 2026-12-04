# 安装 a4-notes-pdf 1.0.0

## 目录

把整个文件夹放进 agent 的技能发现目录即可，脚本会从 `SKILL.md` 所在位置定位包内资源，不依赖特定代理的目录变量。

| 范围 | 路径 |
|---|---|
| **全局** | `~/.agents/skills/a4-notes-pdf/` |
| 当前项目 | `.agents/skills/a4-notes-pdf/` |

`~/.workbuddy/skills/` 和 `~/.codex/skills/` 也是常见的全局位置，按你的代理选一个即可。

解压后目标目录内应直接包含 `SKILL.md`、`scripts/`、`assets/` 和 `references/`。`agents/openai.yaml` 是可选的 Codex 界面设置，其他代理可忽略。

安装后显式调用 `$a4-notes-pdf`（或 `/a4-notes-pdf`）。

## 依赖

- HTML 构建使用 Python 3.9+，不要求 Python 第三方库。
- 诊断、HTML 截图和打印需要本地 Chrome、Chromium 或 Edge，可用 `A4_CHROME` 指定路径。
- PDF 导出需要 `pypdf`。请优先选用包含该库的 Python 环境。
- 可选的 `fonttools[woff]` 用于 WOFF2 子集化。缺失时使用系统字体回退。

## 字体与 KaTeX

仓库不携带 48MB 的字体二进制。首次使用先跑：

```bash
bash scripts/fetch_assets.sh
```

脚本从各字体官方仓库下载静态实例到 `assets/fonts/`，并从 npm 拉取 KaTeX 到 `assets/katex/`。全部是开源字体（SIL OFL），可自由分发。

任何一项下载失败时，脚本会打印该项的官方仓库地址和所需文件名——手动下载后放进对应目录即可。缺字体不影响排版，只是中文会回退到系统字体；缺 KaTeX 则公式无法渲染，必须补齐。

运行方式、两次确认与清理边界见 [SKILL.md](SKILL.md)。
