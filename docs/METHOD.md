# How a round works

1. **Pick references for layout only.** One per creative, as `style_ref`. The prompt tells the model to ignore its product, people, logos and words. Use ads you made or have the right to use, and do not rebuild somebody else's ad one to one.
2. **Use real product photos.** Two or three per product: front, collar or key detail, back if it shows. List what must be right in `details`: colour and what it must not turn into, number of buttons, pockets, sleeve length, hem.
3. **Write the copy as a sentence someone would say.** Check facts against the product page. If a claim is not on it, drop the claim.
4. **Run `check`,** then read the prompts.
5. **Generate and compare with the product photos.** See the list below.
6. **Set type and logo.** The logo always goes on in code. Image models redraw it a little differently each time.
7. **Review as a set** at phone size, then at 100%.

## What went wrong before

| Fault | Fix |
|---|---|
| Long sleeves came out short, or looked short when folded | Ask for a visible cuff |
| Wrong number of zips or buttons | State the count in `details` |
| Knit pattern invented | Add a close-up crop of the real knit as a photo |
| Misspelled headline | Regenerate, or use a template that sets type in code |
| A model's face copied from the reference | The prompt asks for a new person. Check it anyway |
| Logo pasted under a collar looked fake | Put it on a label that hangs from a seam, or leave it off |

## Naming

Give each creative a code like `KNIT-07` and keep it for life. Use it in the file name, the ad name and `utm_content`, so an order can be traced back to the picture. For a redo, note the reason in the round file.

## Sizes

Feed 1:1 (1080x1080) or 4:5 (1080x1350). Stories and Reels 9:16 (1080x1920), with text clear of the top 14% and bottom 35%.
