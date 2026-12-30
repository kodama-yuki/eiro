"""絵から代表の色を取り出す。"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .color import LCH, hue_gap, lab_to_lch, rgb_to_oklab

MIN_CHROMA = 0.045  # これより鈍い色は「色のついた文字」に見えない


@dataclass(frozen=True)
class Swatch:
    lch: LCH
    share: float  # 絵の中で占める割合（0〜1）


def open_picture(path: Path) -> Image.Image:
    """絵を開いて RGBA にする。スマホの写真は、記録された向きに合わせて回す。"""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode.startswith("I"):  # 16ビットの白黒は、そのまま変換すると白く飛ぶ
            im = Image.fromarray((np.asarray(im, float) / 257).clip(0, 255).astype(np.uint8))
        return im.convert("RGBA")


def load_pixels(path: Path, size: int = 480) -> np.ndarray:
    """縮小して OKLab の点の集まりにする。透明な所は数えない。"""
    im = open_picture(path)
    im.thumbnail((size, size), Image.Resampling.BOX)
    data = np.asarray(im, float).reshape(-1, 4) / 255
    opaque = data[data[:, 3] > 0.5, :3]
    if len(opaque) == 0:  # 全体が半透明の絵
        opaque = data[data[:, 3] > 0.05, :3]
    if len(opaque) == 0:
        raise ValueError("絵がすべて透明なので、色を取り出せません")
    return rgb_to_oklab(opaque)


def _accents(pixels: np.ndarray, found: list[Swatch], bins: int = 24) -> list[Swatch]:
    """面積が小さくて k-means に埋もれた差し色（池の青緑やリボンの赤など）を、色相ごとに拾う。"""
    chroma = np.hypot(pixels[:, 1], pixels[:, 2])
    hue = np.degrees(np.arctan2(pixels[:, 2], pixels[:, 1])) % 360
    vivid = (chroma >= MIN_CHROMA) & (pixels[:, 0] > 0.2)
    slot = (hue // (360 / bins)).astype(int)
    extra: list[Swatch] = []
    for i in range(bins):
        members = vivid & (slot == i)
        share = float(members.mean())
        if share < 0.0008:  # これより少ないと、輪郭のにじみと区別できない
            continue
        lch = lab_to_lch(np.median(pixels[members], axis=0))
        known = [s.lch for s in found + extra if s.lch[1] >= MIN_CHROMA]
        if all(hue_gap(lch[2], k[2]) >= 12 for k in known):
            extra.append(Swatch(lch, share))
    return extra


def extract(path: Path, k: int = 24, seed: int = 0) -> list[Swatch]:
    """k-means で色をまとめる。鮮やかさの差を広げて、面積の小さい差し色を残しやすくする。"""
    pixels = load_pixels(path)
    rng = np.random.default_rng(seed)
    every = pixels
    if len(pixels) > 40_000:
        pixels = pixels[rng.choice(len(pixels), 40_000, replace=False)]
    points = pixels * np.array([1.0, 2.5, 2.5])

    centers = [points[rng.integers(len(points))]]
    nearest = np.full(len(points), np.inf)
    while len(centers) < k:
        nearest = np.minimum(nearest, ((points - centers[-1]) ** 2).sum(1))
        if nearest.max() < 1e-6:  # 色の種類が k より少ない絵
            break
        centers.append(points[rng.choice(len(points), p=nearest / nearest.sum())])
    centers = np.array(centers)

    for _ in range(30):
        labels = ((points[:, None] - centers[None]) ** 2).sum(2).argmin(1)
        moved = np.array(
            [
                points[labels == i].mean(0) if (labels == i).any() else c
                for i, c in enumerate(centers)
            ]
        )
        done = np.allclose(moved, centers, atol=1e-4)
        centers = moved
        if done:
            break

    swatches = [
        Swatch(lab_to_lch(np.median(pixels[labels == i], axis=0)), float((labels == i).mean()))
        for i in range(len(centers))
        if (labels == i).any()
    ]
    swatches += _accents(every, swatches)
    return sorted(swatches, key=lambda s: -s.share)
