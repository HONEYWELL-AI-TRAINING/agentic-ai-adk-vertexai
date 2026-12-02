# Ticket classifier comparison (YYYY-MM-DD)

Test set: N tickets, read once. State which contenders are live models and which are stand-ins.

| Contender | Accuracy (95% interval) | Macro-F1 | Rare-category recall | Valid replies | Tokens in / out | Cost per 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| prompted baseline | | | | | | |
| prompted small model (same prompt) | | | | | | |
| prompted, retrieved examples | | | | | | |
| tuned (adapter) | | | | | | |
| distilled student | | | | | | |

Read in this order: valid-reply rate, paired counts (right where the baseline was wrong / the other way round), the baseline's
biggest confusions, rare-category recall with its interval, then cost.

Training estimate: tokens x epochs x price = $__; break-even after about __ tickets on token cost alone. Prices: `data/pricing.json`, read on ____.

## Verdict: ADOPT / RETUNE / REJECT

- Reason with a number
- Watch items (what the intervals cannot rule out)
- Fallback and the condition that triggers it
