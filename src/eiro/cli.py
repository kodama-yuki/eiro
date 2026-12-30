"""コマンドの入口。"""

import argparse
import re
import sys
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .color import contrast, hex_to_rgb
from .export import write_all
from .extract import extract
from .theme import SYNTAX, build, check


def _chip(value: str) -> str:
    r, g, b = (round(v * 255) for v in hex_to_rgb(value))
    return f"\x1b[48;2;{r};{g};{b}m    \x1b[0m"


def _reason(error: Exception) -> str:
    match error:
        case FileNotFoundError():
            return "ファイルが見つかりません"
        case IsADirectoryError():
            return "フォルダではなく、絵のファイルを指定してください"
        case PermissionError():
            return "ファイルを開く許可がありません"
        case UnidentifiedImageError():
            return "対応していない形式です。PNG、JPEG、WebP などに変換してください（HEIC と SVG は読めません）"
        case Image.DecompressionBombError():
            return "絵が大きすぎます。縮小してから試してください"
        case ValueError():
            return str(error)
    return f"ファイルが壊れているかもしれません（{error}）"


def _color(value: str) -> str:
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", value):
        raise argparse.ArgumentTypeError(
            f"「{value}」は色として読めません（例: c47e77）。絵のファイル名は --main より前に書いてください"
        )
    return "#" + value.lstrip("#").lower()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="eiro", description="絵や写真から、Neovim と WezTerm の配色テーマを作ります"
    )
    parser.add_argument("image", type=Path, help="元にする絵や写真")
    parser.add_argument("-n", "--name", help="テーマの名前（半角の英小文字・数字・ハイフン）")
    parser.add_argument("-o", "--out", type=Path, default=Path("out"), help="書き出す場所")
    parser.add_argument("-m", "--mode", choices=("dark", "light", "both"), default="both")
    parser.add_argument(
        "--main",
        type=_color,
        nargs="+",
        default=[],
        metavar="#色",
        help="主役にする色を3つまで。キーワード、関数、文字列の順に使う",
    )
    parser.add_argument("--tint", type=_color, metavar="#色", help="背景に混ぜる色味")
    args = parser.parse_args(argv)
    if len(args.main) > 3:
        parser.error("--main に付けられる色は3つまでです")

    name = args.name or re.sub(r"[ .]+", "-", args.image.stem.lower())
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
        parser.error(
            f"「{name}」はテーマの名前に使えません。半角の英小文字、数字、-、_ で、--name aki-yugata のように付けてください"
        )
    warnings.simplefilter("ignore", Image.DecompressionBombWarning)
    try:
        swatches = extract(args.image)
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        print(f"絵を読めませんでした: {_reason(e)}", file=sys.stderr)
        return 1

    modes = ("dark", "light") if args.mode == "both" else (args.mode,)
    # 片方だけ作るときは、付けた名前をそのまま使う
    names = (name, f"{name}-light") if args.mode == "both" else (name,)
    themes = [
        build(n, swatches, m, args.main, args.tint) for n, m in zip(names, modes, strict=True)
    ]
    for t in themes:
        print(f"\n{t.name}")
        for role in ("bg", "fg", "comment", *SYNTAX):
            value = t.colors[role]
            note = "  絵に無いので補った色" if role in t.borrowed else ""
            print(f"  {_chip(value)} {value} {contrast(value, t.colors['bg']):4.1f}  {role}{note}")
        for problem in check(t):
            print(f"  注意: {problem}")
    print()
    try:
        paths = write_all(args.out, name, args.image, swatches, themes)
    except OSError as e:
        print(f"{args.out} に書き出せませんでした: {e.strerror}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
