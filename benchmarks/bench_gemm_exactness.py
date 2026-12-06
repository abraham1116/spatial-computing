"""How far do two devices agree? An int8 x int8 -> int32 matrix product and its float32 twin, run for real on the Numba CPU and on
the Metal GPU of this machine, each in three accumulation orders, and compared with a numpy reference. Operands are generated inside
the kernel from (row, column, k, seed), so no array is passed in. `stride` (coprime to K) visits k in another order: same maths,
different accumulation order. Two float twins: one whose operands are plain multiples (a compiler may rewrite it) and one with an
offset (it cannot be rewritten as (a*b) * constants)."""
from __future__ import annotations

import sys

import numpy as np
from common import context, save

from spatial.fabric import metal
from spatial.kernel import kernel
from spatial.verify import screen_kernel


@kernel
def int_gemm(i: int, j: int, n: int, kdim: int, seed: int, stride: int):
    acc = 0
    for t in range(kdim):
        k = (t * stride) % kdim
        a = ((i * 37 + k * 91 + seed * 13) * (i + 3 * k + 7)) % 251 - 125
        b = ((j * 53 + k * 29 + seed * 7) * (j + 5 * k + 11)) % 249 - 124
        acc += a * b
    return acc


@kernel
def float_gemm(i: int, j: int, n: int, kdim: int, seed: int, stride: int):
    acc = 0.0
    for t in range(kdim):
        k = (t * stride) % kdim
        a = float(((i * 37 + k * 91 + seed * 13) * (i + 3 * k + 7)) % 251 - 125) * 0.0173
        b = float(((j * 53 + k * 29 + seed * 7) * (j + 5 * k + 11)) % 249 - 124) * 0.0091
        acc += a * b
    return int(acc * 4194304.0)


@kernel
def float_gemm_offset(i: int, j: int, n: int, kdim: int, seed: int, stride: int):
    acc = 0.0
    for t in range(kdim):
        k = (t * stride) % kdim
        a = float(((i * 37 + k * 91 + seed * 13) * (i + 3 * k + 7)) % 251 - 125) * 0.0173 + 0.37
        b = float(((j * 53 + k * 29 + seed * 7) * (j + 5 * k + 11)) % 249 - 124) * 0.0091 - 0.21
        acc += a * b
    return int(acc * 262144.0)


def reference(n, kdim, seed):
    i, k = np.arange(n)[:, None], np.arange(kdim)[None, :]
    a = ((i * 37 + k * 91 + seed * 13) * (i + 3 * k + 7)) % 251 - 125
    kk, jj = np.arange(kdim)[:, None], np.arange(n)[None, :]
    b = ((jj * 53 + kk * 29 + seed * 7) * (jj + 5 * kk + 11)) % 249 - 124
    assert a.min() >= -128 and a.max() <= 127 and b.min() >= -128 and b.max() <= 127
    return a.astype(np.int64) @ b.astype(np.int64)


def eq(x, y):
    return float((x == y).mean())


def main(n: int = 64, kdim: int = 512, seeds=(1, 2, 3), strides=(1, 7, 13)):
    assert metal.available(), "needs a Metal GPU"
    run = lambda kern, dev, seed, s: kern.run(dev, n, kdim=kdim, seed=seed, stride=s).view(np.int32)
    rows = []
    for seed in seeds:
        ref = reference(n, kdim, seed)
        ci, mi = ({s: run(int_gemm, d, seed, s) for s in strides} for d in ("cpu", "metal"))
        cf, mf = ({s: run(float_gemm, d, seed, s) for s in strides} for d in ("cpu", "metal"))
        co, mo = ({s: run(float_gemm_offset, d, seed, s) for s in strides} for d in ("cpu", "metal"))
        s0, rest = strides[0], strides[1:]
        rows.append({
            "seed": seed,
            "int_cpu_and_metal_equal_numpy_in_every_order": all(np.array_equal(x[s], ref) for x in (ci, mi) for s in strides),
            "float_cpu_vs_metal_share_equal": [eq(cf[s], mf[s]) for s in strides],
            "float_order_change_cpu_share_equal": [eq(cf[s0], cf[s]) for s in rest],
            "float_order_change_metal_share_equal": [eq(mf[s0], mf[s]) for s in rest],
            "float_offset_cpu_vs_metal_share_equal": [eq(co[s], mo[s]) for s in strides],
            "float_offset_order_change_cpu_share_equal": [eq(co[s0], co[s]) for s in rest],
            "float_offset_order_change_metal_share_equal": [eq(mo[s0], mo[s]) for s in rest]})
    sc = lambda kern: (lambda r: {"healthy": r.healthy, "reason": r.reason})(screen_kernel(kern, ("cpu", "cpu", "metal"), n, kdim=kdim, seed=1, stride=1))
    out = {"context": context(), "n": n, "kdim": kdim, "seeds": list(seeds), "strides": list(strides), "rows": rows,
           "screen_cpu_cpu_metal": {"int": sc(int_gemm), "float": sc(float_gemm), "float_offset": sc(float_gemm_offset)},
           "note": ("Integer: identical on numpy, CPU and GPU in every order. Float: CPU and GPU differ and are order-sensitive; the plain float twin was "
                    "order-invariant on Metal, which we attribute to the compiler rewriting (a*s1)*(b*s2) as (a*b)*s1*s2 (the offset twin removes that). "
                    "The rewrite was inferred from behaviour, not read in the generated code. One machine, one GPU (Intel Iris Plus 640).")}
    print(save("gemm_exactness", out))
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:3]))
