# ad-creative-pipeline

Makes static Meta ads in rounds: write the copy, check it against the brand's rules, generate the pictures from real product photos, then set the type and logo in code. It is based on four rounds of live menswear ads. The client's products and copy are not in here.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env          # GEMINI_API_KEY or OPENAI_API_KEY, only for `generate`
set -a; . ./.env; set +a
```

Put your symbol, name, fonts and copy rules in `brand/brand.yml`. The mark and name in there now are placeholders.

## Run a round

```bash
cp -r rounds/example rounds/2027-01          # edit round.yml, add photos
python3 -m adkit check    rounds/2027-01/round.yml
python3 -m adkit prompts  rounds/2027-01/round.yml
python3 -m adkit generate rounds/2027-01/round.yml --out out/raw
python3 -m adkit finish   rounds/2027-01/round.yml --raw out/raw --out out/final
```

`check` also runs before every other command, so a banned word or a missing field stops the run before any picture is paid for. `finish` writes a full-size PNG and a 1080 px JPG.

To redo one ad: `generate ... --only A-03 --overwrite`.

## Ad styles

| Template | What it makes | Where the words come from |
|---|---|---|
| `still_life` | Garment draped in a dark room, header on top | Drawn by the image model |
| `offer_stack` | Folded stack under a flat colour band | Set in code |
| `handwritten_notes` | Faceless model with three marker notes and arrows | Drawn by the image model |
| `giant_word` | One huge word behind a floating garment | Drawn by the image model |
| `sky_product` | Garment floating in a soft sky under a large word | Drawn by the image model |
| `clean_photo` | Plain photo with room for copy | Set in code |

Where the model draws the words, read every letter at full size. One ad in the first round came back with "THHE" in the title.

## Also here

- `scripts/rank-best-sellers.mjs` ranks Shopify products by units sold in the last 90 days and writes `custom.sales_rank`, which a Best Sellers collection can use as its rule. The daily workflow stays off until `SHOPIFY_STORE` is set. Setup is at the top of `.github/workflows/best-sellers.yml`.
- [docs/METHOD.md](docs/METHOD.md) covers how a round is planned and checked.
- [docs/META_ADS_AUDIT.md](docs/META_ADS_AUDIT.md) is a brief for auditing a Meta account on real orders.
