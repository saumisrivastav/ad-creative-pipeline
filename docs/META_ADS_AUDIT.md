# Meta ads audit on real orders

A brief for whoever runs the audit, person or agent. Fill in the brackets.

**Goal.** Raise real return on ad spend for [campaigns] without raising the budget.

Real ROAS = revenue from orders that were not cancelled or voided / Meta spend. Meta's own figure still counts cash-on-delivery orders that were cancelled later, so it reads high.

## Order of work

1. **Audit, read only.** Pull everything live.
2. **Plan.** Write it down and stop until [owner] approves it. Parts can be approved separately.
3. **Execute** what was approved, in batches, and read each change back.
4. **Review** on set dates with rules decided beforehand.

## Limits

- Total daily budget stays at or below [amount]. Moving money between campaigns needs approval, in steps of 20% or less.
- Never edit a live ad's picture or copy. Make a new ad, then pause the old one. Editing restarts review and learning.
- Wait 3 to 4 days and enough spend before judging an ad.
- One operator at a time. Check the activity log for other changes before starting.
- Log every change: time, object ID, value before and after.
- No billing changes, test orders or customer messages.

## What to pull

- Spend, impressions, link clicks, add to cart, checkouts, purchases and value, by campaign, ad set and ad.
- Store orders with UTMs and payment method, matched by `utm_campaign` and `utm_content`.
- Cancelled, voided and returned orders, split by prepaid and COD.
- Placement and age split.
- Number of live ads, and how many are under 100 impressions.

## Questions the plan answers

1. Where is money wasted, and what is the biggest limit on real ROAS?
2. Baseline and target for real ROAS, prepaid share, cancellation rate and cost per real order.
3. Which ads to pause, keep or replace, by name and ID.
4. How many live ads the budget can support.
5. What the owner has to do outside Meta (billing, order confirmation calls, dispatch time, prepaid offers).
6. Risks, and what will be left alone.

`report` in [brand-ops-toolkit](https://github.com/softpipersolutions/brand-ops-toolkit) does the weekly arithmetic from the Meta and Shopify exports.
