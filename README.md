# eiro（絵色）

絵や写真から、Neovim と WezTerm の配色テーマを作るコマンドです。

![四季の森の絵から作った、朝と夜の8つのテーマ](examples/shiki.png)

絵の色をそのまま文字に使うと、暗すぎたり似すぎたりして読めません。
色相と鮮やかさは絵からもらい、明るさは読みやすさの基準に合わせて決めます。

- 本文は背景と 7:1 以上、コメントと構文の色は 4.5:1 以上（カーソル行の上でも）
- 構文の6色は、並べて見分けられるだけ離す
- 絵に足りない色は控えめに補い、「補った色」と表示する

## 使い方

[uv](https://docs.astral.sh/uv/) があれば、入れずに試せます。

```sh
uvx --from git+https://github.com/kodama-yuki/eiro eiro 絵.png --name mori
```

`out/` に、暗いテーマ `mori` と明るいテーマ `mori-light` ができます。

| ファイル                 | 使い方                                                                     |
| ------------------------ | -------------------------------------------------------------------------- |
| `mori.html`              | ブラウザで開いて見た目を確かめる                                           |
| `nvim/colors/*.lua`      | `~/.config/nvim/colors/` に置いて `:colorscheme mori`                      |
| `wezterm/colors/*.toml`  | `~/.config/wezterm/colors/` に置いて `config.color_scheme = "mori"`        |
| `mori.json`              | 色の一覧。ほかのツールへ渡すとき用                                         |

- `--name` は半角の英小文字、数字、`-`、`_`。省くと絵のファイル名を使うので、日本語のファイル名のときは付ける
- 読める絵は PNG、JPEG、WebP、GIF など。iPhone の HEIC と SVG は、先に変換が必要です
- `--mode dark` か `--mode light` で、片方だけ作る
- `--out` で書き出す場所を変える
- ターミナルの背景を透かしているときは、`:colorscheme` の前に `vim.g.eiro_transparent = true` を書く。透けた背景の上では、コントラストは保証できません

### 主役の色を選ぶ

似た絵から何種類も作ると、テーマどうしも似ます。そのときは絵の中の色を指定します。

```sh
uvx --from git+https://github.com/kodama-yuki/eiro eiro haru-asa.png -m light --tint c47e77 --main 8d5959 7d8437
```

- `--tint` は背景に混ぜる色味
- `--main` は主役の色を3つまで。キーワード、関数、文字列の順に使う。絵のファイル名は `--main` より前に書く

上の画像の8つは、このリポジトリを clone して `examples/shiki.sh` で作れます。

## 開発

```sh
uv run pytest
uv run ruff check
```

- `extract.py` 絵から色を取り出す
- `theme.py` 色を役割に割り当て、読みやすくする
- `export.py` ファイルに書き出す

## ライセンス

コードは MIT です。`examples/` の絵は [kodamacraft](https://kodamacraft.pages.dev/) の森を撮ったもので、MIT には含みません。
