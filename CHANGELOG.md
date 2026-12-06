# Changelog

## Unreleased
- Two re-runnable experiments and their results (`benchmarks/bench_gemm_exactness.py`, `benchmarks/bench_replay.py`; see `docs/VERIFY.md`, section "Measured: how far two devices agree"): an int8 matrix product is bit-identical on numpy, the Numba CPU and the Metal GPU in every accumulation order, while its float twin is not (CPU against GPU equal on 7 to 30 % of outputs, depending on whether the compiler can rewrite it); a real 0.5B language model replays identically across thread count, batch size and flash attention (16/16) but not with an 8-bit KV cache (2/16). One machine, one GPU, one small model, CPU inference only.

## 0.31.0
- `spatial attest` (`spatial/attest.py`): signed health attestations. A screening result is signed with Ed25519 (private key file mode 600, never printed, never overwritten) and chained in an append-only history: each report carries the hash of the previous one, so removing or editing an old report breaks the chain. Integrity, **not identity**: the public key travels with the report, so a verifier must pin it (`--pubkey`). Reports state their scope and their own limits and omit host name and user.
- `spatial screen --repeats N`: a device that contradicts itself across runs is reported `unstable` and left out of the vote. Docs and reports now say what ByteDance's OSDI 2026 paper found on 23 defective production GPUs: synthetic micro-benchmarks miss over 60 % of them, SDC being data- and unit-specific, so a known-answer kernel is a first filter and replaying the real workload is what counts (read from the primary PDF, along with Meta's and Databricks' engineering posts).
- `spatial market --record FILE` / `--history FILE`: timestamped price snapshots (H100, A100, RTX 4090, RTX 5090 and each vertical) and a min/max/latest summary, the start of the history a quality-adjusted index would need. The "64 offers" question is answered: the public endpoint returns `truncated: false` on GET and POST and rejects query parameters.
- Tests that had never run: the 10 container tests (Docker through Colima) now pass on this x86_64 Mac (23 passed in `test_runtime.py` and `test_real_servers.py`); network faults simulated at the TCP level (latency, cut, black hole, recovery, half-open connections) and an authenticated flood held to exactly its quota under 16 concurrent connections (`tests/test_netfaults.py`). The test proxy first relied on `close()` alone, which on Linux does not wake a thread blocked in `recv()`: CI caught it on Ubuntu, `shutdown()` fixed it, and the file now passes inside a Linux container as well as on macOS. The micro-VM tests ran too (QEMU from MacPorts, `/opt/local/bin`). Still skipped: the ARM64 emulation test (no QEMU binfmt handler in the Colima VM; the automated attempt to register one was refused) and a test that only runs when Wine is absent (it is installed here). Full suite on this Mac: 319 passed, 2 skipped.
- Site (text only): new pages "Use cases" and "Trust and verification" in English and French, with GitHub Issues as the public contact channel; a stale "le quantique" in the French landing is gone; guards check that no removed engine is advertised and that every relative link resolves.
- Docs: `docs/TESTS_NOT_DONE.md` rewritten up to date (it said v0.9.0) with new sections for recent modules, for the owner's own language models and for a future SPU architecture; `docs/SPU.md` (integration contract, no SPU code and no assumption about its design); `ROADMAP.md` said the engines were removed in v0.22.0 (it was v0.23.0); `README.fr.md` lists the newer commands; `uv.lock` is ignored.
- 321 tests (was 290).

## 0.30.0
- New `spatial.verify.screen` / `spatial screen` (`docs/VERIFY.md`): fleet screening. The same known-answer job
  runs on every executor (a callable returning an array: a local device, a remote node, a rented GPU); the
  majority wins, the odd one out is named as an outlier, a crashing executor is reported instead of raised, and
  an executor much slower than its peers is flagged as a straggler. Needs 3+ executors to name the faulty one; with
  two that disagree it says nobody can tell. This is the mechanism large GPU fleets use against silent data
  corruption and stragglers (Llama 3: 419 unexpected interruptions in 54 days, ~78 % hardware-related; stragglers
  wasted 10.4 % of GPU hours in a production cluster study), reduced to a small vendor-neutral core.
- Honest scope: every fault in the tests is injected, and the CLI's `--simulate-fault` says so on screen; no real
  hardware fault was observed here, nothing ran on NVIDIA or AMD hardware, and a few known-answer kernels do not cover
  the data-, voltage- and temperature-dependent space where real corruption hides. What was measured for real: two CPU
  runs and one Metal run of the integer `collatz` kernel on this Mac agree bit for bit.
- Site: the docs status line now reads the version from the code, and a test checks the printed test count against
  pytest's collected total (a stale count had shipped twice).
- Fix caught by CI on macOS before release: stragglers are judged only among executors of the same kind (a Metal run
  slower than two CPU runs is not a straggler). Locally it had passed by 5 ms of margin.
- 290 tests (was 270).

## 0.29.0
- New `spatial.verify` (`docs/VERIFY.md`): redundant-execution verification. Runs the same
  kernel on 2+ devices and compares the results, exact (bit-for-bit) or within a stated
  tolerance — the same comparison this project's own kernel tests already made ad hoc between
  CPU and Metal, now a reusable, documented primitive (`consensus()`, `verify_kernel()`).
  `spatial verify --family collatz --devices cpu,metal --exact`.
- This is the first piece of what `docs/MARKET.md` already said was missing ("it does not
  prove we can capture the spread"): trusting a result computed on cheap or untrusted hardware.
  Honest about scope: not cryptographic (no zkML, no TEE attestation), not collusion-proof (two
  wrong answers that match still pass), and only exercised here against this project's own CPU
  and Metal back ends — no real rented or untrusted provider tested. 2026's actual production
  answer for untrusted GPU markets is TEEs or redundant execution/sampling, not full
  cryptographic proof of GPU floating-point execution (research-stage, reported 373x prover
  overhead for generic zkML frameworks); redundant execution is the piece buildable in pure
  software with zero new dependency.
- 270 tests (was 258).

## 0.28.0
- New `spatial.automotive.placement` (`docs/AUTOMOTIVE.md`): topological placement of a task
  graph onto a declared in-vehicle chip catalogue (flops/s, power, NPU support), minimising
  finish time while respecting dependencies and NPU-only requirements — the same "one task,
  several devices, lowest cost" idea the planner already applies to cloud devices, applied
  instead to the several heterogeneous chips a single vehicle runs today. Software only: no
  automotive silicon here to run anything on (same honesty as the generated-only CUDA/HIP/Triton
  kernel back ends), chip numbers are declared inputs, never measured by this module, no safety
  certification claim. Real documented gap behind it: DAVOS (arXiv 2601.05072, 2026) — today's
  vehicle stacks make scheduling/placement decisions independently, with no joint mechanism.
  `spatial automotive --file vehicle.json` (JSON chip + task-graph catalogue).
- Private research note 16 (`spatial-computing-private/business/16_...md`): why the three
  silicon markets this project never touches (console chips, consumer-GPU manufacturing,
  automotive ADAS chips) were reviewed for a differentiating *software* angle instead of a
  hardware one; build-farm/devkit/driver-validation angles were weak or already covered by
  `spatial.market`'s `render`/`cloud_gaming` verticals, the automotive multi-chip placement gap
  was the one with a real citable gap and a direct fit to code we already have.
- 258 tests (was 246).

## 0.27.0
- Kernel DSL: six more named planner families and console catalogue entries over `batch_score` (`pk_health`, `pk_supplychain`, `pk_maintenance`, `pk_recommendation`, `pk_recruiting`, `pk_grid`) — healthcare claims/diagnostics triage, supply-chain demand/logistics risk, predictive-maintenance sensor anomalies, e-commerce recommendation relevance, HR candidate screening, energy-grid load/anomaly scoring. Same pattern as the six 0.22.0 verticals: no per-vertical model, no duplicated logic, tested bit-for-bit identical to `pk_batch_score`. This closes out the 12-market software-side list from the private business research (notes 14/15): every market identified there now has a named, tested, runnable preset.
- 12 verticals total now, all delegating to the one `batch_score` kernel (0.20.0): `pk_rtb`, `pk_credit`, `pk_claims`, `pk_alerts`, `pk_moderation`, `pk_telecom`, `pk_health`, `pk_supplychain`, `pk_maintenance`, `pk_recommendation`, `pk_recruiting`, `pk_grid`.
- 246 tests (was 240).

## 0.26.0
- `spatial.market`: `--vertical cloud_gaming` (`VERTICALS["cloud_gaming"]`: RTX 4070/4080/4090/5070/5080/5090) — the software side of the consoles/game-streaming market, same mechanism as `render`. Not a console chip, never will be: this is where to place a streamed game session at the lowest measured cost. Confirmed live: cheapest reliable card was an RTX 5090 at 0.213 $/h.
- Tests parametrized over both verticals (`render`, `cloud_gaming`); a new test checks neither preset ever names a datacenter chip (H100/A100/B200) by mistake.
- 240 tests (was 236).

## 0.25.0
- `spatial.market`: `--vertical render` (`VERTICALS["render"]`, `cheapest_among()`/`spread_among()`/`cheapest_for()`/`spread_for()`) applies the same GPU-arbitrage mechanism to 3D rendering/VFX render-farm cards (RTX 4090/5090/4080/5080, RTX PRO 6000/5000, RTX A6000, RTX 6000 Ada) instead of one datacenter chip — the consumer-GPU market NVIDIA also sells into, reached here without owning any hardware. Confirmed live on 17 Nov 2026: cheapest reliable render card was an RTX 5090 at 0.213 $/h. Same pattern as `pk_rtb`/`pk_credit`/... over `batch_score`: a preset name over one mechanism, zero duplicated logic (tested: `cheapest_for("render")` returns exactly `cheapest_among(VERTICALS["render"])`).
- Live-market test stabilized: one real network call per test module instead of two in quick succession (was flaky on a shared runner).
- 236 tests (was 232).

## 0.24.0
- New `spatial.market` (`docs/MARKET.md`): reads real, live GPU prices from Vast.ai's public marketplace — no API key, no account, no money spent, read-only. `spatial market --gpu H100 [--neocloud-usd-per-hour X]` prints the cheapest sufficiently-reliable (>= 0.5 by default) listing, or the arbitrage spread against a reference price the caller supplies. Confirmed by a real call on 17 Nov 2026: cheapest reliable H100 was 2.336 $/h. RunPod's equivalent catalog endpoint needs an API key (confirmed: unauthenticated request returns HTTP 401), so only Vast.ai is read for now.
- This makes the GPU-arbitrage pricing idea checkable against live numbers instead of a cited blog figure; it does not rent hardware or run a job — that stays a separate, later, money-spending step needing explicit go-ahead each time.
- Tests: parsing against a frozen real sample (no network) plus one real live call, skipped gracefully if the marketplace is unreachable.
- 232 tests (was 226).

## 0.23.0
**Removed: SPATIAL Q (quantum language, compiler, simulators, QIR/OpenQASM export, real-hardware run) and the Scientific, Simulation and Holographic engines.** None of the markets this project targets — ad-tech/RTB, credit, insurance, security alerts, content moderation, telecom, gaming, automotive simulation, robotics — has any use for a quantum language or the toy scientific/simulation/holographic demo solvers; they added surface area without serving the "optimize compute across these markets" direction. Removed: the `spatial.q`, `spatial.scientific`, `spatial.simulation`, `spatial.holographic` packages; the `spatial q` and `spatial bench q` CLI subcommands and the `spatialq` console script; the `quantum` and `qpu` pip extras (Qiskit, Qiskit Aer, pyqir, qiskit-ibm-runtime are no longer dependencies); `Job.quantum()`, `Objective.allow_qpu`/`require_hardware`, `Prices.qpu_*`; the `heat`/`nbody`/`hologram`/`option`/`ode` planner families and their workloads; `examples/*.sq`; `docs/06_SPATIAL_Q_SPEC.md`, `docs/QPU.md`; the SPATIAL Q site page and landing-page section (EN+FR); 9 test files trimmed or removed (`test_optimizer.py`, `test_q.py`, `test_v07.py` deleted outright; `test_domains.py`, `test_engines.py`, `test_hardening.py`, `test_unified.py`, `test_v02.py`, `test_v03.py`, `test_v05.py` kept their non-quantum/non-science tests).
- Runtime's micro-VM and OCI-container routes, the fleet, the console, the kernel DSL (incl. the market-vertical presets) and all tests for them are unaffected: this removal touched nothing that the 15 researched markets (notes 10/12/14/15 in the private repo) depend on.
- 226 tests (was 274; the difference is entirely removed quantum/science tests, not a loss of coverage elsewhere).

## 0.22.0
- Kernel DSL: six named planner families (`pk_rtb`, `pk_credit`, `pk_claims`, `pk_alerts`, `pk_moderation`, `pk_telecom`) and console catalogue entries, each a presentation name over the one `batch_score` kernel (0.20.0) — real-time ad-bid scoring, credit/loan applications, insurance claims, SIEM security alerts, content moderation, telecom billing/fraud. No per-vertical model, no real data, no duplicated logic: a parametrized test checks each name returns bit-for-bit the same result as `pk_batch_score` for the same inputs.
- Positioning: this is the software side; the hardware/placement side (CPU/Metal/CUDA/HIP/Triton/ARM64) was already shared across all of them since 0.21.0.
- 274 tests (was 268).

## 0.21.0
- Runtime: the `container` route offers a foreign architecture (ARM64 from this x86_64 Mac, the common case for robotics/automotive/edge hardware) through QEMU user-mode emulation (binfmt_misc), when the OCI daemon has it registered — probed with a real tiny container run, never guessed; the reason text always distinguishes "emulated" from native and never claims to be native. Same isolation flags (read-only root, no network, no capabilities, 256 MiB) on the emulated path as the native one.
- Fleet: the remote runner (`spatial/runtime/runner.py`, protocol SWP/1) now gates on the node's own real architecture (`platform.machine()`) instead of a hardcoded `x86_64`, so a future ARM64 node (a Jetson, a Raspberry Pi) could in principle join a fleet; its micro-VM sandbox is still x86_64-only (no aarch64 kernel/busybox vendored — a separate piece of work, needs real ARM hardware to validate). `spatial/runtime/microvm.py` now explicitly reports itself unavailable on a non-x86_64 host instead of silently looking for an x86_64 emulator it cannot use as a same-architecture VM.
- New shared `spatial/runtime/arch.py` (`host_arch()`), used by `planner.py`, `microvm.py` and `runner.py` instead of three copies of the same `platform.machine()` mapping.
- CI: `docker/setup-qemu-action` registers QEMU binfmt handlers on the Linux runner, so the cross-architecture container tests actually run there, not just offer a plausible-looking skip.
- Positioning: this closes the concrete gap (hardcoded `"x86_64"` checks, found by reading our own code, not a market claim) that stood between this runtime and robotics/automotive/console edge hardware, which is overwhelmingly ARM. No ARM hardware has been tested; only x86_64-hosted emulation.
- 268 tests (was 260).

## 0.20.0
- Kernel DSL: `batch_score`, a batch-scoring kernel (planner family `pk_batch_score`) — the same per-element placement problem as `mandelbrot`/`collatz`, applied to a batch-scoring shape (fraud/risk, ranking, recommendation, anomaly detection: any software that scores many independent items in a batch or a stream). Synthetic signals and weights, no trained model, no real data: it demonstrates that the planner places and measures a batch-scoring job exactly like it places a scientific kernel, on CPU and Metal, generated for CUDA/HIP/Triton too. Added to the console's curated job catalogue (`pk_batch_score_cpu`).
- Positioning: the planner's "one job, lowest measured cost" placement is not scientific-kernel-only; it is the same placement problem for any software that scores items in batch, independent of what domain the numbers represent.
- 260 tests (was 259).

## 0.19.0
- Kernel DSL: Triton back end (`to_triton()`), generated only, like CUDA and HIP: no NVIDIA, AMD, or Intel GPU and no `triton` package here, so this source has never been passed to `triton.jit`, compiled, or run. One Triton "program" per output pixel, same shape as the CUDA back end. Integer `//` truncates toward zero via a float32 cast (Triton's own `//` floors like Python); `and`/`or` become `&`/`|` after boolifying each side (tensors have no short-circuit evaluation); no reduction variant (Triton's cross-program reduction does not map onto the single-pass shared-memory shape the other back ends use). `run()`/`reduce()` refuse `"triton"` honestly, the same way they already refused `"cuda"`/`"hip"`; `"hip"` now gets the same honest message from `run()` too (it previously fell through to a generic "unknown device"). `tl`, `triton`, `out_ptr` added to the reserved names.
- 259 tests (was 257).

## 0.18.0
- Invoices: legal mentions by seller country (FR, DE, ES, IT, NL, BE, GB checklist: registration number, legal form, share capital, tax number), localized reverse-charge phrase, due date and service period, payment details (IBAN validated by its check digits, BIC), payment terms, French late-payment mentions; the operator warning names what is missing for the seller's country.
- E-invoicing: `GET /api/invoices/{id}/ubl` and `/api/credit-notes/{id}/ubl` return UBL 2.1 XML with the Peppol BIS 3.0 / EN 16931 identifiers. Generated files validate against the official OASIS UBL 2.1 schemas (in `tests/data/ubl`). Not checked against the Peppol Schematron business rules and not sent through any network (no Peppol access point, no Chorus Pro, no Factur-X).
- Customers: city, postal code and billing e-mail on the organization's billing details.
- Roles: per-app scope on members and invitations (a member limited to some apps sees only those; the others answer 404); Team page shows and edits it.
- Console service: `--embedded-hub` runs the fleet hub in the same process (one container, one command); `HUB_MASTER_KEY` environment variable for hosts that give secrets only that way; `--smtp-ca-file` for a private relay (certificates are always verified). Fly and Render templates in `deploy/`, **untested**.
- Remote desktop: `d.upload()` / `d.download()` and `spatial desktop --upload FILE` (single files, 16 MiB, safe names); `xcalc` added.
- Tests against real servers started in containers: Mailpit (SMTP, STARTTLS, login, certificate and password failures), stripe-mock (Stripe's own mock: checkout session and refund requests), Dex (a real OpenID Connect provider: authorization code with PKCE, RS256 verification against its keys, single-use state).
- SAML is deliberately not implemented: put an OpenID Connect broker (Dex, Keycloak) in front of your SAML identity provider.
- Full suite: 256 passed, 1 skipped.

## 0.17.0
- Console: OpenID Connect single sign-on (PKCE, RS256 verification); custom roles built from permissions with a no-escalation rule; VAT-number validation (format and check digits, optional VIES); credit notes with PDF and Stripe refunds; operator warnings; QR code for two-factor setup (own encoder, checked against the `qrcode` library module for module).
- Remote desktop: clipboard switch and a view-only password (`--no-clipboard`, `--view-link`), verified with a real RFB client.
- 61 platform tests (was 33); the full suite is 242 tests.

## 0.16.0
- Console: organizations with four roles and e-mailed invitations, an organization switcher, a Team page; two-factor sign-in (TOTP + recovery codes); e-mail verification; operator-set prices and tax in Admin (stored, validated, invoices keep issued prices); tax by customer country with a simplified reverse charge; gap-free numbered invoices with PDF; billing details; SMTP mail queue with retries; per-user and per-token rate limits; pagination; database migration of older versions.
- Remote desktop: `spatial.runtime.desktop` runs xterm, xclock or mousepad in a container and serves it through noVNC (loopback only, one-time password, no capabilities, read-only root).
- CLI: `spatial desktop`. 33 platform tests (was 18), plus a desktop test.

## 0.15.0
- New: console and account service (`spatial platform serve`): sign up / sign in / reset, apps linked to the fleet (tenant `appN`), API keys as scoped hub credentials shown once and revocable on the running hub, usage metering from the hub's `--usage-file`, free allowance and invoices, Stripe Checkout with a signed webhook (never marked paid without it), single-page console. 14 tests plus a driven browser session. See `docs/PLATFORM.md`.
- Console v2: Overview with a get-started checklist, Apps with tabs (Overview, Keys, Connect, Jobs, Settings), Jobs (curated workload catalogue with bounds), Fleet (your nodes and queue from the hub), API keys, Usage & billing, Settings (Profile, Security with sessions, Account tokens for a REST API, Activity, Data export and deletion), Admin. New app and new key open in place instead of redirecting. Docs and landing aligned: Console and REST API pages, "Get started" leads to sign-up when a console URL is configured.
- Podman 5.8.10 passes the container-route tests as well as Docker.
- Hub: `--usage-file`, `--revoked-file`; tenant is the part of the credential name before `:`.
- Production layout: `Dockerfile`, `docker-compose.yml` (hub, console, Caddy HTTPS), `deploy/`, `docs/DEPLOY.md`.
- Site: Console page, optional Sign in link (`CONSOLE_URL` at build time).
- Runtime: the `container` route now runs (static Linux ELF in Docker or Podman, read-only root, no network, no capabilities, non-root, memory and process limits; opt-in network and a shared folder copied in and back). Only a daemon that answers counts as available.
- `spatial serve hub` forwards the hub's own flags (`--state-file`, `--usage-file`, `--revoked-file`, `--peer`...): they were documented but rejected before (found while building the Docker image).
- AI: `spatial.ai.llm` client for a llama.cpp server; `benchmarks/bench_llm.py` measured prefix-cache reuse on a real model (946-token prompt: at least x41 on the prompt phase, identical answers 5 of 5).
- Wine: a graphical app window was seen (Notepad); helper `benchmarks/hardware/wine_windows.swift`.

## 0.14.0
- Hub: majority election for three or more hubs (`QuorumController`: terms, votes, lease, term file; election safety, not a replicated log).
- Hub: finished tasks and cache-affinity keys are capped (`--max-finished`, default 5,000). The soak test showed unbounded growth (+12.5 MiB/h) before.
- Kernels: whole-grid reductions with threadgroup shared memory on Metal (exact for integers), CPU reduction, HIP source generation, reserved-name checks.
- `benchmarks/soak.py` and `benchmarks/verify.py` with a weekly `verify.yml` workflow.
- Site: new pages Accelerators, Interconnect, Operations, Roadmap, Changelog in English and French; dashboard screenshot.

## 0.13.0
- Hub high availability: `--peer` / `--name` start an active/standby pair; the standby copies the state, promotes itself after 6 s of silence (epoch + 1), and agents and CLI accept `h1:p,h2:p`. A returning old active hub steps down. Measured about 6.7 s from `kill -9` to a task finishing on the survivor. No consensus: see `docs/HA.md`.
- Dashboard: `spatial dashboard` (read-only, 127.0.0.1 only, random key, Host check) and alerts: `spatial watch`, edge-triggered, optional webhook.
- Hub ops: `role`, `snapshot` (scope `fleet:replicate`), `queue`.

## 0.12.2
- Planner: when the two reduced probes cannot separate a fixed start-up cost from the per-unit speed (a flat or negative slope), it now probes once more at half size instead of scaling proportionally from the larger probe, which could overestimate a GPU's cost by up to the scale ratio. Seen as a flaky CPU-instead-of-GPU choice on a shared CI Mac; decision quality on the reference Mac unchanged (fabric 7 of 7).

## 0.12.1
- Protocol: handshake timeout (a silent peer used to hold a thread forever), 512-connection cap, listen backlog 1,024 (the default of 5 refused simultaneous reconnects), malformed authenticated records no longer kill the handler thread.
- Hub: `--state-file` persistence with atomic snapshots; running tasks requeued after a restart; late results accepted.
- New tests and benchmarks: `tests/test_hardening.py`, `benchmarks/bench_scale.py` (100, 300, 1,000 simulated agents), interconnect at N=6 and N=16.

## 0.12.0
- New: virtual interconnect (`spatial.interconnect`): ring, halving-doubling and tree all-reduce plus broadcast between processes over SWP/2, with an alpha-beta cost model. Measured: the shared-link model picked the fastest algorithm in 1 of 6 sizes; calibrated per algorithm, 4 of 6 on an unseen rank count. About 3,000x below NVLink 5 on bandwidth (vendor figure).
- New: portable kernels (`spatial.kernel`): one kernel source, Numba CPU, generated Metal and generated CUDA C (CUDA never run). Integer kernel bit-identical on CPU and Metal; planner families `pk_mandel` and `pk_collatz` (4 of 6 device choices right).
- Fleet hub: weighted fair share between tenants, all-or-nothing gang scheduling with node holds, cache-affinity routing. Still pull-based: nothing running is preempted.
- Docs: `docs/INTERCONNECT.md`, `docs/KERNELS.md` (includes why ZLUDA is not used).

## 0.11.0
- New: virtual accelerator fabric. The same job (`mandel_f32`) has CPU, Metal GPU and NVIDIA (`numba.cuda`, never run on real hardware) implementations; the planner picks by measured cost. 7 of 7 device choices correct on the reference Mac (CPU up to n = 600, Metal GPU from n = 1024). `spatial devices` lists the devices.
- Per-device prices (`Prices.device_usd_h`).
- Docs: `docs/FABRIC.md`.

## 0.10.0
- New: one objective for every engine. `spatial.unified.Planner` and `spatial optimize`: each engine proposes priced options for a job (compute/simulation/scientific/holographic families, fleet nodes, tiered memory, runtime routes, quantum backends, AI cache); one function ranks them by cost within the stated constraints; executing a plan records the estimate beside reality and calibrates the next one.
- Science, simulation and holographic workloads (heat, N-body, hologram, option pricing, ODE) join the allow-list, so the planner and the fleet can run them.
- Decision quality measured by running every option: 12 of 13 tuning cases and 12 of 12 held-out cases picked the truly fastest option (`benchmarks/bench_unified.py`).
- Docs: `docs/OBJECTIVE.md`.

## 0.9.0
- New: Spatial Fleet. `spatial agent` measures a machine continuously and runs allow-listed tasks; `spatial serve hub` stores the fleet's measurements, places tasks, and produces recommendations with evidence; `spatial fleet status|advise|submit|result`.
- Fix: the hash-chained ledger could break under concurrent writers (one thread per connection). Now locked; test added.
- Docs: `docs/INFRASTRUCTURE.md`.

## 0.8.0
- Core: SWP/2 with forward secrecy (ephemeral X25519 mixed with the secret); scoped credentials with expiry, quotas, revocation and a hash-chained audit log (`spatial token init|issue`, `--master-key-file` on every service).
- SPATIAL Q: commutation-aware optimizer rules, fuzz-tested.
- Benchmarks: CPU runs repeated 9 and 7 times with quartiles; new 24 GiB dataset-larger-than-RAM test.
- Docs: `docs/TESTS_NOT_DONE.md` and ready-to-run hardware scripts in `benchmarks/hardware/`.
- CI: Python 3.10, 3.11 and 3.13 added.

## 0.7.0
- SPATIAL Q: asymmetric readout error in the simulator (`readout=(p01, p10)`), motivated by real hardware data.
- Benchmark `bench_qpu.py`: one batched IBM job, ideal / depolarising / readout models fitted and compared (`docs/QPU.md`).

## 0.6.1
- Fix: the `qpu` backend now raises a clear BackendUnavailable when `qiskit-ibm-runtime` is not installed.

## 0.6.0
- SPATIAL Q: real QPU backend for IBM Quantum (`qpu` extra); refuses with the real reason when the token or instance is missing.
- Landing page reorganised around the seven engines and the shared core, with one measured proof per engine.
- Published on PyPI.

## 0.5.0
- Memory: several writers on shared pages (versioned compare-and-swap on the page server).
- SPATIAL Q: QIR adaptive profile for dynamic circuits; classical part compiled to Python bytecode (`--compiled`).
- Docs: `docs/LIMITATIONS.md`, current and in English.

## 0.4.0
- A real, tested component in every engine: AI (toy transformer with KV cache, restore vs recompute through the tiered store), Scientific (RK4 job), Simulation (N-body), Intelligence (predictor drives the scheduler), Holographic (hologram synthesis and numerical reconstruction).
- Runtime: Windows console binary verified under Wine.

## 0.3.0
- Runtime: sandboxed remote runner (`spatial serve runtime`), Linux ELF only, always inside a micro-VM; Wine route picks up a user-level Wine build.
- SPATIAL Q: OpenQASM 2 export (`spatial q qasm2`), shot cost from caller-supplied prices.
- Compute: `nvidia-smi` GPU detection (parser tested, not run on real hardware), `cost` objective in the scheduler.

## 0.2.0
- Core: SWP/1 encrypted protocol (AES-256-GCM), hash-chained ledger.
- Compute: priority task queue across workers with re-queue on failure.
- Memory: encrypted and replicated far tier.
- Runtime: read-only input files in the micro-VM.
- SPATIAL Q: sub-kernels with qubit parameters, depolarising noise, QIR base-profile export.

## 0.1.0
- First public release.
