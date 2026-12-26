"""Sets ad copy on a picture from a JSON or YAML spec, so spelling and fonts are exact.

A creative has `stacks`: blocks of lines with a position. Sizes are shares of the picture
width, x and y are shares of width and height.
  stack  x, y, max_w, align (left, right, center), valign (top, middle, bottom), items
  item   text, font, size, color, track (em), lh (line height), gap (above it), alpha,
         lead_rule {w, h, gap, color} for a short line before the text
  scrim  {from: left|right|top|bottom, extent, color, alpha} darkens one side for legibility
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageFont

from .logo import rgb, text_mask


def _wrap(text, font, track, width):
    def length(s):
        return font.getlength(s) + track * font.size * max(0, len(s) - 1)
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}".strip()
            if line and length(trial) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    too_wide = next((x for x in lines if length(x) > width + 1), None)
    if too_wide:
        raise ValueError(f"{too_wide!r} is wider than its block: lower `size` or raise `max_w`")
    return lines


def _scrim(im, s):
    w, h = im.size
    side = s.get("from", "left")
    axis = np.linspace(0, 1, w if side in ("left", "right") else h, dtype=np.float32)
    if side in ("right", "bottom"):
        axis = axis[::-1]
    fade = np.clip(1 - axis / s.get("extent", .5), 0, 1) ** s.get("ease", 1) * s.get("alpha", .5)
    fade = np.tile(fade, (h, 1)) if side in ("left", "right") else np.tile(fade[:, None], (1, w))
    mask = Image.fromarray((fade * 255).round().astype(np.uint8))
    return Image.composite(Image.new("RGB", im.size, rgb(s.get("color", "#000000"))), im, mask)


def _missing(font_path, text):
    """Characters the font has no glyph for (a missing rupee sign prints as a box)."""
    from fontTools.ttLib import TTFont
    cmap = TTFont(str(font_path), lazy=True).getBestCmap()
    return sorted({c for c in text if not c.isspace() and ord(c) not in cmap})


def typeset(im, spec, brand, root="."):
    im = im.convert("RGB")
    W, H = im.size
    root = Path(root)
    for s in spec.get("scrim", []):
        im = _scrim(im, s)
    for stack in spec.get("stacks", []):
        rows, y = [], 0.0
        for item in stack["items"]:
            path = brand["fonts"].get(item["font"])
            if not path:
                raise ValueError(f"Font {item['font']!r} is not listed in brand.yml")
            gone = _missing(root / path, item["text"])
            if gone:
                raise ValueError(f"Font {item['font']} has no glyph for: {' '.join(gone)}")
            font = ImageFont.truetype(str(root / path), max(6, round(item["size"] * W)))
            rule = item.get("lead_rule")
            lead = (rule["w"] + rule["gap"]) * W if rule else 0
            y += item.get("gap", 0) * W
            for n, line in enumerate(_wrap(item["text"], font, item.get("track", 0), stack.get("max_w", .9) * W - lead)):
                rows.append((y, line, font, item, rule if n == 0 else None, lead))
                y += font.size * item.get("lh", 1.2)
        top = stack["y"] * H - {"top": 0, "middle": y / 2, "bottom": y}[stack.get("valign", "top")]
        for row_y, line, font, item, rule, lead in rows:
            mask = text_mask(line, font, item.get("track", 0))
            width = mask.width + lead
            left = stack["x"] * W - {"left": 0, "right": width, "center": width / 2}[stack.get("align", "left")]
            # Font metrics add space above capitals. Taking half of it out keeps lines even.
            px, py = round(left + lead), round(top + row_y - (mask.height - font.size) / 2)
            ink = mask.getbbox()
            if ink and (px + ink[0] < 0 or py + ink[1] < 0 or px + ink[2] > W or py + ink[3] > H):
                raise ValueError(f"{line!r} runs off the picture")
            mask = mask.point(lambda v, a=item.get("alpha", 1): round(v * a))
            full = Image.new("L", im.size, 0)
            full.paste(mask, (px, py))
            if rule:
                rh = max(1, round(rule["h"] * W))
                ry = py + round(mask.height / 2) - rh // 2
                im.paste(rgb(rule.get("color", item["color"])), (round(left), ry, round(left + rule["w"] * W), ry + rh))
            im = Image.composite(Image.new("RGB", im.size, rgb(item["color"])), im, full)
    return im
