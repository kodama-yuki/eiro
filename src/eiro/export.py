"""テーマをファイルにする。"""

import base64
import html
import io
import json
from pathlib import Path

from PIL import Image

from .color import contrast, lch_to_hex
from .extract import Swatch
from .theme import SYNTAX, Theme

_LUA = """\
-- __NAME__: eiro が絵から作った配色
-- 使い方: このファイルを ~/.config/nvim/colors/ に置いて :colorscheme __NAME__
-- 背景を透かすとき: 読み込む前に vim.g.eiro_transparent = true

vim.cmd("highlight clear")
vim.o.termguicolors = true
vim.o.background = "__MODE__"
vim.g.colors_name = "__NAME__"

local c = {
__COLORS__
}
local bg = vim.g.eiro_transparent and "NONE" or c.bg

local groups = {
  -- 画面
  Normal = { fg = c.fg, bg = bg },
  NormalFloat = { fg = c.fg, bg = c.bg_float },
  FloatBorder = { fg = c.border, bg = c.bg_float },
  FloatTitle = { fg = c.keyword, bg = c.bg_float, bold = true },
  Cursor = { fg = c.bg, bg = c.fg },
  CursorLine = { bg = c.bg_line },
  CursorColumn = { bg = c.bg_line },
  ColorColumn = { bg = c.bg_line },
  LineNr = { fg = c.border },
  CursorLineNr = { fg = c.keyword, bold = true },
  SignColumn = { bg = bg },
  WinSeparator = { fg = c.border },
  StatusLine = { fg = c.fg, bg = c.bg_float },
  StatusLineNC = { fg = c.comment, bg = c.bg_float },
  TabLine = { fg = c.comment, bg = c.bg_float },
  TabLineFill = { bg = c.bg_float },
  TabLineSel = { fg = c.fg, bg = c.bg_line, bold = true },
  Visual = { bg = c.bg_visual },
  Search = { fg = c.bg, bg = c.warn },
  CurSearch = { fg = c.bg, bg = c.keyword },
  IncSearch = { link = "CurSearch" },
  MatchParen = { fg = c.warn, bold = true, underline = true },
  Pmenu = { fg = c.fg, bg = c.bg_float },
  PmenuSel = { bg = c.bg_visual, bold = true },
  PmenuSbar = { bg = c.bg_line },
  PmenuThumb = { bg = c.border },
  Folded = { fg = c.fg_dim, bg = c.bg_line },
  NonText = { fg = c.border },
  Whitespace = { fg = c.faint },
  EndOfBuffer = { fg = c.border },
  Directory = { fg = c.func },
  Title = { fg = c.keyword, bold = true },
  Question = { fg = c.add },
  MoreMsg = { fg = c.add },
  ModeMsg = { fg = c.fg_dim },
  ErrorMsg = { fg = c.error },
  WarningMsg = { fg = c.warn },

  -- 構文
  Comment = { fg = c.comment, italic = true },
  Keyword = { fg = c.keyword },
  Statement = { fg = c.keyword },
  PreProc = { fg = c.keyword },
  Function = { fg = c.func },
  String = { fg = c.string },
  Type = { fg = c.type },
  Constant = { fg = c.const },
  Identifier = { fg = c.fg },
  Operator = { fg = c.op },
  Delimiter = { fg = c.fg_dim },
  Special = { fg = c.special },
  Underlined = { fg = c.info, underline = true },
  Todo = { fg = c.bg, bg = c.warn, bold = true },
  Error = { fg = c.error },
  ["@variable"] = { fg = c.fg },
  ["@variable.builtin"] = { fg = c.const },
  ["@variable.parameter"] = { fg = c.param },
  ["@variable.member"] = { fg = c.prop },
  ["@property"] = { fg = c.prop },
  ["@constructor"] = { fg = c.type },
  ["@function.builtin"] = { fg = c.func },
  ["@tag"] = { fg = c.keyword },
  ["@tag.builtin"] = { fg = c.keyword },
  ["@tag.attribute"] = { fg = c.prop },
  ["@tag.delimiter"] = { fg = c.fg_dim },
  ["@markup.heading"] = { fg = c.keyword, bold = true },
  ["@markup.link"] = { fg = c.info, underline = true },
  ["@markup.raw"] = { fg = c.string },

  -- 診断と差分
  DiagnosticError = { fg = c.error },
  DiagnosticWarn = { fg = c.warn },
  DiagnosticInfo = { fg = c.info },
  DiagnosticHint = { fg = c.hint },
  DiagnosticOk = { fg = c.add },
  DiagnosticUnderlineError = { sp = c.error, undercurl = true },
  DiagnosticUnderlineWarn = { sp = c.warn, undercurl = true },
  DiagnosticUnderlineInfo = { sp = c.info, undercurl = true },
  DiagnosticUnderlineHint = { sp = c.hint, undercurl = true },
  Added = { fg = c.add },
  Changed = { fg = c.change },
  Removed = { fg = c.delete },
  DiffAdd = { bg = c.diff_add },
  DiffChange = { bg = c.diff_change },
  DiffDelete = { bg = c.diff_delete },
  DiffText = { bg = c.diff_text },
}

for name, spec in pairs(groups) do
  vim.api.nvim_set_hl(0, name, spec)
end

for i, value in ipairs({ __ANSI__ }) do
  vim.g["terminal_color_" .. (i - 1)] = value
end
"""


def neovim(theme: Theme) -> str:
    lines = "\n".join(f'  {k} = "{v}",' for k, v in theme.colors.items())
    return (
        _LUA.replace("__COLORS__", lines)
        .replace("__ANSI__", ", ".join(f'"{v}"' for v in theme.ansi))
        .replace("__MODE__", theme.mode)
        .replace("__NAME__", theme.name)
    )


def wezterm(theme: Theme) -> str:
    c = theme.colors

    def row(values: list[str]) -> str:
        return "[" + ", ".join(f'"{v}"' for v in values) + "]"

    return f"""\
# {theme.name}: eiro が絵から作った配色
# 使い方: ~/.config/wezterm/colors/ に置いて config.color_scheme = "{theme.name}"
[colors]
foreground = "{c["fg"]}"
background = "{c["bg"]}"
cursor_fg = "{c["bg"]}"
cursor_bg = "{c["fg"]}"
cursor_border = "{c["fg"]}"
selection_fg = "{c["fg"]}"
selection_bg = "{c["bg_visual"]}"
split = "{c["border"]}"
scrollbar_thumb = "{c["border"]}"
ansi = {row(theme.ansi[:8])}
brights = {row(theme.ansi[8:])}

[colors.tab_bar]
background = "{c["bg_float"]}"
active_tab = {{ bg_color = "{c["bg_line"]}", fg_color = "{c["fg"]}" }}
inactive_tab = {{ bg_color = "{c["bg_float"]}", fg_color = "{c["fg_dim"]}" }}
new_tab = {{ bg_color = "{c["bg_float"]}", fg_color = "{c["fg_dim"]}" }}

[metadata]
name = "{theme.name}"
"""


_SAMPLE = [
    [("comment", "// 森の木を、日付から育てる")],
    [
        ("keyword", "import"),
        ("fg", " { "),
        ("fg", "leaves"),
        ("fg", " } "),
        ("keyword", "from"),
        ("fg", " "),
        ("string", '"./leaves.js"'),
    ],
    [],
    [("keyword", "export class"), ("fg", " "), ("type", "Tree"), ("fg", " {")],
    [
        ("fg", "  "),
        ("func", "grow"),
        ("fg_dim", "("),
        ("fg", "days"),
        ("fg_dim", " = "),
        ("const", "30"),
        ("fg_dim", ") {"),
    ],
    [
        ("fg", "    "),
        ("keyword", "const"),
        ("fg", " height "),
        ("fg_dim", "= "),
        ("type", "Math"),
        ("fg_dim", "."),
        ("func", "min"),
        ("fg_dim", "("),
        ("fg", "days "),
        ("fg_dim", "* "),
        ("const", "0.4"),
        ("fg_dim", ", "),
        ("const", "12"),
        ("fg_dim", ");"),
    ],
    [
        ("fg", "    "),
        ("keyword", "if"),
        ("fg_dim", " (!"),
        ("fg", "height"),
        ("fg_dim", ") "),
        ("keyword", "return"),
        ("fg", " "),
        ("const", "null"),
        ("fg_dim", ";"),
    ],
    [
        ("fg", "    "),
        ("keyword", "return"),
        ("fg", " { "),
        ("prop", "height"),
        ("fg", ", "),
        ("prop", "leaves"),
        ("fg_dim", ": "),
        ("func", "leaves"),
        ("fg_dim", "("),
        ("fg", "height"),
        ("fg_dim", "), "),
        ("prop", "name"),
        ("fg_dim", ": "),
        ("string", "`${days}日目`"),
        ("fg", " };"),
    ],
    [("fg", "  }")],
    [("fg", "}")],
]


def _thumb(path: Path) -> str:
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((900, 520))
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


_LABELS = dict(
    zip(SYNTAX, ("キーワード", "関数", "文字列", "型", "定数", "プロパティ"), strict=True)
)


def _panel(theme: Theme) -> str:
    c = theme.colors
    rows = []
    for i, line in enumerate(_SAMPLE):
        code = "".join(f'<span style="color:{c[r]}">{html.escape(t)}</span>' for r, t in line)
        style = f"background:{c['bg_line']}" if i == 5 else ""
        number = c["keyword"] if i == 5 else c["border"]
        rows.append(
            f'<div class="l" style="{style}"><i style="color:{number}">{i + 1}</i>{code}</div>'
        )
    chips = "".join(
        f'<li><b style="background:{c[r]}"></b><span>{_LABELS[r]}'
        f"{'（補った色）' if r in theme.borrowed else ''}<br><code>{c[r]}</code> "
        f"{contrast(c[r], c['bg']):.1f}</span></li>"
        for r in SYNTAX
    )
    marks = "".join(
        f'<span style="color:{c[r]}">● {t}</span>'
        for r, t in (("error", "エラー"), ("warn", "警告"), ("info", "情報"), ("add", "成功"))
    )
    label = "暗いテーマ" if theme.mode == "dark" else "明るいテーマ"
    return f"""<section style="background:{c["bg"]};color:{c["fg"]}">
<h2 style="color:{c["fg_dim"]};background:{c["bg_float"]}">{label} <code>{theme.name}</code></h2>
<pre>{"".join(rows)}</pre>
<p class="marks" style="background:{c["bg_float"]}">{marks}</p>
<ul style="color:{c["fg_dim"]}">{chips}</ul></section>"""


def preview(image: Path, swatches: list[Swatch], themes: list[Theme]) -> str:
    bars = "".join(
        f'<i style="background:{lch_to_hex(s.lch)};flex:{max(s.share, 0.012):.4f}"></i>'
        for s in sorted(swatches, key=lambda s: s.lch[2])
    )
    title = html.escape(image.stem)
    return f"""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} の配色</title>
<style>
*{{box-sizing:border-box;margin:0}}
body{{font:14px/1.6 system-ui,sans-serif;background:#e9e8e6;color:#222;padding:24px}}
main{{max-width:1240px;margin:auto;display:grid;gap:16px}}
header{{display:grid;gap:10px;justify-items:center}}
header img{{max-width:100%;max-height:260px;background:#fff}}
.bar{{display:flex;height:22px;width:100%}}
.themes{{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr))}}
section{{overflow:hidden;border-radius:6px}}
h2{{font-size:13px;font-weight:500;padding:8px 16px}}
pre,code{{font-family:"JetBrains Mono",Menlo,Consolas,monospace}}
pre{{font-size:13px;line-height:1.75;padding:12px 0;overflow-x:auto}}
.l{{padding-right:16px;min-height:1.75em;width:max-content;min-width:100%}}
.l i{{display:inline-block;width:44px;padding-right:16px;text-align:right;font-style:normal}}
.marks{{padding:6px 16px;display:flex;gap:18px;flex-wrap:wrap}}
ul{{list-style:none;padding:14px 16px;display:grid;gap:10px;grid-template-columns:repeat(3,1fr)}}
li{{display:flex;gap:8px;font-size:12px}}li b{{width:26px;height:38px;border-radius:3px;flex:none}}
@media(max-width:560px){{body{{padding:12px}}ul{{grid-template-columns:repeat(2,1fr)}}}}
</style><main><header><img alt="{title}" src="data:image/png;base64,{_thumb(image)}">
<div class="bar" title="絵から取り出した色">{bars}</div></header>
<div class="themes">{"".join(_panel(t) for t in themes)}</div>
<p>数字は背景とのコントラスト比です。4.5 以上が、小さな文字を読める目安です。</p></main></html>"""


def write_all(out: Path, image: Path, swatches: list[Swatch], themes: list[Theme]) -> list[Path]:
    files = {}
    for t in themes:
        files[out / "nvim" / "colors" / f"{t.name}.lua"] = neovim(t)
        files[out / "wezterm" / "colors" / f"{t.name}.toml"] = wezterm(t)
    first = themes[0].name.removesuffix("-light")
    files[out / f"{first}.html"] = preview(image, swatches, themes)
    files[out / f"{first}.json"] = (
        json.dumps(
            [
                {
                    "name": t.name,
                    "mode": t.mode,
                    "colors": t.colors,
                    "ansi": t.ansi,
                    "borrowed": t.borrowed,
                }
                for t in themes
            ],
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return list(files)
