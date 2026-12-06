"""Fleet screening: run the same job on every executor, vote, quarantine the odd one out.

The mechanism large GPU fleets use against silent data corruption (periodic screening, outlier against the fleet
baseline) and against stragglers (a node much slower than its peers on an identical probe), reduced to a small,
testable, vendor-neutral core. An executor is any callable returning an array: a local device, a remote node, a
rented GPU. Run each executor `repeats` times to also catch a device that contradicts itself (intermittent faults).

Feed it a known-answer kernel (cheap, the default of `spatial screen`) or, much better, the REAL workload and its
real input data (replay). ByteDance's OSDI 2026 paper on 23 SDC-defective production GPUs found that synthetic
microbenchmarks, the usual practice, miss over 60 % of defective devices because SDCs are data- and unit-specific,
and that replaying the exact failing workload is what finds them. A known-answer kernel is a first filter, not a
clean bill of health.

What it does not do: no real GPU fault was ever observed here. The tests inject faults.
"""

import hashlib
import statistics
import time
from dataclasses import dataclass

import numpy as np

from .consensus import VerificationError


@dataclass(frozen=True)
class ExecResult:
    name: str
    status: str          # "ok" | "outlier" | "undetermined" | "unstable" | "error"
    seconds: float
    digest: str
    error: str = ""


@dataclass(frozen=True)
class ScreenReport:
    results: tuple
    majority: str | None
    outliers: tuple
    errors: tuple
    stragglers: tuple
    reason: str
    unstable: tuple = ()

    @property
    def healthy(self) -> bool:
        return self.majority is not None and not (self.outliers or self.errors or self.stragglers or self.unstable)


def _digest(arr) -> str:
    a = np.ascontiguousarray(arr)
    h = hashlib.sha256()
    h.update(str((a.shape, a.dtype.str)).encode())
    h.update(a.tobytes())
    return h.hexdigest()


def screen(executors: dict, *, clock=time.perf_counter, straggler_factor: float = 2.0,
           straggler_min_gap_s: float = 0.05, repeats: int = 1) -> ScreenReport:
    """Run every executor `repeats` times and compare. Needs 2+ executors; 3+ to say WHICH one is wrong (with two
    that disagree, nobody can tell). A majority must hold strictly more than half of the executors that ran. An
    executor whose own repeated runs disagree is 'unstable' and left out of the vote. Timing is the median of the
    repeats. Stragglers are judged within a group of 3+ executors sharing the same `.kind` attribute on their
    callable (unset = one shared group)."""
    if len(executors) < 2:
        raise VerificationError("need at least 2 executors to screen")
    if repeats < 1:
        raise VerificationError("repeats must be at least 1")
    raw = []
    for name, fn in executors.items():
        digests, times, err = [], [], ""
        for _ in range(repeats):
            t0 = clock()
            try:
                digests.append(_digest(np.asarray(fn())))
            except Exception as e:                            # a broken executor is a finding, not a crash
                err = f"{type(e).__name__}: {e}"
            times.append(clock() - t0)
            if err:
                break
        flaky = len(set(digests)) > 1
        raw.append((name, "" if (err or flaky) else digests[0], statistics.median(times), err, flaky))
    oks = [r for r in raw if not r[3] and not r[4]]
    counts: dict = {}
    for _, d, _, _, _ in oks:
        counts[d] = counts.get(d, 0) + 1
    majority = None
    if counts:
        top, c = max(counts.items(), key=lambda kv: kv[1])
        if c >= 2 and c > len(oks) / 2:
            majority = top
    results, outliers, errors, unstable = [], [], [], []
    for name, d, s, err, flaky in raw:
        if err:
            status = "error"
            errors.append(name)
        elif flaky:
            status = "unstable"
            unstable.append(name)
        elif majority is None:
            status = "ok" if len(counts) == 1 else "undetermined"
        elif d == majority:
            status = "ok"
        else:
            status = "outlier"
            outliers.append(name)
        results.append(ExecResult(name, status, s, d, err))
    stragglers = []
    groups: dict = {}
    for n, _, s, _, _ in oks:
        groups.setdefault(getattr(executors[n], "kind", None), []).append((n, s))
    for g in groups.values():                                  # a CPU is not a straggler against GPUs: judge within a kind
        if len(g) >= 3:
            med = statistics.median(s for _, s in g)
            stragglers += [n for n, s in g if s > straggler_factor * med and s - med >= straggler_min_gap_s]
    if not oks:
        reason = "every executor failed" if len(errors) == len(raw) else "no executor gave a stable result"
    elif majority is None and len(counts) > 1:
        reason = ("results disagree and no majority exists: with only two executors nobody can tell which is wrong"
                  if len(oks) == 2 else "results disagree and no majority exists")
    elif outliers:
        reason = f"outlier(s) against a {counts[majority]}-of-{len(oks)} majority: {', '.join(outliers)}"
    elif unstable:
        reason = f"unstable executor(s), two runs of the same job disagreed: {', '.join(unstable)}"
    elif errors:
        reason = f"executor(s) failed: {', '.join(errors)}"
    elif stragglers:
        reason = f"all agree, but slow against the median: {', '.join(stragglers)}"
    else:
        reason = f"all {len(oks)} executors agree"
    return ScreenReport(tuple(results), majority, tuple(outliers), tuple(errors), tuple(stragglers), reason, tuple(unstable))


def kernel_executors(kernel, devices, n: int, **params) -> dict:
    """One executor per entry of `devices`; repeated names get a #index suffix. Kernel runs are warmed up once
    (JIT/compile) so the straggler check does not measure compilation."""
    for d in dict.fromkeys(devices):
        try:
            kernel.run(d, 8, **params)
        except Exception:
            pass                                              # surfaces as an error result in the real run
    def make(d):
        def run():
            return kernel.run(d, n, **params)
        run.kind = d                                          # screen() judges stragglers only among the same kind
        return run
    out = {}
    for i, d in enumerate(devices):
        out[d if list(devices).count(d) == 1 else f"{d}#{i}"] = make(d)
    return out


def screen_kernel(kernel, devices, n: int, *, repeats: int = 1, **params) -> ScreenReport:
    return screen(kernel_executors(kernel, devices, n, **params), repeats=repeats)
