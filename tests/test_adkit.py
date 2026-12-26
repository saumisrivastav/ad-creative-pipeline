import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adkit import cli  # noqa: E402
from adkit.copycheck import check  # noqa: E402
from adkit.logo import add_logo  # noqa: E402
from adkit.typeset import typeset  # noqa: E402

ROUND = ROOT / "rounds/example/round.yml"
DATA, BASE, BRAND, BRAND_DIR = cli.load(ROUND)
RULES = BRAND["copy_rules"]


def changed(a, b):
    d = np.abs(np.asarray(a, int) - np.asarray(b, int)).sum(2) > 30
    ys, xs = np.nonzero(d)
    return xs.min(), ys.min(), xs.max(), ys.max()


def test_example_round_is_clean():
    assert cli.main(["check", str(ROUND)]) == 0


def test_every_template_renders():
    for name, c in DATA["creatives"].items():
        text = cli.build_prompt(name, c, DATA, BRAND)
        assert "{" not in text and "Images 1 to 2 show" in text


@pytest.mark.parametrize("text,ok", [
    ("Take 3. Pay for 2.", True), ("Buy 2, Get 1 Free on everything", True), ("Every 3rd one free", False),
    ("Selling fast", False), ("Just ₹1,849", False), ("30% off today", False), ("Slip into the off-white one", True),
    ("Guaranteed to fit", False), ("Unlimited timepieces", True)])
def test_copy_rules(text, ok):
    assert (check(text, RULES) == []) is ok


@pytest.mark.parametrize("anchor,corner", [("tl", (0, 0)), ("tr", (1, 0)), ("bl", (0, 1)), ("br", (1, 1))])
def test_logo_lands_in_its_corner(anchor, corner):
    im = Image.new("RGB", (1000, 1000), (240, 240, 240))
    out = add_logo(im, {"anchor": anchor, "style": "row", "mark_frac": .05, "mx": .05, "my": .05}, BRAND, BRAND_DIR)
    x0, y0, x1, y1 = changed(im, out)
    assert (x0 >= 48 if corner[0] == 0 else x1 <= 951) and (y0 >= 48 if corner[1] == 0 else y1 <= 951)
    assert (x0 < 60 if corner[0] == 0 else x1 > 940) and (y0 < 70 if corner[1] == 0 else y1 > 930)


def test_auto_colour_follows_background():
    spec = {"anchor": "tl", "style": "mark", "color": "auto", "mark_frac": .2}
    dark = np.asarray(add_logo(Image.new("RGB", (400, 400), (20, 20, 20)), spec, BRAND, BRAND_DIR))
    light = np.asarray(add_logo(Image.new("RGB", (400, 400), (240, 240, 240)), spec, BRAND, BRAND_DIR))
    assert dark.max() == 255 and light.min() < 40


def test_type_that_does_not_fit_is_refused():
    im = Image.new("RGB", (1000, 1000))
    item = {"text": "UNBREAKABLEWORD", "font": "sans-800", "size": .3, "color": "#ffffff"}
    with pytest.raises(ValueError, match="wider than its block"):
        typeset(im, {"stacks": [{"x": .05, "y": .1, "max_w": .5, "items": [item]}]}, BRAND, BRAND_DIR)


def test_missing_glyph_is_refused():
    item = {"text": "मूल", "font": "sans-500", "size": .05, "color": "#ffffff"}
    with pytest.raises(ValueError, match="no glyph"):
        typeset(Image.new("RGB", (500, 500)), {"stacks": [{"x": .1, "y": .1, "items": [item]}]}, BRAND, BRAND_DIR)


def test_finish_writes_both_sizes(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    for name in DATA["creatives"]:
        Image.new("RGB", (2048, 2048), (60, 45, 35)).save(raw / f"{name}.png")
    assert cli.main(["finish", str(ROUND), "--raw", str(raw), "--out", str(out)]) == 0
    assert Image.open(out / "A-02.jpg").size == (1080, 1080)
    assert Image.open(out / "A-02.png").size == (2048, 2048)


def test_generate_stops_before_paying_when_photos_are_missing(tmp_path):
    with pytest.raises(SystemExit, match="missing photo"):
        cli.main(["generate", str(ROUND), "--out", str(tmp_path)])
