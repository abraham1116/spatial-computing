"""TEST L-3 of docs/TESTS_NOT_DONE.md: replay agreement of a REAL language model under greedy decoding.
Same model file, same prompts, temperature 0, top_k 1, same seed; only the server's compute configuration changes (threads,
batch size), which changes how floating-point sums are split and ordered. Reports the share of byte-identical completions and
where the first divergence falls. Runs llama.cpp's llama-server in a loopback container (Docker through Colima), one config at a time.

Usage: python benchmarks/bench_replay.py [--model-volume llmdata --model-file model.gguf]
The model sits in a Docker volume (see bench_llm.py). For your own models, point the volume and file at them."""
import argparse
import json
import subprocess
import time

from common import save
from spatial.ai.llm import LlamaServer

IMAGE = "ghcr.io/ggml-org/llama.cpp:server"
PROMPTS = [
    "The capital of France is", "Explain in one sentence why the sky is blue:", "def fibonacci(n):", "Translate to French: The weather is nice today.",
    "List three prime numbers greater than 100:", "Q: What is 17 times 23? A:", "Write a haiku about the sea.", "The three laws of thermodynamics are",
    "In Python, a list comprehension that squares the numbers 1 to 5 is", "Le principal avantage d'un calcul déterministe est",
    "A silent data corruption in a GPU is", "Once upon a time, in a small village by the mountains,", "SELECT name FROM users WHERE",
    "The difference between a process and a thread is", "To reverse a string in JavaScript you can", "Photosynthesis converts",
]
CONFIGS = {"A_t1": ["-t", "1"], "A_t1_repeat": ["-t", "1"], "B_t2": ["-t", "2"], "C_t2_batch32": ["-t", "2", "-b", "32", "-ub", "32"],
           "D_flash_attn": ["-t", "2", "-fa", "on"],                                   # a different attention kernel
           "E_kv_cache_q8": ["-t", "2", "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0"]}   # a deliberately different numeric profile (quantised KV cache)


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)


def run_config(name, extra, vol, mfile, port, n_predict):
    cname = f"replay-{name.lower()}"
    sh("docker", "rm", "-f", cname)
    r = sh("docker", "run", "-d", "--rm", "--name", cname, "-p", f"127.0.0.1:{port}:8080", "-v", f"{vol}:/models:ro", IMAGE,
           "-m", f"/models/{mfile}", "--host", "0.0.0.0", "-c", "2048", *extra)
    if r.returncode:
        raise SystemExit(r.stderr)
    srv = LlamaServer(f"http://127.0.0.1:{port}", timeout=300)
    t0 = time.time()
    while not srv.healthy():
        if time.time() - t0 > 240:
            raise SystemExit(f"{name}: server not healthy after 240 s")
        time.sleep(2)
    srv.complete("warm up", 2, cache_prompt=False)
    outs, ms, toks = [], 0.0, 0
    for p in PROMPTS:
        c = srv.complete(p, n_predict, cache_prompt=False, seed=0)
        outs.append(c["text"])
        ms += c["predicted_ms"] or 0.0
        toks += c["predicted_n"] or 0
    sh("docker", "stop", cname)
    return outs, (toks / (ms / 1000.0) if ms else None)


def common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-volume", default="llmdata")
    ap.add_argument("--model-file", default="model.gguf")
    ap.add_argument("--n-predict", type=int, default=48)
    a = ap.parse_args()
    sha = sh("docker", "run", "--rm", "-v", f"{a.model_volume}:/models:ro", "alpine:3.20", "sha256sum", f"/models/{a.model_file}").stdout.split()[0]
    res = {}
    for i, (name, extra) in enumerate(CONFIGS.items()):
        print(f"running {name} {extra} ...", flush=True)
        outs, tps = run_config(name, extra, a.model_volume, a.model_file, 18081 + i, a.n_predict)
        res[name] = {"args": extra, "outputs": outs, "tokens_per_s": tps}
        print(f"  {len(outs)} completions, {tps and round(tps, 1)} tokens/s", flush=True)
    base = res["A_t1"]["outputs"]
    summary = {}
    for name, r in res.items():
        if name == "A_t1":
            continue
        same = [x == y for x, y in zip(base, r["outputs"])]
        cp = [common_prefix(x, y) / max(1, len(x)) for x, y in zip(base, r["outputs"])]
        summary[name] = {"identical_completions": f"{sum(same)}/{len(same)}", "share_identical": sum(same) / len(same),
                         "mean_share_of_text_before_first_divergence": round(sum(cp) / len(cp), 3)}
    out = {"model_file_sha256": sha, "image": IMAGE, "n_predict": a.n_predict, "n_prompts": len(PROMPTS), "greedy": True,
           "baseline": "A_t1 (1 thread)", "summary_vs_baseline": summary,
           "tokens_per_s": {k: v["tokens_per_s"] for k, v in res.items()}, "configs": {k: v["args"] for k, v in res.items()},
           "note": "one small model (Qwen2.5-0.5B Q4_K_M), CPU only, 2 vCPUs in a VM; says nothing about other models, hardware or batch sizes",
           "outputs": {k: v["outputs"] for k, v in res.items()}}
    save("llm_replay", out)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
