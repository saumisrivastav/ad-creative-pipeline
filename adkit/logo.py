"""Puts the real logo on a finished picture, instead of asking the image model to draw it.

Placement, per creative (all sizes are shares of the picture's width or height):
  anchor     tl tc tr bl bc br c, or give cx and cy for an exact centre
  style      mark (symbol only), row (symbol + name) or stack (symbol above name)
  color      hex, or "auto" to pick dark or light from what is behind the logo
  mark_frac  height of the symbol against picture height
  mx, my     margins
  shadow     true for a soft shadow on busy backgrounds
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

DARK, LIGHT = "#1a1a1a", "#ffffff"


def rgb(color):
    c = color.lstrip("#")
    if len(c) != 6:
        raise ValueError(f"Colour {color!r} must look like #1a2b3c")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def text_mask(text, font, track=0.0):
    """White-on-black mask of one line. `track` is letter spacing in em."""
    gap = track * font.size
    # Tracked text is set letter by letter, so kerning is only kept when track is 0.
    widths = [font.getlength(ch) for ch in text] if track else [font.getlength(text)]
    up, down = font.getmetrics()
    width = sum(widths) + gap * max(0, len(widths) - 1)
    mask = Image.new("L", (max(1, round(width) + 2), up + down), 0)
    draw = ImageDraw.Draw(mask)
    if not track:
        draw.text((0, 0), text, font=font, fill=255)
        return mask
    x = 0.0
    for ch, w in zip(text, widths):
        draw.text((x, 0), ch, font=font, fill=255)
        x += w + gap
    return mask


def lockup(mark_path, name, font_path, height, style):
    """Mask of the logo, with the symbol `height` px tall."""
    src = Image.open(mark_path).convert("RGBA")
    alpha = src.getchannel("A")
    if alpha.getextrema()[0] == 255:                      # no transparency: dark artwork on white
        alpha = ImageChops.invert(src.convert("L"))
    box = alpha.point(lambda v: 255 if v > 8 else 0).getbbox()
    if not box:
        raise ValueError(f"{mark_path} is empty")
    alpha = alpha.crop(box)
    mark = alpha.resize((max(1, round(height * alpha.width / alpha.height)), max(1, round(height))), Image.LANCZOS)
    if style == "mark" or not name:
        return mark
    if style not in ("row", "stack"):
        raise ValueError(f"Unknown logo style {style!r}: use mark, row or stack")
    word = text_mask(name, ImageFont.truetype(str(font_path), max(8, round(height * (.62 if style == "row" else .36)))), .18)
    word = word.crop(word.getbbox())
    gap = round(height * (.38 if style == "row" else .28))
    if style == "row":
        out = Image.new("L", (mark.width + gap + word.width, max(mark.height, word.height)), 0)
        out.paste(mark, (0, (out.height - mark.height) // 2))
        out.paste(word, (mark.width + gap, (out.height - word.height) // 2))
    else:
        out = Image.new("L", (max(mark.width, word.width), mark.height + gap + word.height), 0)
        out.paste(mark, ((out.width - mark.width) // 2, 0))
        out.paste(word, ((out.width - word.width) // 2, mark.height + gap))
    return out


def place(size, item, spec):
    (w, h), (iw, ih) = size, item
    if "cx" in spec and "cy" in spec:
        return round(w * spec["cx"] - iw / 2), round(h * spec["cy"] - ih / 2)
    a = spec.get("anchor", "tl")
    if a not in ("tl", "tc", "tr", "bl", "bc", "br", "c"):
        raise ValueError(f"Unknown anchor {a!r}")
    mx, my = round(w * spec.get("mx", .05)), round(h * spec.get("my", .05))
    x = {"l": mx, "r": w - iw - mx}.get(a[-1], (w - iw) // 2)
    y = {"t": my, "b": h - ih - my}.get(a[0], (h - ih) // 2)
    return x, y


def add_logo(im, spec, brand, root="."):
    """Returns a copy of `im` with the logo on it. `spec` None means this creative has none."""
    im = im.convert("RGB")
    if not spec:
        return im
    root = Path(root)
    mask = lockup(root / brand["mark"], brand.get("name", ""), root / brand["fonts"][brand.get("logo_font", "sans-600")],
                  im.height * spec.get("mark_frac", .05), spec.get("style", "row"))
    x, y = place(im.size, mask.size, spec)
    if x < 0 or y < 0 or x + mask.width > im.width or y + mask.height > im.height:
        raise ValueError("The logo runs off the picture: make mark_frac or the margins smaller")
    color = spec.get("color", "auto")
    if color == "auto":
        behind = np.asarray(im.crop((x, y, x + mask.width, y + mask.height)).convert("L"), np.float32).mean()
        color = DARK if behind > 140 else LIGHT
    if spec.get("shadow"):
        soft = Image.new("L", im.size, 0)
        soft.paste(mask, (x, y))
        soft = soft.filter(ImageFilter.GaussianBlur(max(2, im.height * .006))).point(lambda v: round(v * .5))
        im = Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, soft)
    full = Image.new("L", im.size, 0)
    full.paste(mask, (x, y))
    return Image.composite(Image.new("RGB", im.size, rgb(color)), im, full)
