"""取り出した色を、読めるテーマに組み立てる。

絵の色をそのまま文字に使うと、暗すぎたり似すぎたりして読めない。
色相と鮮やかさは絵からもらい、明るさはこちらで決める。
"""

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from .color import LCH, contrast, distance, hex_to_lch, hue_gap, lch_to_hex
from .extract import MIN_CHROMA, Swatch

SYNTAX = ("keyword", "func", "string", "type", "const", "prop")

MAIN_ROLES = ("keyword", "func", "string")

TEXT_CONTRAST = 7.0
SYNTAX_CONTRAST = 4.5
MIN_DISTANCE = 0.08  # 構文の色どうしの最低の離れ具合

# 決まった意味を持つ色の、色相の目安
MEANINGS = {"red": 25, "yellow": 85, "green": 140, "cyan": 195, "blue": 255, "magenta": 340}


@dataclass
class Theme:
    name: str
    mode: str  # "dark" か "light"
    colors: dict[str, str]
    ansi: list[str]
    borrowed: list[str] = field(default_factory=list)  # 絵に無く、補った構文の色


def _fit(lch: LCH, against: str, ratio: float, dark: bool) -> str:
    """against の上で ratio 以上になるまで、明るさだけを動かす。"""
    L, c, h = lch
    step = 0.005 if dark else -0.005
    while 0 <= L <= 1:
        value = lch_to_hex((L, c, h))
        if contrast(value, against) >= ratio:
            return value
        L += step
    return "#ffffff" if dark else "#000000"


def _background(swatches: list[Swatch], dark: bool) -> LCH:
    """テーマの向きに近い明るさの色から、背景の色味を決める。"""

    def score(s: Swatch) -> float:
        L, c, _ = s.lch
        near = 1 - L if dark else L
        return math.sqrt(s.share) * near**2 * (0.3 + min(c, 0.08) / 0.08)

    _, c, h = max(swatches, key=score).lch
    return (0.215, min(c, 0.022), h) if dark else (0.962, min(c, 0.016), h)


def _picked_hues(swatches: list[Swatch], chosen: list[LCH]) -> list[LCH]:
    """選ばれた色のあとに、目立つ色から順に、色相の離れたものを最大6つ選ぶ。"""
    vivid = [s for s in swatches if s.lch[1] >= MIN_CHROMA and 0.15 < s.lch[0] < 0.97]

    def salience(s: Swatch) -> float:
        return s.lch[1] * s.share**0.3

    picked = list(chosen)
    for s in sorted(vivid, key=salience, reverse=True):
        if len(picked) < len(SYNTAX) and all(hue_gap(s.lch[2], p[2]) >= 20 for p in picked):
            picked.append(s.lch)
    return picked


def _fill_hues(picked: list[LCH]) -> list[LCH]:
    """足りない色相を、いちばん広い隙間の、絵の色に近い側へ補う。"""
    if not picked:  # 白黒の絵
        picked = [(0.6, 0.06, 60.0)]
        filled = list(picked)
    else:
        filled = list(picked)
    chroma = min(sorted(p[1] for p in picked)[len(picked) // 2], 0.065)  # 補う色は控えめに
    while len(filled) < len(SYNTAX):
        hues = sorted(p[2] for p in filled)
        gaps = [((hues[(i + 1) % len(hues)] - h) % 360 or 360, h) for i, h in enumerate(hues)]
        width, start = max(gaps)
        filled.append((0.7, chroma, (start + min(width / 2, 55)) % 360))
    return filled


def _spread(hues: list[LCH], line: str, dark: bool) -> list[str]:
    """明るさを2〜3段にずらした組み合わせから、いちばん近い2色が最も離れるものを選ぶ。"""
    levels = (0.70, 0.77, 0.84) if dark else (0.40, 0.46, 0.52)
    options = []
    for L0, c, h in hues:
        c = min(max(c, 0.06), 0.15)
        options.append(
            [(_fit((lv, c, h), line, SYNTAX_CONTRAST, dark), abs(lv - L0)) for lv in levels]
        )
    pair = {}
    for (i, a), (j, b) in itertools.combinations(enumerate(options), 2):
        for (x, _), (y, _) in itertools.product(a, b):
            pair[i, x, j, y] = distance(x, y)

    def score(combo) -> float:
        closest = min(
            pair[i, a[0], j, b[0]] for (i, a), (j, b) in itertools.combinations(enumerate(combo), 2)
        )
        return min(closest, 0.10) - 0.02 * sum(c[1] for c in combo)

    return [value for value, _ in max(itertools.product(*options), key=score)]


def _assign(values: list[str], borrowed: set[str], chosen: int) -> dict[str, str]:
    """役割へ割り当てる。文字列は緑か黄、キーワードは絵の主役の色を優先する。"""
    left = list(values)
    roles = {role: left.pop(0) for role in MAIN_ROLES[: max(1, chosen)]}
    wants = {"string": 125, "func": 250, "type": 85, "const": 45, "prop": 195}
    for role, hue in wants.items():
        if role in roles:
            continue

        # 画面でよく出る役割（文字列・関数）には、できるだけ絵の色を使う
        def cost(v: str, role=role, hue=hue) -> float:
            extra = 60 if v in borrowed and role in ("string", "func") else 0
            return hue_gap(hex_to_lch(v)[2], hue) + extra

        best = min(left, key=cost)
        left.remove(best)
        roles[role] = best
    return roles


def _meaning(name: str, swatches: list[Swatch], line: str, dark: bool, chroma: float) -> str:
    """赤＝エラーのような意味のある色。近い色相が絵にあれば寄せ、無ければ目安の色相を使う。"""
    hue = MEANINGS[name]
    near = [s for s in swatches if s.lch[1] >= MIN_CHROMA and hue_gap(s.lch[2], hue) <= 20]
    if near:
        _, c, hue = max(near, key=lambda s: s.lch[1] * s.share**0.3).lch
        chroma = max(c, chroma)
    if name == "red":
        chroma = max(chroma, 0.13)
    return _fit((0.72 if dark else 0.48, min(chroma, 0.16), hue), line, SYNTAX_CONTRAST, dark)


def build(
    name: str,
    swatches: list[Swatch],
    mode: str = "dark",
    main: Sequence[str] = (),
    tint: str | None = None,
) -> Theme:
    """main はキーワード、関数、文字列の順に使う主役の色。tint は背景に混ぜる色味。"""
    dark = mode == "dark"
    L, c, h = _background(swatches, dark)
    if tint:
        _, c, h = hex_to_lch(tint)
        c = min(c, 0.032 if dark else 0.013)
    up = 1 if dark else -1

    def surface(delta: float, extra: float = 0.0) -> str:
        return lch_to_hex((L + delta, c + extra, h))

    chosen = [(x, max(y, 0.085 if dark else 0.12), z) for x, y, z in map(hex_to_lch, main)]
    picked = _picked_hues(swatches, chosen)
    main_hue = picked[0][2] if picked else h
    colors = {
        "bg": surface(0),
        "bg_float": surface(-0.03),
        "bg_line": surface(0.035 * up),
        "bg_visual": lch_to_hex((L + 0.11 * up, 0.04, main_hue)),
        "border": surface(0.22 * up, 0.01),
    }
    # 文字はカーソル行の上でも読めるように、背景より条件の厳しい bg_line に合わせる
    line = colors["bg_line"]
    colors["fg"] = _fit((0.90 if dark else 0.30, 0.018, h), line, TEXT_CONTRAST, dark)
    colors["fg_dim"] = _fit((0.78 if dark else 0.42, 0.02, h), line, SYNTAX_CONTRAST, dark)
    colors["comment"] = _fit((0.60 if dark else 0.58, 0.025, h), line, SYNTAX_CONTRAST, dark)

    # 絵の色だけでは見分けにくいとき（似た色ばかりの絵）は、目立たない色から順に補った色へ替える
    while True:
        hues = _fill_hues(picked)
        values = _spread(hues, line, dark)
        closest = min(distance(a, b) for a, b in itertools.combinations(values, 2))
        if closest >= MIN_DISTANCE or len(picked) <= max(1, len(main)):
            break
        picked.pop()
    borrowed = set(values[len(picked) :])
    roles = _assign(values, borrowed, len(main))
    colors |= roles

    chroma = min(max(sum(x[1] for x in hues) / len(hues), 0.08), 0.12)
    base = {m: _meaning(m, swatches, line, dark, chroma) for m in MEANINGS}
    colors |= {
        "error": base["red"],
        "warn": base["yellow"],
        "add": base["green"],
        "change": base["yellow"],
        "delete": base["red"],
        "info": base["blue"],
        "hint": base["cyan"],
    }
    # 絵の色を増やしすぎないよう、残りの役割は決めた色から作る
    colors |= {
        "faint": surface(0.12 * up),
        "param": _fit((0.84 if dark else 0.38, 0.035, main_hue), line, SYNTAX_CONTRAST, dark),
        "op": colors["fg_dim"],
        "special": colors["prop"],
    }
    tint = L + (0.07 if dark else -0.05)
    for role, source in (("diff_add", "green"), ("diff_delete", "red"), ("diff_change", "blue")):
        colors[role] = lch_to_hex((tint, 0.04, hex_to_lch(base[source])[2]))
    colors["diff_text"] = lch_to_hex((tint + 0.06 * up, 0.06, hex_to_lch(base["blue"])[2]))
    order = ("red", "green", "yellow", "blue", "magenta", "cyan")
    normal = [base[m] for m in order]
    bright = []
    for value in normal:
        l0, c0, h0 = hex_to_lch(value)
        bright.append(lch_to_hex((l0 + 0.08 * up, c0, h0)))
    if dark:
        ansi = [
            colors["bg_line"],
            *normal,
            colors["fg_dim"],
            colors["comment"],
            *bright,
            colors["fg"],
        ]
    else:  # 明るいテーマでも「黒」は濃い文字、「白」は淡い面にする
        ansi = [
            colors["fg"],
            *normal,
            colors["border"],
            colors["comment"],
            *bright,
            colors["bg_line"],
        ]
    return Theme(name, mode, colors, ansi, [r for r in SYNTAX if roles[r] in borrowed])


def check(theme: Theme) -> list[str]:
    """読みやすさの基準を満たさない所を返す。空なら合格。"""
    c = theme.colors
    problems = []
    readable = [*SYNTAX, "comment", "fg_dim", "param", "error", "warn", "add", "info", "hint"]
    limits = {"fg": TEXT_CONTRAST} | {r: SYNTAX_CONTRAST for r in readable}
    for role, limit in limits.items():
        for under in ("bg", "bg_line"):
            ratio = contrast(c[role], c[under])
            if ratio < limit:
                problems.append(f"{role} は {under} の上で {ratio:.1f}（{limit} 以上が目標）")
    for a, b in itertools.combinations(SYNTAX, 2):
        if distance(c[a], c[b]) < MIN_DISTANCE:
            problems.append(f"{a} と {b} の色が近い（{distance(c[a], c[b]):.3f}）")
    return problems
