import re
import tomllib

import numpy as np
import pytest
from PIL import Image

from eiro.cli import main
from eiro.color import contrast, distance, hex_to_lch, hue_gap, lch_to_hex
from eiro.export import wezterm
from eiro.extract import extract, open_picture
from eiro.theme import build, check


def picture(tmp_path, colors, name="pic.png"):
    row = np.repeat(np.array(colors, dtype=np.uint8)[None], 40, axis=0)
    path = tmp_path / name
    Image.fromarray(np.repeat(row, 40, axis=1)).save(path)
    return path


PICTURES = {
    "いろいろな色": [(200, 40, 40), (40, 160, 60), (40, 80, 200), (230, 200, 60), (20, 20, 30)],
    "ピンクだけ": [(240, 150, 150), (220, 100, 110), (250, 220, 220)],
    "白黒": [(0, 0, 0), (128, 128, 128), (255, 255, 255)],
    "真っ白": [(255, 255, 255)],
    "真っ黒": [(0, 0, 0)],
    "蛍光色": [(0, 255, 0), (255, 0, 255), (0, 255, 255), (255, 255, 0)],
    "暗い青": [(5, 8, 30), (10, 20, 60), (15, 30, 90)],
}


def test_contrast_known_values():
    assert contrast("#000000", "#ffffff") == pytest.approx(21)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


@pytest.mark.parametrize("value", ["#000000", "#ffffff", "#ff0000", "#3a7bd5", "#6b4e3a"])
def test_hex_round_trip(value):
    assert distance(lch_to_hex(hex_to_lch(value)), value) < 0.005


@pytest.mark.parametrize("mode", ["dark", "light"])
@pytest.mark.parametrize("colors", PICTURES.values(), ids=PICTURES.keys())
def test_any_picture_becomes_readable(tmp_path, colors, mode):
    theme = build("t", extract(picture(tmp_path, colors)), mode)
    assert check(theme) == []


@pytest.mark.parametrize("seed", range(25))
@pytest.mark.parametrize("mode", ["dark", "light"])
def test_random_pictures_become_readable(tmp_path, seed, mode):
    colors = np.random.default_rng(seed).integers(0, 256, (7, 3))
    assert check(build("t", extract(picture(tmp_path, colors)), mode)) == []


def test_small_accent_survives(tmp_path):
    data = np.full((400, 400, 3), (120, 90, 50), np.uint8)
    data += np.random.default_rng(1).integers(0, 40, data.shape, dtype=np.uint8)
    data[10:24, 10:24] = (30, 120, 130)
    Image.fromarray(data).save(tmp_path / "pond.png")
    assert any(150 < s.lch[2] < 230 for s in extract(tmp_path / "pond.png"))


def test_same_picture_gives_same_theme(tmp_path):
    path = picture(tmp_path, PICTURES["いろいろな色"])
    assert build("t", extract(path)) == build("t", extract(path))


def test_transparent_pixels_are_ignored(tmp_path):
    data = np.zeros((40, 40, 4), np.uint8)
    data[:, :20] = (200, 60, 60, 255)
    data[:, 20:] = (0, 255, 0, 0)
    Image.fromarray(data).save(tmp_path / "t.png")
    assert len(extract(tmp_path / "t.png")) == 1


def test_wezterm_file_is_valid_toml(tmp_path):
    theme = build("mori", extract(picture(tmp_path, PICTURES["いろいろな色"])))
    colors = tomllib.loads(wezterm(theme))["colors"]
    assert len(colors["ansi"]) == len(colors["brights"]) == 8
    assert all(re.fullmatch(r"#[0-9a-f]{6}", v) for v in colors["ansi"] + colors["brights"])


def test_cli_rejects_broken_image_and_bad_name(tmp_path, capsys):
    bad = tmp_path / "bad.png"
    bad.write_text("絵ではない")
    assert main([str(bad), "-o", str(tmp_path)]) == 1
    assert "絵を読めませんでした" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main([str(bad), "-n", '秋"; os.exit()'])


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_chosen_colors_become_main_roles(tmp_path, mode):
    swatches = extract(picture(tmp_path, PICTURES["いろいろな色"]))
    theme = build("t", swatches, mode, ["#c47e77", "#7d8437"], "#c47e77")
    assert check(theme) == []
    for role, value in (("keyword", "#c47e77"), ("func", "#7d8437"), ("bg", "#c47e77")):
        assert hue_gap(hex_to_lch(theme.colors[role])[2], hex_to_lch(value)[2]) < 12


def test_single_mode_keeps_the_given_name(tmp_path):
    path = picture(tmp_path, PICTURES["いろいろな色"])
    assert main([str(path), "-n", "haru-asa", "-m", "light", "-o", str(tmp_path)]) == 0
    assert (tmp_path / "nvim/colors/haru-asa.lua").exists()


def test_phone_photo_is_turned_upright(tmp_path):
    im = Image.new("RGB", (60, 20), (200, 80, 60))
    exif = im.getexif()
    exif[274] = 6
    im.save(tmp_path / "phone.jpg", exif=exif)
    assert open_picture(tmp_path / "phone.jpg").size == (20, 60)


def test_16bit_gray_keeps_its_tones(tmp_path):
    Image.fromarray(np.full((20, 20), 30_000, np.uint16)).save(tmp_path / "g.png")
    assert open_picture(tmp_path / "g.png").getpixel((0, 0))[0] == pytest.approx(116, abs=2)


def test_half_transparent_picture_is_accepted(tmp_path):
    Image.new("RGBA", (20, 20), (200, 80, 60, 90)).save(tmp_path / "soft.png")
    assert len(extract(tmp_path / "soft.png")) == 1


def test_name_comes_from_the_file_name(tmp_path):
    path = picture(tmp_path, PICTURES["いろいろな色"], "My Photo 1.png")
    assert main([str(path), "-o", str(tmp_path)]) == 0
    assert (tmp_path / "my-photo-1.html").exists()


@pytest.mark.parametrize("name", ["missing.png", "."])
def test_unreadable_input_ends_quietly(tmp_path, capsys, name):
    assert main([str(tmp_path / name), "-n", "t", "-o", str(tmp_path)]) == 1
    assert "絵を読めませんでした" in capsys.readouterr().err


def test_too_large_picture_ends_quietly(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10)
    assert main([str(picture(tmp_path, PICTURES["ピンクだけ"])), "-o", str(tmp_path)]) == 1
    assert "大きすぎます" in capsys.readouterr().err


def test_unwritable_output_ends_quietly(tmp_path, capsys):
    path = picture(tmp_path, PICTURES["ピンクだけ"])
    assert main([str(path), "-o", str(path)]) == 1
    assert "書き出せませんでした" in capsys.readouterr().err
