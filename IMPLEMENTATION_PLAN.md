# IMPLEMENTATION PLAN: BitTorrent-Style P2P Swarm with Live Web Dashboard

> **Audience:** an autonomous coding agent (Antigravity). This file is the single source of truth.
> **Course:** CS3001 Computer Networks, Project 1 (FAST-NUCES Karachi, Fall 2026).
> **Team:** Shamveel Khan (24K-0962), Lucky Kumar (24K-0932).

---

## 0. Rules for the implementing agent (read first)

1. **Do NOT write tests.** No unit tests, no integration tests, no `tests/` folder, no pytest/unittest config, no mocks, no fixtures, no CI test steps. Verification is done by a human running the commands in section 14 (Demo checklist).
2. **Do not ask questions.** All major decisions are already made in this file. If something is ambiguous, pick the simplest option that satisfies the spec and append a one-line note to `docs/DECISIONS.md`.
3. **Work phase by phase** (section 13). Finish and manually run the phase's "Run it" command before starting the next phase.
4. **Cross-platform is mandatory.** Everything must run on **Arch Linux** and **native Windows 10/11** (except the Mininet backend, which is Linux-only; see section 2). Cross-platform rules:
   - Use `pathlib.Path` for all paths. Open every text file with `encoding="utf-8"`.
   - Never use `os.fork`, `signal.SIGKILL`, `uvloop`, `loop.add_signal_handler` (unsupported on Windows), `os.pwrite`, `fcntl`, or unix domain sockets.
   - Spawn child processes with `[sys.executable, "-m", "swarm", ...]`, never with bare `python`, shell scripts, or `bash -c`. On Windows add `creationflags=subprocess.CREATE_NEW_PROCESS_GROUP`.
   - Stop processes with `psutil` (terminate the process and its children, then kill after a 3 s grace period).
   - Handle Ctrl-C via `KeyboardInterrupt` / `asyncio.CancelledError`, not Unix signals.
   - Use only the default asyncio event loop (Proactor on Windows is fine).
   - Wrap Linux-only code (tc, Mininet, dumpcap) behind `if sys.platform.startswith("linux")` and give a clear error message elsewhere.
5. **Python 3.11+.** Read config with stdlib `tomllib`. Keep third-party dependencies to the list in section 3.
6. **No frontend build step.** The dashboard is plain HTML + CSS + ES modules, with JS libraries vendored into `static/vendor/` by a Python script. No Node, npm, bundlers, or CDN links at runtime (the demo must work offline).
7. Keep code readable and commented where the networking logic is non-obvious; the code will be read by the course instructor.

---

## 1. Goal and scope

Build the system described in the project proposal:

| Proposal item | Implemented as |
|---|---|
| F1 Tracker | Flask HTTP tracker, announce + heartbeat expiry |
| F2 Manifest/integrity | 256 KB chunks, JSON manifest, SHA-256 per chunk, re-request on failure |
| F3 Wire protocol | Length-prefixed framing; HANDSHAKE, BITFIELD |
| F4 Uploader | REQUEST -> PIECE serving, HAVE broadcast |
| F5 Parallel downloader | Multi-connection, pipelined requests, random-first then rarest-first |
| F6 Client-server baseline | Plain HTTP/1.1 server + client over TCP 6881 |
| F7 Lifecycle/faults | Re-announce, reconnect, re-request, seed/leecher transitions |
| Mininet topology | 2 routers, 4 subnets, static routes, `tc netem` + `tc tbf` |
| Experiments | N = 2,4,8,16; 3 network conditions x 3 runs; mean and std |
| Evidence | `.pcapng` traces + annotated screenshots |

**Addition beyond the proposal (user request):** a polished, presentable **web dashboard** that visualizes the swarm live, the topology, metrics, a protocol inspector, experiment control, and results. Peers, tracker, baseline, orchestration, and analysis are all **Python**.

The dashboard is an *extra*. It must never perturb the measurements (see telemetry design, section 6.7).

---

## 2. Platform strategy (Arch Linux + Windows)

Mininet needs the Linux kernel (network namespaces, `tc`). It cannot run natively on Windows. Therefore the project has **two interchangeable network backends**, selected by `--backend`:

| Backend | Runs on | What it does | Used for |
|---|---|---|---|
| `mininet` | Arch Linux (root). Windows only via WSL2, best effort (needs a WSL kernel with `sch_netem`/`sch_tbf`) | Real routed topology, real `tc netem`/`tbf`, real packet captures | **Final graded results, pcap evidence, topology/routing/traceroute screenshots** |
| `emulation` | Arch **and** native Windows, no admin rights | All processes on loopback. Shaping is done in the application layer (token bucket + delay + loss model, section 7.3) | Development, live demos on any laptop, dashboard work |

Rules:
- **All Python code in the peer/tracker/baseline/dashboard is identical for both backends.** Only the "launch + shape" layer differs (`swarm/backends/`).
- Every result row and every dashboard view carries a `backend` badge (`MININET` or `EMULATED`). Emulated numbers must never be presented as Mininet numbers.
- In `mininet` backend, application-level throttling is **off** (tc does the shaping). In `emulation` backend it is **on**. Never shape twice.

---

## 3. Tech stack and dependencies

`requirements.txt` (pip, works on Arch venv and Windows):
```
flask>=3.0
psutil>=5.9
pandas>=2.0
numpy>=1.26
matplotlib>=3.8
```

System packages (Mininet backend only, Arch Linux):
```
sudo pacman -S --needed python python-pip iproute2 iperf3 traceroute ethtool wireshark-cli tcpdump openvswitch
# Mininet from the AUR (or build from source: https://github.com/mininet/mininet)
yay -S mininet
sudo systemctl enable --now ovsdb-server ovs-vswitchd   # if using OVS switches
```
Mininet's Python module is installed system-wide, so create the venv with `python -m venv --system-site-packages .venv` on Arch.
Config option `mininet.switch = "ovs" | "linuxbridge"` (default `"ovs"`; fall back to Linux bridge if OVS is unavailable).

Frontend libraries (vendored by `python -m swarm setup-vendor`, which downloads them once into `swarm/dashboard/static/vendor/`):
- **D3 v7** (swarm graph, topology diagram)
- **Plotly.js (basic bundle)** (all charts, including error bars)
- No CSS framework. Hand-written CSS with CSS variables. System font stack (optionally vendor Inter as woff2).

---

## 4. Repository layout

```
p2pswarm/
├── README.md                       # reproduction guide (Arch + Windows + Mininet)
├── IMPLEMENTATION_PLAN.md          # this file
├── requirements.txt
├── config.toml                     # all tunables (section 5)
├── scripts/
│   ├── setup.sh                    # Arch: venv, pip install, setup-vendor, hints for pacman/AUR
│   └── setup.ps1                   # Windows: venv, pip install, setup-vendor
├── docs/
│   ├── DECISIONS.md                # agent appends ambiguity decisions here
│   ├── PROTOCOL.md                 # wire format reference (generated from section 6.3)
│   └── screenshots/                # filled by humans during evidence phase
├── tools/
│   └── p2pswarm.lua                # Wireshark dissector for the peer protocol (TCP 6881)
├── data/                           # generated file + manifest (git-ignored)
├── runs/                           # per-run working dirs: telemetry, logs, peer storage (git-ignored)
├── results/
│   ├── runs.csv                    # one row per run
│   ├── summary.csv                 # mean/std per (backend, mode, N, condition)
│   ├── figures/                    # matplotlib PNG + PDF for the report
│   └── captures/                   # .pcapng evidence (Mininet only)
└── swarm/
    ├── __main__.py                 # CLI entry (argparse subcommands, section 12)
    ├── common/
    │   ├── config.py               # loads config.toml, dataclasses
    │   ├── manifest.py             # make_manifest(), load_manifest(), manifest_hash()
    │   ├── protocol.py             # framing, message encode/decode (section 6.3)
    │   ├── telemetry.py            # JSONL writer used by every process
    │   └── theory.py               # Kurose-Ross formulas
    ├── tracker/
    │   ├── app.py                  # Flask app (announce, swarm API)
    │   └── state.py                # in-memory swarm table + expiry
    ├── peer/
    │   ├── node.py                 # PeerNode: lifecycle, announce loop, listener
    │   ├── conn.py                 # Connection: handshake, read loop, send queue
    │   ├── picker.py               # random-first + rarest-first
    │   ├── storage.py              # bitfield + file-backed piece store
    │   └── throttle.py             # token bucket + ShapedWriter (emulation only)
    ├── baseline/
    │   ├── server.py               # asyncio HTTP/1.1 file server
    │   └── client.py               # asyncio HTTP client + verification
    ├── backends/
    │   ├── base.py                 # Backend interface
    │   ├── emulation.py            # loopback launcher + app-layer shaping params
    │   ├── mininet_backend.py      # Linux only: topology, routing, tc, launch, capture
    │   └── procs.py                # cross-platform process spawn/kill (psutil)
    ├── orchestrator/
    │   ├── runner.py               # one run: prepare -> launch -> barrier -> wait -> collect
    │   ├── experiments.py          # matrix runner, resumable
    │   └── analysis.py             # aggregate CSV, figures (matplotlib)
    └── dashboard/
        ├── app.py                  # Flask: static files, REST, SSE stream, control API
        ├── collector.py            # tails telemetry JSONL -> in-memory RunState
        └── static/
            ├── index.html
            ├── css/app.css
            ├── vendor/             # d3, plotly (filled by setup-vendor)
            └── js/
                ├── main.js         # hash router, SSE client, global store
                ├── api.js
                ├── components/{graph.js, heatmap.js, charts.js, toast.js}
                └── views/{live.js, chunks.js, topology.js, metrics.js,
                           inspector.js, control.js, results.js, evidence.js}
```

---

## 5. Configuration (`config.toml`)

```toml
[file]
chunk_size = 262144            # 256 KiB (fixed by the proposal)
default_size_mb = 50
seed_value = 1                 # deterministic pseudo-random test file

[tracker]
host = "0.0.0.0"
port = 5000
announce_interval = 15         # seconds, heartbeat
peer_timeout = 45              # remove peer if silent this long
max_peers_returned = 30

[peer]
listen_port = 6881
max_connections = 8
min_connections = 4
pipeline_depth = 5             # outstanding REQUESTs per connection
request_timeout = 10           # seconds before re-request
random_first_count = 4         # pieces chosen randomly before rarest-first
reconnect_interval = 5
corrupt_prob = 0.0             # fault injection: probability a served PIECE is corrupted

[rates]                        # Mbps, from the proposal
seed_upload = 20
peer_upload = 5

[experiment]
n_values = [2, 4, 8, 16]
reps = 3
conditions = [                 # applied on the transit link
  { name = "base",      rtt_ms = 20,  loss_pct = 0 },
  { name = "rtt100",    rtt_ms = 100, loss_pct = 0 },
  { name = "rtt200",    rtt_ms = 200, loss_pct = 0 },
  { name = "loss2",     rtt_ms = 20,  loss_pct = 2 },
  { name = "loss5",     rtt_ms = 20,  loss_pct = 5 },
]
quick_file_mb = 10             # "--quick" uses this size to finish runs ~5x faster

[mininet]
switch = "ovs"
transit_netem_limit = 1000
```

---

## 6. Core component specifications

### 6.1 Manifest (`common/manifest.py`)
- `python -m swarm make-file --size-mb 50` generates `data/file_50mb.bin` using `random.Random(seed).randbytes()` in blocks (deterministic, identical on every OS), then writes `data/file_50mb.manifest.json`.
- Manifest JSON: `{ "name", "size", "chunk_size", "num_chunks", "chunk_hashes": [hex sha256 ...] }` (50 MB -> 200 chunks; the last chunk may be shorter).
- `manifest_hash` = SHA-256 of the canonical JSON (`sort_keys=True, separators=(",",":")`). This is the `file_id` used by the tracker and the handshake.
- The manifest is distributed out-of-band: every process receives `--manifest <path>` (shared filesystem). This is allowed by the proposal ("the manifest is shared with all peers").

### 6.2 Tracker (`tracker/`) - Flask over HTTP, TCP 5000
- `GET /announce` with query params: `file_id, peer_id, ip (optional; default = request source IP), port, event (started|completed|stopped|"" for heartbeat), group (A|B|C label), uploaded, downloaded, left`.
- Response JSON: `{ "interval": 15, "complete": <seeds>, "incomplete": <leechers>, "peers": [ {"peer_id","ip","port","group","role"} ... ] }`. The list excludes the requester and is capped at `max_peers_returned` (random sample).
- State: dict `file_id -> {peer_id -> PeerEntry(ip, port, group, role, last_seen, uploaded, downloaded, left)}` guarded by a lock. A background thread removes entries older than `peer_timeout` and emits an `expire` telemetry event.
- `stopped` removes the peer immediately. `completed` flips role to `seed`.
- `GET /api/swarm` returns the full table (used by the dashboard and for screenshots). `GET /health` returns `ok`.
- Run Flask with `threaded=True`, `use_reloader=False`, werkzeug request logging reduced to warnings.
- Announce traffic must stay plain HTTP so Wireshark decodes it natively.

### 6.3 Peer wire protocol (`common/protocol.py`)
Frame: `[4-byte big-endian length][1-byte type][payload]`, where **length = 1 + len(payload)** (type byte counted). Length 0 = keep-alive. Reject frames larger than `chunk_size + 64` (protocol error, close connection).

| Type | Code | Payload |
|---|---|---|
| HANDSHAKE | 0 | `pstr` = ASCII `P2PSWARM1` (9 B) + `file_id` (32 B raw sha256) + `peer_id` (20 B ASCII, padded) |
| BITFIELD | 1 | packed bits, MSB-first, `ceil(num_chunks/8)` bytes |
| REQUEST | 2 | `!I index` |
| PIECE | 3 | `!I index` + chunk data |
| HAVE | 4 | `!I index` |

(Optional stretch: CHOKE=5, UNCHOKE=6 for tit-for-tat.)

Connection start: both sides send HANDSHAKE immediately; each verifies `pstr` and `file_id` (mismatch -> close); then each sends BITFIELD (even if all zeros). Provide `encode_*` / `decode_*` helpers and an async `read_frame(reader)` that uses `readexactly`.

### 6.4 Peer engine (`peer/`)
One asyncio process per peer; acts as downloader and uploader simultaneously.

**Startup:** load manifest -> open storage -> start TCP listener on `--port` -> announce `started` -> wait until `--start-at <epoch>` (barrier, so all leechers begin together) -> connect to peers from the tracker list.

**Storage (`storage.py`):** file-backed. Leecher preallocates `runs/<run>/peers/<id>/file.bin`; write with `f.seek(i*chunk_size); f.write(data)` (no `pwrite`). Seed reads the original file. Maintains `have: set[int]`, a packed bitfield, and `is_complete`.

**Connections (`conn.py`):** per-connection state: remote bitfield, in-flight request set, bytes up/down, a send queue drained by one writer task so frames never interleave. Dedupe duplicate connections between the same two peer_ids (lower peer_id keeps its outbound connection).

**Picker (`picker.py`):**
- Candidate pieces = remote has it AND we lack it AND not already in flight on another connection.
- If `len(have) < random_first_count` -> random choice. Otherwise **rarest-first**: availability = count over all connected remote bitfields (+ HAVE updates); pick minimum, break ties randomly.
- Keep up to `pipeline_depth` outstanding REQUESTs per connection.
- Avoid re-requesting a failed piece from the peer that served the corrupt copy if another source exists.
- Optional (config `endgame = true`): when remaining pieces <= 5, allow duplicate requests and send cancel-by-ignore.

**On PIECE:** verify `sha256(data) == manifest.chunk_hashes[i]`.
- OK -> store, update `have`, send `HAVE i` to all neighbours, refill pipeline.
- Fail -> `hash_fail += 1`, `rerequests += 1`, discard, free the piece for re-request, emit `hash_fail` event.

**Uploader:** on `REQUEST i` -> if we have `i`, send `PIECE i` (apply `corrupt_prob` fault injection by flipping one byte; apply app-layer shaping only when `--emulate` is set). Count payload bytes sent per remote peer.

**Timeouts/faults (F7):**
- A request not answered within `request_timeout` is cancelled and re-requested elsewhere (`rerequests += 1`).
- Connection closed or errored -> free its in-flight pieces, emit `peer_lost`, try other known peers immediately, re-announce if connections < `min_connections`.
- Reconnect loop every `reconnect_interval` s while connections < `max_connections` and unknown peers exist.
- Heartbeat: re-announce every `announce_interval` (empty event). Graceful stop sends `stopped`. A hard-killed peer is removed by tracker timeout (this is the "kill a peer mid-transfer" demo).

**State machine:** `STARTING -> LEECHING -> SEEDING`. On the last verified chunk: record `completed_at`, announce `completed`, switch to SEEDING, keep serving until the process is stopped. `--role seed` starts directly in SEEDING with a full bitfield.

**Optional (P2):** super-seeding flag for the seed (serve each piece to a different peer first) to approach the textbook bound; tit-for-tat choking (CHOKE/UNCHOKE with 4 regular + 1 optimistic slot, re-evaluated every 10 s).

### 6.5 Client-server baseline (`baseline/`)
- Server: asyncio HTTP/1.1 on TCP 6881. `GET /file` streams the file with `Content-Length`, in 64 KiB writes. Supports many simultaneous clients. In `emulation` backend the same app-layer **upload token bucket** is shared across all client connections (the server has one 20 Mbps uplink).
- Client: opens one connection, downloads, then verifies the **per-chunk SHA-256** against the manifest (same integrity check as P2P) and the total size. Emits the same telemetry (progress bytes, completion time) so the dashboard can show it.
- Waits for the same `--start-at` barrier.

### 6.6 Distribution-time definition (use everywhere)
`t0 = start_at` (epoch chosen by the orchestrator, a few seconds after all processes are up). `completed_at` = moment the last chunk is verified (P2P) or the whole file is verified (CS). **Distribution time = max(completed_at over all leechers) - t0.** Per-peer download time and throughput (`file_bits / (completed_at - t0)`) are also recorded.

### 6.7 Telemetry (out-of-band; critical design rule)
Dashboard data must **not** travel over the emulated/measured network. Every process appends JSON Lines to `runs/<run_id>/telemetry/<node>.jsonl` on the shared local filesystem (Mininet hosts share the host filesystem). Flush every line. The dashboard collector tails these files.

Common fields: `t` (epoch float), `node` ("tracker", "seed", "l1".."l16"), `kind`.

| kind | When | Extra fields |
|---|---|---|
| `state` | every 500 ms per peer | `role`, `group`, `have_count`, `bitfield_hex`, `up_bytes`, `down_bytes`, `up_rate_bps`, `down_rate_bps`, `hash_fail`, `rerequests`, `conns`: list of `{peer, up_bytes, down_bytes, up_rate_bps, down_rate_bps}` |
| `msg` | every protocol frame sent/received | `dir` (tx/rx), `peer`, `mtype`, `index` (if any), `size` |
| `event` | notable moments | `name` in {`started`,`connected`,`handshake`,`completed`,`hash_fail`,`rerequest`,`peer_lost`,`reconnect`,`announce`,`stopped`,`killed`}, plus details |
| `tracker` | tracker, on change | `peers` snapshot, `expired` list |
| `final` | each peer at exit/completion | totals: `up_bytes`, `down_bytes`, `completed_at`, `hash_fail`, `rerequests`, per-remote-peer upload bytes |

The orchestrator also writes `runs/<run_id>/run.json` (config of the run) and, at the end, `summary.json`.

---

## 7. Network backends

### 7.1 Addressing plan (identical to the proposal)

| Subnet | CIDR | Devices | Address / port |
|---|---|---|---|
| A (server side) | 10.0.1.0/24 | Tracker | 10.0.1.10, TCP 5000 |
| A | | Seed / CS origin | 10.0.1.11, TCP 6881 |
| A | | R1 interface | 10.0.1.1 |
| B (group 1) | 10.0.2.0/24 | Leechers L1..L8 | 10.0.2.11-18, TCP 6881 |
| B | | R1 interface | 10.0.2.1 |
| Transit | 10.0.0.0/30 | R1 / R2 | 10.0.0.1 / 10.0.0.2 |
| C (group 2) | 10.0.3.0/24 | Leechers L9..L16 | 10.0.3.11-18, TCP 6881 |
| C | | R2 interface | 10.0.3.1 |

Mininet host names: `tracker`, `seed`, `l1`..`l16`, `r1`, `r2`; switches `s1` (A), `s2` (B), `s3` (C).
**Which leechers participate for N:** take N/2 from group B (`l1..l(N/2)`) and N/2 from group C (`l9..l(8+N/2)`). For N=2 -> `l1`, `l9`.

**Path note:** A<->B traffic crosses only R1. A<->C and B<->C traffic crosses the transit link (so netem impairments affect every B<->C pair and every seed<->C path, but not seed<->B). Show this path matrix on the dashboard topology page and mention it in the report.

### 7.2 Mininet backend (`backends/mininet_backend.py`, Linux + root)
- `LinuxRouter(Node)` class: `net.ipv4.ip_forward=1` on `config()`, disabled on `terminate()`.
- Build with the Mininet Python API: 3 switches, 2 routers, hosts with `defaultRoute` set to their router interface. Plain `Link` (do **not** use `TCLink bw=`; we apply tc ourselves).
- Static routes: `r1: 10.0.3.0/24 via 10.0.0.2`; `r2: 10.0.1.0/24 via 10.0.0.1` and `10.0.2.0/24 via 10.0.0.1`.
- Disable offloads on shaped interfaces (otherwise tbf misbehaves): `ethtool -K <if> tso off gso off gro off`.
- **Upload caps** (tc tbf on each host's egress interface): seed `rate 20mbit`, each leecher `rate 5mbit`, `burst 32kbit latency 400ms`.
- **Impairments** (tc netem on the transit interfaces `r1-ethX` and `r2-ethY`, egress both directions): `delay <rtt/2>ms loss <p>% limit 1000`. Loss is applied per direction (document that end-to-end round-trip loss is therefore roughly 2p).
- Methods: `build()`, `start_node(name, argv)` (uses `host.popen`), `kill_node(name)`, `apply_condition(rtt_ms, loss_pct)` (also callable live from the dashboard via `tc qdisc change`), `show_routes()` (returns `ip route` of r1/r2), `traceroute(src, dst)`, `calibrate()` (iperf3 seed->l1 should show ~20 Mbps, l1->l9 ~5 Mbps, RTT via ping equals the configured value), `start_capture()` / `stop_capture()`.
- The process running this backend needs root: on Arch, run `sudo -E .venv/bin/python -m swarm dashboard --backend mininet`. Files written in `runs/` and `results/` should be `chown`ed back to `$SUDO_UID` at the end of each run.
- Always clean up (`net.stop()`, `mn -c` fallback) in a `finally` block.

### 7.3 Emulation backend (`backends/emulation.py`, any OS)
Runs tracker, seed, and leechers as normal subprocesses on `127.0.0.1`:
- Tracker `127.0.0.1:5000`. Seed `127.0.0.1:6881`. Leechers `127.0.0.1:6882+i`. Baseline server `127.0.0.1:6881`.
- Each process gets `--group A|B|C` and `--emulate <json>` with: its own upload cap (Mbps) and the condition (`rtt_ms`, `loss_pct`).
- `peer/throttle.py` provides:
  - `TokenBucket(rate_bps)`: one per peer, shared by all its outgoing PIECE payloads (the node's single uplink).
  - `ShapedWriter`: wraps a connection's writer. For connections whose endpoints are on **different sides of the transit link** (see path note; groups A-C, B-C), it (a) delays every outgoing frame by `rtt/2` using an **order-preserving per-connection delay queue** (a task that sleeps until each frame's release time; do not `sleep` inline in the sender), and (b) when `loss_pct > 0`, caps that connection's rate to the **Mathis** throughput `1.22 * MSS / (RTT * sqrt(p))` with `MSS = 1460 B`. Each side applies `rtt/2`, so the request->response RTT equals the configured RTT.
- Document in the README (and show an `EMULATED` badge) that loss is modelled, not real packet loss, and that final report numbers come from the Mininet backend.

---

## 8. Orchestrator and experiments (`orchestrator/`)

**Single run (`runner.py`)** - same flow for both backends:
1. Create `runs/<run_id>/` (`run_id = <backend>_<mode>_n<N>_<cond>_r<rep>`), write `run.json`.
2. Ensure file + manifest exist (generate if missing).
3. Backend: build network (Mininet) or no-op (emulation); apply caps and the condition.
4. Start tracker (P2P mode), seed/server, N leechers/clients with `--start-at now+3s` (+ more for Mininet setup if needed).
5. Wait until every leecher writes its `final` record or `--timeout` (default `10 x` theoretical time) expires.
6. Stop all processes, stop captures, write `summary.json`, append a row to `results/runs.csv`.

**Controls available mid-run** (exposed to the dashboard): kill a peer (`kill_node`), change the condition (Mininet: live `tc`; emulation: send the new condition to peers via a small `runs/<id>/control.json` file they poll once per second), toggle `corrupt_prob`.

**`runs.csv` columns:** `run_id, backend, mode, n, cond, rtt_ms, loss_pct, rep, file_mb, dist_time_s, mean_peer_time_s, mean_peer_throughput_mbps, seed_up_bytes, total_up_bytes, seed_share, hash_fail, rerequests, killed_peers, started_at`.

**Matrix runner (`experiments.py`):** loops mode in {cs, p2p} x N x condition x rep. Resumable (skips `run_id`s already in `runs.csv`), reports progress to the dashboard, supports `--quick` (uses `quick_file_mb`) and `--conditions base,rtt100,loss2` subsets. Reference cost at full size with ideal times: client-server alone is ~600 s per condition per rep, so a full matrix takes hours; `--quick` exists for this reason.

**Theory (`common/theory.py`):** with `F` in Mbit, `u_s`, `u_i`:
- `d_cs(N) = N*F/u_s`
- `d_p2p(N) = max(F/u_s, N*F/(u_s + N*u_i))` (optionally also `F/d_min`)
- For F=400 Mbit, u_s=20, u_i=5 these must reproduce the proposal's table: CS 40/80/160/320 s; P2P 26.7/40.0/53.3/64.0 s for N=2/4/8/16.

---

## 9. Web dashboard specification (the "very presentable" part)

### 9.1 Architecture
- `dashboard/app.py` (Flask, `threaded=True`) serves static files, a REST API, a **Server-Sent Events** stream (`GET /api/stream`), and the control API. No websockets, no extra deps.
- `collector.py` runs a background thread: polls `runs/<active_run>/telemetry/*.jsonl` every 250 ms by byte offset, folds lines into an in-memory `RunState` (per-node latest `state`, rolling time series, recent `msg` ring buffer of 1000, event log). It pushes:
  - `snapshot` SSE message at 2 Hz (compact: per-node progress, rates, bitfield hex, edges with rates, aggregate series point, seed share),
  - `event` SSE messages immediately (completed, killed, hash_fail, peer_lost, ...),
  - `msg` SSE batches at 5 Hz (for the inspector).
- REST endpoints: `GET /api/runs`, `GET /api/runs/<id>` (summary), `GET /api/runs/<id>/telemetry` (for replay), `GET /api/results` (runs + summary + theory), `GET /api/topology` (static design + live routes/traceroute when Mininet), `GET /api/captures`, `GET /captures/<file>` (download), `GET /api/config`. Control: `POST /api/run/start`, `POST /api/run/stop`, `POST /api/run/kill-peer`, `POST /api/run/condition`, `POST /api/run/corrupt`, `POST /api/experiments/start|stop`.
- Frontend is a single-page app: `index.html` + ES modules, hash router (`#/live`, `#/chunks`, `#/topology`, `#/metrics`, `#/inspector`, `#/control`, `#/results`, `#/evidence`). A tiny reactive store in `main.js` updated by the SSE client; views subscribe to it.

### 9.2 Visual design
- Dark "network operations" theme (near-black navy background, soft glass cards with subtle borders and shadows, 8 px grid, 12 px radius). Accent colors: cyan (P2P), amber (client-server), violet (seed/tracker), green (complete), red (fault). Define all as CSS variables. Support a light theme toggle.
- Colorblind-safe palette for charts; every chart has a title, axis labels with units, and a legend.
- Persistent top bar: project title, backend badge (`MININET` green / `EMULATED` amber), run status pill (idle/running/finished), elapsed timer, left sidebar with icons+labels for each view.
- Smooth transitions (CSS 200 ms), animated counters, skeleton loaders, toasts for events ("L5 completed in 41.2 s", "L3 killed"), empty states with guidance. Responsive down to 1280 px wide; usable on a projector.
- **Demo mode** button (top bar): full-screen, hides sidebar and controls, shows large KPI tiles (elapsed, completed X/N, aggregate Mbps, seed share %) above the swarm graph.

### 9.3 Views

1. **Live Swarm (`#/live`, landing page).** D3 graph with clustered layout (cluster forces): left cluster = subnet A (tracker, seed), middle = group B, right = group C, drawn as three soft translucent hulls labelled with CIDRs. Nodes: seed = star, tracker = hexagon, leechers = circles. Each leecher shows a circular progress ring (fill = %), turns green with a pulse on completion, and grey-red with an X when killed. Edges between connected peers; animated particles flow from uploader to downloader, density and speed proportional to rate; edge thickness = rate. Click a node -> side drawer: role, group, IP:port, progress, up/down rates, bytes uploaded/downloaded, hash failures, neighbour list, mini chunk bitfield grid. Hover tooltips. Below the graph: a live **aggregate throughput** area chart and a **completion timeline** (step chart: number of completed peers vs time) with the theoretical bound drawn as a dashed vertical line.
2. **Chunk Map (`#/chunks`).** Canvas heatmap: rows = nodes, columns = chunks (200 for 50 MB), cell colored when held, newly acquired cells flash. Bottom strip: per-chunk **availability bar chart** (how many peers have each chunk) highlighting the rarest. A toggle switches between "who has what" and "who served what" (color by source peer of each chunk when available).
3. **Topology (`#/topology`).** SVG diagram of the routed network: subnets A/B/C as rounded rectangles, switches, R1 and R2 as diamonds, transit link in the middle with a **live utilization bar** (aggregate Mbps crossing it) and badges for current `RTT / loss`. Addressing table. Panels: **R1/R2 routing tables** and **traceroute** output (a "Run traceroute" button choosing src/dst; real in Mininet, "Mininet backend only" placeholder in emulation). Highlight the path of the selected src/dst pair, showing whether it crosses transit.
4. **Metrics (`#/metrics`).** Live charts: stacked-area **upload contribution over time** (seed vs. all leechers); **seed share %** gauge with its drop over time (the proposal's POC point); per-peer download-rate small multiples; hash failures and re-requests counters with a sparkline; completion CDF. A **P2P vs Client-server comparison** card overlays the last finished run of each mode (if both exist) on the same time axis.
5. **Protocol Inspector (`#/inspector`).** Live scrolling table of decoded frames: time, from -> to, type (colored chip), chunk index, size, direction; filters by type and by node; pause/resume; click a row to see the decoded fields and the raw header bytes in hex (`[len][type][payload...]`) next to the matching spec. Also lists tracker announces (HTTP query + JSON response). This view doubles as a screenshot source for the report when pcap is unavailable.
6. **Control (`#/control`).** Form: backend (disabled options when unavailable), mode (P2P / client-server / both sequentially), N (2/4/8/16 selector), condition preset or custom RTT and loss sliders, file size, quick toggle, `corrupt_prob` slider. Buttons: **Start**, **Stop**, **Kill random peer**, **Kill peer...**, **Apply condition now** (live), **Run POC demo** (preset: P2P N=8 50 MB; at ~30% progress auto-kill one peer; then client-server N=8 for comparison), **Run experiment matrix** (checkbox grid of N x condition, reps, quick) with a progress bar, ETA, and Cancel.
7. **Results (`#/results`).** Plotly charts from `/api/results`: (a) **distribution time vs N** with series P2P, client-server, theory-P2P, theory-CS, error bars = std, and a condition selector; (b) effect of RTT; (c) effect of loss; (d) seed share vs N; (e) mean per-peer throughput vs N; (f) hash failures / re-requests. Sortable runs table with CSV download and per-figure PNG download. Backend filter (default: Mininet only if any exists).
8. **Evidence (`#/evidence`).** Lists `.pcapng` files with size/date/description and download links, the Wireshark dissector download (`tools/p2pswarm.lua`), and a gallery for screenshots from `docs/screenshots/` with captions (so the demo shows the annotated evidence).
9. **Replay (stretch, P1).** On Results/Live pages: pick any finished run and replay its telemetry with a timeline scrubber and speed control (the collector serves stored JSONL and the same views render from it). Makes demos reliable without re-running.

### 9.4 Frontend implementation notes
- No inline `fetch` to external hosts. All assets from `/static`. Libraries come from `static/vendor`.
- Use `requestAnimationFrame` for graph particles; cap at 60 particles per edge-second; degrade gracefully with 17 nodes.
- Debounce DOM updates to the 2 Hz snapshot; draw the heatmap on `<canvas>`.
- Keep each view in its own module exporting `mount(container, store)` / `unmount()`.
- Display times in seconds relative to run `t0`.

---

## 10. Analysis and report artifacts (`orchestrator/analysis.py`)
- `python -m swarm report` reads `results/runs.csv`, writes `results/summary.csv` (mean, std over reps per backend/mode/N/condition) and matplotlib figures to `results/figures/` (PNG at 200 dpi + PDF):
  1. `fig_time_vs_n_<cond>.png`: P2P vs CS vs both theory curves, error bars.
  2. `fig_rtt_effect.png`: distribution time vs RTT for each N (P2P and CS).
  3. `fig_loss_effect.png`: same for loss.
  4. `fig_seed_share.png`: seed share vs N.
  5. `fig_throughput.png`: mean per-peer throughput vs N, with the bottleneck cap line.
  6. `fig_hash_faults.png`: hash failures and re-requests (from fault-injection runs).
  7. `fig_completion_timeline.png`: per-peer completion times for one P2P run.
- Figures use consistent colors with the dashboard (cyan P2P, amber CS).
- Also print a short text block comparing measured vs theory (ratio measured/theory) for each N, ready to paste in the report.

---

## 11. Packet-capture evidence (Mininet backend only)
- `python -m swarm mn capture-evidence` runs a short run (N=2, `--quick`, base condition) and records, with `dumpcap -i <iface> -f "<filter>" -s 200 -w <file>.pcapng`:
  1. `tracker_announce.pcapng`: on the tracker interface, `tcp port 5000` (HTTP announce + JSON reply).
  2. `peer_handshake_bitfield.pcapng`: on a leecher interface, `tcp port 6881`, first seconds.
  3. `request_piece.pcapng`: on the seed or transit interface, `tcp port 6881`, mid-transfer.
  4. `transit_link.pcapng`: on `r1`'s transit interface for the throughput-vs-bottleneck argument.
- Snaplen 200 keeps headers and the first payload bytes (length/type/index fields) and keeps files small.
- Provide `tools/p2pswarm.lua`: a Wireshark Lua dissector registered on TCP 6881 that decodes frame length, type name, chunk index, and handshake fields (with a note on "Decode As" if needed), so screenshots show message fields clearly.
- Files go to `results/captures/` and are listed on the Evidence page.
- The README lists the exact Wireshark display filters to reproduce each annotated screenshot.

---

## 12. CLI reference (`python -m swarm <command>`)

| Command | Purpose |
|---|---|
| `setup-vendor` | Download D3 + Plotly into `swarm/dashboard/static/vendor/` |
| `make-file --size-mb 50` | Generate test file + manifest |
| `tracker` | Run the Flask tracker standalone |
| `peer --role seed\|leecher --manifest M --tracker URL --port P --id ID --group B [--start-at T] [--emulate JSON] [--corrupt-prob X]` | Run one peer |
| `baseline-server` / `baseline-client` | Client-server mode processes |
| `dashboard [--backend emulation\|mininet] [--port 8080]` | Dashboard + control plane (opens browser) |
| `run --mode p2p\|cs --n 8 --cond base [--quick] [--backend ...]` | One headless run |
| `experiments [--quick] [--conditions ...] [--reps 3]` | Full matrix, resumable |
| `report` | Aggregate CSV + matplotlib figures |
| `mn topo-check` | Print R1/R2 routing tables and a cross-topology traceroute |
| `mn calibrate` | iperf3 and ping sanity check of caps and RTT |
| `mn capture-evidence` | Record the `.pcapng` evidence set |

All commands print actionable errors (missing root, missing Mininet, missing vendor files) instead of stack traces.

---

## 13. Phased plan (mapped to the 5-week proposal schedule)

Suggested owner follows the proposal's division of work; the dashboard is shared and should be mentioned in the report as an extension.

### Phase 0: Scaffolding (Week 1, day 1)
- [ ] Repo layout, `requirements.txt`, `config.toml` + `common/config.py`, CLI skeleton with all subcommands stubbed, `setup.sh`, `setup.ps1`, `setup-vendor`.
- **Run it:** `python -m swarm --help` works on Arch and Windows.

### Phase 1: Foundations (Week 1) - owner: Shamveel
- [ ] `common/manifest.py`, `make-file`, `common/telemetry.py`, `common/theory.py`.
- [ ] Tracker (F1) with expiry and `/api/swarm`.
- [ ] Mininet topology, static routes, `mn topo-check` (routing tables + traceroute), tc caps/netem scripts, `mn calibrate`.
- **Run it:** `make-file`, start tracker, `curl "http://127.0.0.1:5000/announce?..."` returns a peer list; `sudo ... mn topo-check` prints routes and traceroute crossing R1 -> R2.

### Phase 2: Wire protocol and uploader (Week 2) - owner: Lucky
- [ ] `common/protocol.py`, `peer/conn.py`, `peer/storage.py`, uploader (F3, F4), telemetry `msg`/`state`/`final`.
- [ ] Minimal leecher that downloads sequentially from the seed with hash verification.
- **Run it:** seed + one leecher on loopback complete a 10 MB transfer with verified hashes.

### Phase 3: Swarm engine, lifecycle, emulation backend (Week 3) - owners: Lucky (picker/downloader), Shamveel (lifecycle)
- [ ] `peer/picker.py` (random-first, rarest-first), pipelining, multi-connection (F5).
- [ ] Reconnect, re-announce, request timeout, `corrupt_prob`, seed/leecher transition (F7).
- [ ] `backends/procs.py`, `backends/emulation.py`, `peer/throttle.py`, `orchestrator/runner.py` (single run).
- **Run it:** `python -m swarm run --mode p2p --n 8 --cond base --quick --backend emulation` finishes on Windows and Arch, killing one peer mid-run does not stop the others.

### Phase 4: Dashboard (Weeks 3-4, start as soon as Phase 3 produces telemetry) - shared
- [ ] Flask app, collector, SSE stream, store, router, theme/CSS, top bar, sidebar.
- [ ] Live Swarm view, Chunk Map, Metrics, Control, Protocol Inspector.
- [ ] Topology view (static diagram + live utilization) and Results/Evidence views (can be completed in Phase 5/6 once data exists).
- **Run it:** `python -m swarm dashboard --backend emulation`, click "Run POC demo", watch the swarm complete live.

### Phase 5: Baseline, Mininet launch, experiments (Week 4) - owners: Shamveel (baseline, Mininet launch), Lucky (automation)
- [ ] Baseline server/client (F6) wired into the runner for both backends.
- [ ] `mininet_backend.py` launch/kill/live-condition/routes/traceroute; dashboard topology page uses live data.
- [ ] `experiments.py` resumable matrix, `runs.csv`, progress in dashboard.
- **Run it:** `sudo -E .venv/bin/python -m swarm experiments --quick --conditions base` populates `runs.csv` for both modes and all N.

### Phase 6: Results, evidence, polish (Week 5) - shared
- [ ] `analysis.py` figures and measured-vs-theory text, Results page.
- [ ] `capture-evidence`, `tools/p2pswarm.lua`, Evidence page.
- [ ] Replay, Demo mode, light theme, final visual polish, README (Arch, Windows, WSL2 notes, reproduction steps, known limitations), `docs/PROTOCOL.md`.
- [ ] Optional if time permits: tit-for-tat choking, super-seeding, download resume. (Trackerless DHT is out of scope.)
- **Run it:** full matrix at 50 MB on Mininet (3 reps), then `python -m swarm report`.

---

## 14. Demo checklist (manual; replaces automated tests)

A human runs these and ticks them off:

1. Fresh clone on **Windows**: `scripts\setup.ps1`, then `python -m swarm dashboard --backend emulation`; the browser opens; "Run POC demo" completes with no errors.
2. Fresh clone on **Arch**: `scripts/setup.sh`, same command as above works.
3. On Arch with root: `sudo -E .venv/bin/python -m swarm dashboard --backend mininet`; the Topology page shows real routing tables; `mn calibrate` shows ~20 / ~5 Mbps and the configured RTT.
4. P2P N=16 on the Mininet backend: all 16 leechers complete, all hashes verify, seed share drops over time on the Metrics page.
5. Killing a peer mid-transfer (button) does not break the others; the tracker expires it after ~45 s.
6. With `corrupt_prob > 0` the dashboard shows hash failures and re-requests rising while the transfer still completes.
7. Client-server run for the same N takes visibly longer and its time grows linearly with N.
8. Results page shows measured vs theory curves; `python -m swarm report` writes all figures.
9. `.pcapng` files for tracker announce, handshake/bitfield, request/piece open in Wireshark and decode with `p2pswarm.lua`.

---

## 15. Assumptions, decisions, and out of scope

- Manifest is shared via the filesystem; the tracker does not serve it.
- A single file per swarm; no multi-file torrents.
- Leechers keep seeding after completion until the orchestrator stops the run.
- Loss in Mininet is applied per direction on the transit link; in emulation it is modelled (Mathis) and clearly labeled.
- Telemetry is file-based on purpose so that monitoring never alters network measurements.
- Windows is supported natively for everything except Mininet, `tc`, and `dumpcap` features.
- **Out of scope:** automated tests (per instructions), NAT traversal, encryption, DHT, authentication on the dashboard (it is a local demo tool and binds to `127.0.0.1` by default).
