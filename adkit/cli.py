"""Ad creative pipeline.

  python3 -m adkit check    rounds/example/round.yml     copy rules and missing fields
  python3 -m adkit prompts  rounds/example/round.yml     print the final prompts
  python3 -m adkit generate rounds/example/round.yml --out out/raw [--only A-01]
  python3 -m adkit finish   rounds/example/round.yml --raw out/raw --out out/final

`check`, `prompts` and `finish` run without a key.
"""
from __future__ import annotations

import argparse
import json
import string
import sys
from pathlib import Path

import yaml

from .copycheck import check
from .logo import add_logo
from .typeset import typeset

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    text = Path(path).read_text(encoding="utf-8")
    return json.loads(text) if str(path).endswith(".json") else yaml.safe_load(text)


def load(path):
    path = Path(path).resolve()
    data = read(path)
    brand_path = (path.parent / data["brand"]).resolve()
    return data, path.parent, read(brand_path), brand_path.parent


def chosen(data, only):
    want = {x.strip() for x in only.split(",") if x.strip()}
    if want - set(data["creatives"]):
        raise SystemExit(f"Not in this round: {', '.join(sorted(want - set(data['creatives'])))}")
    return {k: v for k, v in data["creatives"].items() if not want or k in want}


def words(c):
    """All the copy a shopper would read on this creative."""
    vars_ = c.get("vars") or {}
    out = [str(v) for k, v in vars_.items() if k.startswith("line")]
    for stack in (c.get("type") or {}).get("stacks", []):
        # one block is read as one sentence
        out.append(" ".join(i["text"].replace("\n", " ") for i in stack["items"]))
    return out


def build_prompt(name, c, data, brand):
    template = (ROOT / "prompts" / f"{c['template']}.txt").read_text(encoding="utf-8")
    product = data["products"][c["product"]]
    n = len(product["photos"])
    first = 2 if c.get("style_ref") else 1
    values = {
        "brand": brand["name"], "product": product["name"], "details": " ".join(product["details"].split()),
        "product_images": f"Image {first}" if n == 1 else f"Images {first} to {first + n - 1}",
        "style_line": ("Image 1 is a layout and style reference. Match its composition and finish, "
                       "and nothing of its product, people, logos or words." if c.get("style_ref") else ""),
        "aspect": c.get("aspect", data.get("aspect", "1:1")), **(c.get("vars") or {}),
    }
    need = {f for _, f, _, _ in string.Formatter().parse(template) if f}
    if need - set(values):
        raise ValueError(f"{name}: missing vars {', '.join(sorted(need - set(values)))}")
    return template.format(**values).strip()


def problems(data, brand, base):
    out = []
    for name, c in data["creatives"].items():
        for text in words(c):
            out += [f"{name}: {w}  ({text!r})" for w in check(text, brand.get("copy_rules") or {})]
        if c["product"] not in data["products"]:
            out.append(f"{name}: product {c['product']!r} is not in this round")
            continue
        try:
            build_prompt(name, c, data, brand)
        except (ValueError, FileNotFoundError) as err:
            out.append(str(err))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="adkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "prompts", "generate", "finish"])
    ap.add_argument("round")
    ap.add_argument("--only", default="")
    ap.add_argument("--out")
    ap.add_argument("--raw")
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args(argv)
    data, base, brand, brand_dir = load(a.round)

    bad = problems(data, brand, base)
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 1
    if a.cmd == "check":
        print(f"{len(data['creatives'])} creatives, no problems")
        return 0
    if a.cmd == "prompts":
        for name, c in chosen(data, a.only).items():
            print(f"## {name}\n{build_prompt(name, c, data, brand)}\n")
        return 0
    if not a.out:
        ap.error("--out is needed")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    if a.cmd == "generate":
        from .providers import ProviderError, edit_image
        failed = 0
        for name, c in chosen(data, a.only).items():
            target = out / f"{name}.png"
            if target.exists() and not a.overwrite:
                print(f"{name}: already there, skipped (use --overwrite)")
                continue
            refs = ([c["style_ref"]] if c.get("style_ref") else []) + data["products"][c["product"]]["photos"]
            missing = [r for r in refs if not (base / r).is_file()]
            if missing:
                raise SystemExit(f"{name}: missing photo {', '.join(missing)}")
            try:
                target.write_bytes(edit_image(build_prompt(name, c, data, brand), [base / r for r in refs],
                                              c.get("aspect", data.get("aspect", "1:1"))))
                print(f"{name}: {target}")
            except ProviderError as err:
                failed += 1
                print(f"{name}: {err}", file=sys.stderr)
        return 1 if failed else 0

    from PIL import Image
    if not a.raw:
        ap.error("--raw is needed: the folder with the generated pictures")
    failed = 0
    for name, c in chosen(data, a.only).items():
        src = next((p for p in sorted(Path(a.raw).glob(f"{name}.*")) if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")), None)
        if not src:
            failed += 1
            print(f"{name}: no picture in {a.raw}", file=sys.stderr)
            continue
        try:
            im = typeset(Image.open(src), c.get("type") or {}, brand, brand_dir)
            im = add_logo(im, c.get("logo"), brand, brand_dir)
        except ValueError as err:
            failed += 1
            print(f"{name}: {err}", file=sys.stderr)
            continue
        im.save(out / f"{name}.png")
        small = im.resize((1080, round(1080 * im.height / im.width)), Image.LANCZOS)
        small.save(out / f"{name}.jpg", quality=93)
        print(f"{name}: {out / (name + '.jpg')}")
    return 1 if failed else 0
