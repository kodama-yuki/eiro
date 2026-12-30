"""色の計算。人の見た目に近い OKLab / OKLCH で扱い、最後に sRGB の16進に戻す。"""

import math

import numpy as np

_M1 = np.array(
    [
        [0.4122214708, 0.5363325363, 0.0514459929],
        [0.2119034982, 0.6806995451, 0.1073969566],
        [0.0883024619, 0.2817188376, 0.6299787005],
    ]
)
_M2 = np.array(
    [
        [0.2104542553, 0.7936177850, -0.0040720468],
        [1.9779984951, -2.4285922050, 0.4505937099],
        [0.0259040371, 0.7827717662, -0.8086757660],
    ]
)
_M1_INV = np.linalg.inv(_M1)
_M2_INV = np.linalg.inv(_M2)

LCH = tuple[float, float, float]  # 明るさ 0〜1、鮮やかさ 0〜0.37 くらい、色相 0〜360


def _to_linear(srgb: np.ndarray) -> np.ndarray:
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def _from_linear(lin: np.ndarray) -> np.ndarray:
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.maximum(lin, 0) ** (1 / 2.4) - 0.055)


def rgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    """0〜1 の sRGB（最後の軸が3）を OKLab にする。"""
    return np.cbrt(_to_linear(np.asarray(rgb, float)) @ _M1.T) @ _M2.T


def _lab_to_linear(lab: np.ndarray) -> np.ndarray:
    return ((np.asarray(lab, float) @ _M2_INV.T) ** 3) @ _M1_INV.T


def lab_to_lch(lab) -> LCH:
    L, a, b = (float(v) for v in lab)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def lch_to_lab(lch: LCH) -> np.ndarray:
    L, c, h = lch
    return np.array([L, c * math.cos(math.radians(h)), c * math.sin(math.radians(h))])


def _in_gamut(lch: LCH) -> bool:
    lin = _lab_to_linear(lch_to_lab(lch))
    return bool((lin >= -1e-4).all() and (lin <= 1 + 1e-4).all())


def lch_to_hex(lch: LCH) -> str:
    """画面に出せない色は、明るさと色相を守ったまま鮮やかさだけを下げる。"""
    L, c, h = min(max(lch[0], 0.0), 1.0), max(lch[1], 0.0), lch[2]
    if not _in_gamut((L, c, h)):
        lo, hi = 0.0, c
        for _ in range(24):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _in_gamut((L, mid, h)) else (lo, mid)
        c = lo
    rgb = np.clip(_from_linear(np.clip(_lab_to_linear(lch_to_lab((L, c, h))), 0, 1)), 0, 1)
    return "#" + "".join(f"{round(float(v) * 255):02x}" for v in rgb)


def hex_to_rgb(value: str) -> np.ndarray:
    return np.array([int(value[i : i + 2], 16) for i in (1, 3, 5)]) / 255


def hex_to_lch(value: str) -> LCH:
    return lab_to_lch(rgb_to_oklab(hex_to_rgb(value)))


def contrast(a: str, b: str) -> float:
    """WCAG のコントラスト比（1〜21）。"""
    weights = np.array([0.2126, 0.7152, 0.0722])
    ya, yb = (float(_to_linear(hex_to_rgb(v)) @ weights) for v in (a, b))
    return (max(ya, yb) + 0.05) / (min(ya, yb) + 0.05)


def distance(a: str, b: str) -> float:
    """2色の見た目の離れ具合（OKLab の距離）。0.02 くらいが、並べて違いに気づく境目。"""
    return float(np.linalg.norm(rgb_to_oklab(hex_to_rgb(a)) - rgb_to_oklab(hex_to_rgb(b))))


def hue_gap(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)
