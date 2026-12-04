#!/usr/bin/env bash
# 下载 a4-notes-pdf 需要的字体与 KaTeX。
#
# 仓库不携带 48MB 的字体二进制（思源宋体/黑体单文件就 10–14MB）。
# 全部是 SIL OFL 开源字体，从各自官方仓库拉取静态实例。
#
# 用法:
#   bash scripts/fetch_assets.sh            # 下载缺失的
#   bash scripts/fetch_assets.sh --force    # 全部重下
#
# 任何一项失败都会打印官方仓库地址和所需文件名，手动下载放进对应目录即可。
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FONT_DIR="$SKILL_DIR/assets/fonts"
KATEX_DIR="$SKILL_DIR/assets/katex"
FORCE=0
[ "${1:-}" = "--force" ] && FORCE=1

mkdir -p "$FONT_DIR" "$KATEX_DIR"
FAIL=0

fetch() {  # fetch <目标文件> <URL> <官方仓库> <需要的文件名>
  local dst="$1" url="$2" repo="$3" name="$4"
  if [ -s "$dst" ] && [ "$FORCE" -eq 0 ]; then
    printf '  ✓ %-30s 已存在\n' "$name"
    return 0
  fi
  printf '  ↓ %-30s' "$name"
  if curl -fsSL --max-time 300 --retry 2 -o "$dst" "$url" 2>/dev/null && [ -s "$dst" ]; then
    printf ' %s\n' "$(du -h "$dst" | cut -f1)"
    return 0
  fi
  rm -f "$dst"
  printf ' 失败\n'
  printf '      手动下载: %s\n' "$repo"
  printf '      放到:     assets/fonts/%s\n' "$name"
  FAIL=1
}

echo "字体 → assets/fonts/"

# 思源宋体 / 思源黑体：noto-cjk 仓库提供 SC 静态 OTF
NOTO_CJK="https://github.com/notofonts/noto-cjk/raw/main"
fetch "$FONT_DIR/NotoSerifSC-Regular.ttf" \
  "$NOTO_CJK/Serif/SubsetOTF/SC/NotoSerifSC-Regular.otf" \
  "https://github.com/notofonts/noto-cjk/tree/main/Serif/SubsetOTF/SC" \
  "NotoSerifSC-Regular.ttf"
fetch "$FONT_DIR/NotoSerifSC-Bold.ttf" \
  "$NOTO_CJK/Serif/SubsetOTF/SC/NotoSerifSC-Bold.otf" \
  "https://github.com/notofonts/noto-cjk/tree/main/Serif/SubsetOTF/SC" \
  "NotoSerifSC-Bold.ttf"
fetch "$FONT_DIR/NotoSansSC-Regular.ttf" \
  "$NOTO_CJK/Sans/SubsetOTF/SC/NotoSansSC-Regular.otf" \
  "https://github.com/notofonts/noto-cjk/tree/main/Sans/SubsetOTF/SC" \
  "NotoSansSC-Regular.ttf"
fetch "$FONT_DIR/NotoSansSC-Bold.ttf" \
  "$NOTO_CJK/Sans/SubsetOTF/SC/NotoSansSC-Bold.otf" \
  "https://github.com/notofonts/noto-cjk/tree/main/Sans/SubsetOTF/SC" \
  "NotoSansSC-Bold.ttf"

# Source Serif 4：Adobe 官方仓库
SRC_SERIF="https://github.com/adobe-fonts/source-serif/raw/release"
fetch "$FONT_DIR/SourceSerif4-Regular.ttf" \
  "$SRC_SERIF/TTF/SourceSerif4-Regular.ttf" \
  "https://github.com/adobe-fonts/source-serif/tree/release/TTF" \
  "SourceSerif4-Regular.ttf"
fetch "$FONT_DIR/SourceSerif4-Bold.ttf" \
  "$SRC_SERIF/TTF/SourceSerif4-Bold.ttf" \
  "https://github.com/adobe-fonts/source-serif/tree/release/TTF" \
  "SourceSerif4-Bold.ttf"

# Inter / JetBrains Mono：官方 release 是 zip，解压取 TTF
fetch_from_zip() {  # fetch_from_zip <目标文件> <zip URL> <zip 内路径> <官方仓库> <文件名>
  local dst="$1" url="$2" inner="$3" repo="$4" name="$5"
  if [ -s "$dst" ] && [ "$FORCE" -eq 0 ]; then
    printf '  ✓ %-30s 已存在\n' "$name"
    return 0
  fi
  printf '  ↓ %-30s' "$name"
  local tmp
  tmp="$(mktemp -d)"
  if curl -fsSL --max-time 300 --retry 2 -o "$tmp/p.zip" "$url" 2>/dev/null \
     && unzip -qq -j "$tmp/p.zip" "$inner" -d "$tmp" 2>/dev/null \
     && [ -s "$tmp/$(basename "$inner")" ]; then
    mv "$tmp/$(basename "$inner")" "$dst"
    printf ' %s\n' "$(du -h "$dst" | cut -f1)"
    rm -rf "$tmp"
    return 0
  fi
  rm -rf "$tmp"
  printf ' 失败\n'
  printf '      手动下载: %s\n' "$repo"
  printf '      解压取:   %s\n' "$inner"
  printf '      放到:     assets/fonts/%s\n' "$name"
  FAIL=1
}

fetch_from_zip "$FONT_DIR/Inter-Regular.ttf" \
  "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip" \
  "extras/ttf/Inter-Regular.ttf" \
  "https://github.com/rsms/inter/releases" "Inter-Regular.ttf"
fetch_from_zip "$FONT_DIR/Inter-SemiBold.ttf" \
  "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip" \
  "extras/ttf/Inter-SemiBold.ttf" \
  "https://github.com/rsms/inter/releases" "Inter-SemiBold.ttf"
fetch_from_zip "$FONT_DIR/JetBrainsMono-Regular.ttf" \
  "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip" \
  "fonts/ttf/JetBrainsMono-Regular.ttf" \
  "https://github.com/JetBrains/JetBrainsMono/releases" "JetBrainsMono-Regular.ttf"
fetch_from_zip "$FONT_DIR/JetBrainsMono-Bold.ttf" \
  "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip" \
  "fonts/ttf/JetBrainsMono-Bold.ttf" \
  "https://github.com/JetBrains/JetBrainsMono/releases" "JetBrainsMono-Bold.ttf"

echo
echo "KaTeX → assets/katex/"
KATEX_VER="0.16.11"
if [ -s "$KATEX_DIR/katex.min.js" ] && [ "$FORCE" -eq 0 ]; then
  echo "  ✓ katex 已存在"
else
  printf '  ↓ katex %-24s' "$KATEX_VER"
  tmp="$(mktemp -d)"
  if curl -fsSL --max-time 300 --retry 2 -o "$tmp/k.tgz" \
       "https://registry.npmjs.org/katex/-/katex-$KATEX_VER.tgz" 2>/dev/null \
     && tar -xzf "$tmp/k.tgz" -C "$tmp" 2>/dev/null; then
    cp -R "$tmp/package/dist/." "$KATEX_DIR/"
    rm -f "$KATEX_DIR/"*.mjs "$KATEX_DIR/"*.map
    printf ' %s\n' "$(du -sh "$KATEX_DIR" | cut -f1)"
  else
    printf ' 失败\n'
    printf '      手动下载: https://github.com/KaTeX/KaTeX/releases/tag/v%s\n' "$KATEX_VER"
    printf '      把 dist/ 的内容整个放进 assets/katex/\n'
    FAIL=1
  fi
  rm -rf "$tmp"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "全部就绪。"
else
  echo "有项目缺失。缺字体只影响中文回退；缺 KaTeX 则公式无法渲染，必须补齐。"
  exit 1
fi
