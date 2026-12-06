# Live GPU market prices

`spatial.market` reads real, current prices from Vast.ai's public GPU marketplace — the same
data their own search page shows a logged-out visitor. No API key, no account, no rented
hardware, no money spent: this module only reads.

```bash
spatial market --gpu H100
spatial market --gpu H100 --neocloud-usd-per-hour 4.0        # arbitrage spread against your own reference price
spatial market --vertical render --neocloud-usd-per-hour 1.5 # a preset list of GPUs instead of one chip
```

```python
from spatial.market import fetch_offers, cheapest, cheapest_for, spread_vs, spread_for, VERTICALS
offers = fetch_offers()
cheapest(offers, "H100")                                # the cheapest reliable (>= 0.5) H100 listing right now
spread_vs(offers, "H100", neocloud_usd_per_hour=4.0)     # {"market_usd_h", "neocloud_usd_h", "spread_usd_h", "spread_pct", "offer"}
cheapest_for(offers, "render")                            # cheapest among VERTICALS["render"] (RTX 4090/5090/PRO 6000/A6000...)
spread_for(offers, "render", neocloud_usd_per_hour=1.5)
```

## Verticals

Same pattern as the `pk_rtb`/`pk_credit`/... presets over `batch_score` (`spatial.kernel`): a
name over the SAME mechanism (`cheapest_among`/`spread_among`), never a different algorithm —
only the list of GPU names differs.

- `VERTICALS["render"]`: 3D rendering / VFX render farms — RTX 4090/5090/4080/5080, RTX PRO
  6000/5000, RTX A6000, RTX 6000 Ada.
- `VERTICALS["cloud_gaming"]`: game streaming rigs — RTX 4070/4080/4090/5070/5080/5090. This is
  the software side of the "consoles" market (placing a streamed game session), **not a console
  chip** and never will be; this project does not manufacture hardware. It is the same placement
  problem — the lowest measured cost — applied to that one market.

Both lists are consumer/prosumer cards, never the datacenter chips (H100/A100/B200) the rest of
this module defaults to.

## What this proves, and what it does not

This turns the GPU arbitrage pricing idea into something checkable against live numbers instead
of a hypothesis on paper: on 17 November 2026 the cheapest reliable H100 on Vast.ai was
**2.336 $/h** against a commonly cited "neocloud" (RunPod/Lambda) price of 4-6 $/h — a real,
live spread, not a cited blog figure.

**It does not prove we can capture that spread.** Reading a price is free and instant; actually
renting that GPU, running a real job on it, and reselling the result is a separate, later step
that needs an account on the marketplace, spends real money, and needs the user's explicit
go-ahead each time — nothing in this module does any of that. `spatial.verify`
([docs/VERIFY.md](VERIFY.md)) is the first piece of what trusting that result would take
(redundant-execution comparison), not the whole answer — it has not been exercised against a
real rented, untrusted provider either.

## Limits

- One marketplace (Vast.ai). RunPod's equivalent catalog endpoint needs an API key (confirmed:
  an unauthenticated request returns HTTP 401), so it is not read here; a key could be added later.
- The public `/bundles/` endpoint returns 64 offers, with `truncated: false`, on GET and on POST (checked on
  6 December 2026), and rejects query parameters (`limit: Extra inputs are not permitted`). So 64 is that endpoint's
  fixed public view, not a view it flags as cut. Whether their authenticated search shows more is not known: it was
  not tried (no account).
- `reliability` is Vast.ai's own host score, not independently verified by us.
- No price alerts, no automatic rental. Without `--record` it is a single, real, point-in-time read; history exists only for what you record.

## Price history

```bash
spatial market --record prices.jsonl      # reads the market AND appends one timestamped snapshot
spatial market --history prices.jsonl     # min / max / latest per tracked GPU, no network
```
Each snapshot stores the cheapest sufficiently reliable per-GPU price for H100, A100, RTX 4090, RTX 5090 and for each
vertical, plus how many offers were read. A gap in the file is a gap in the data; nothing is interpolated. A torn last
line (process killed mid-write) is skipped when reading. This is only the start of a record: a quality-adjusted price
index needs months of snapshots, repeated measurements on real hardware, and none of that exists yet.
