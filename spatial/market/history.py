"""Price history for the live GPU market: one timestamped snapshot per call, appended to a JSONL file.

Each snapshot records, for a fixed list of tracked GPU names and for each vertical, the cheapest sufficiently
reliable per-GPU price at that moment, plus how many offers were read. Nothing is inferred between snapshots and
nothing is invented: a gap in the file is a gap in the data. A real quality-adjusted index needs months of these
(see docs/MARKET.md); this module only starts the record.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .vast import VERTICALS, Offer, cheapest, cheapest_for

TRACKED = ("H100", "A100", "RTX 4090", "RTX 5090")


def _row(o: Offer | None) -> dict | None:
    if o is None:
        return None
    return {"gpu": o.gpu_name, "usd_h_per_gpu": round(o.usd_per_hour_per_gpu, 4), "reliability": o.reliability, "geo": o.geolocation}


def snapshot(offers: list[Offer], now: float | None = None, min_reliability: float = 0.5) -> dict:
    ts = time.time() if now is None else now
    return {
        "ts": ts, "iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)), "n_offers": len(offers),
        "min_reliability": min_reliability,
        "gpus": {n: _row(cheapest(offers, n, min_reliability)) for n in TRACKED},
        "verticals": {v: _row(cheapest_for(offers, v, min_reliability)) for v in VERTICALS},
    }


def record(path: str | Path, offers: list[Offer], now: float | None = None, min_reliability: float = 0.5) -> dict:
    snap = snapshot(offers, now, min_reliability)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(snap, sort_keys=True) + "\n")
    return snap


def read(path: str | Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue                     # a torn last line (killed mid-write) is skipped, never repaired
    return out


def summarize(snaps: list[dict], gpu: str) -> dict | None:
    """min / max / latest of one tracked GPU's cheapest price across snapshots; None if never seen."""
    vals = [(s["ts"], s["gpus"][gpu]["usd_h_per_gpu"]) for s in snaps if s.get("gpus", {}).get(gpu)]
    if not vals:
        return None
    prices = [v for _, v in vals]
    return {"gpu": gpu, "samples": len(vals), "min": min(prices), "max": max(prices), "latest": vals[-1][1],
            "first_ts": vals[0][0], "last_ts": vals[-1][0]}
