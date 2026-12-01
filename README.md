# P2P Swarm — Reproduction Guide

**CS3001 Computer Networks, Project 1 (FAST-NUCES Karachi, Fall 2026)**
Team: Shamveel Khan (24K-0962), Lucky Kumar (24K-0932)

---

## Quick Start (Emulation Backend — Works on Arch Linux + Windows)

### Arch Linux / macOS

```bash
git clone <repo> && cd p2pswarm
bash scripts/setup.sh           # creates .venv, pip install, downloads D3+Plotly
.venv/bin/python -m swarm dashboard --backend emulation
# Browser opens at http://127.0.0.1:8080  → click "Run POC Demo"
```

### Windows (PowerShell)

```powershell
git clone https://github.com/Shamveel-Khan/Torrent.git
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.venv/bin/python -m swarm ui --port 8080

```

---

## Demo video link
* https://drive.google.com/file/d/1V93ULsg0ASQX9QV87mG-XB95MYMy-fqr/view?usp=sharing

## Technical report
* Torrent\docs\P2P_Swarm_Technical_Report.pdf


## Swarm Lab (Interactive P2P Control Panel)

Launch the real-time interactive swarm sandbox:

```bash
python -m swarm ui
# Or custom ports without opening browser automatically:
python -m swarm ui --port 8080 --no-browser
```

### Features:
- **Live SVG Topology Map:** Dynamic node positioning with animated ice-blue flow lines representing real in-flight chunk requests.
- **Per-Peer Control & File Chunk Grids:** Visual breakdown of complete files (`--seed` amber), active leeching (`--leech` coral), in-flight requests (`--ice`), and missing chunks.
- **Interactive Fault Injection:**
  - **Kill peer / Bring back:** Disconnect peers mid-transfer and observe neighbours detecting socket closure and requeuing chunks.
  - **Click a chunk to delete:** Delete any verified piece from a peer's disk storage to test dynamic re-requesting and healing.
  - **Noisy Peers & Corruption Slider:** Inject bit flips on chunk transfers (`--corrupt-prob`) to observe SHA-256 verification failures (`hash_fail`) and source blacklisting in real time.
  - **Network Delay Slider:** Dynamically throttle transfer rates and latency via `control.json`.
  - **Give full copy / Download:** Turn any peer into a seed or leecher for any manifest file (`data/*.manifest.json`).
- **Live Event Log & Tracker Inspector:** Chronological event stream displaying real tracker introduces, `HAVE` broadcasts, hash verification failures, and chunk availability bars.

---

## Mininet Backend (Arch Linux + Root Only)

### Prerequisites

```bash
sudo pacman -S --needed python python-pip iproute2 iperf3 traceroute ethtool wireshark-cli tcpdump openvswitch
yay -S mininet
sudo systemctl enable --now ovsdb-server ovs-vswitchd
```

> **Important:** Create the venv with `--system-site-packages` so the Mininet Python module is accessible.

```bash
python -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m swarm setup-vendor
```

### Launch

```bash
sudo -E .venv/bin/python -m swarm dashboard --backend mininet
```

---

## CLI Reference

| Command | Purpose |
|---------|---------|
| `python -m swarm setup-vendor` | Download D3 v7 + Plotly into `static/vendor/` (requires internet once) |
| `python -m swarm make-file --size-mb 50` | Generate deterministic 50 MB test file + manifest |
| `python -m swarm tracker` | Run the HTTP tracker on :5000 |
| `python -m swarm peer --role seed\|leecher ...` | Run one peer process |
| `python -m swarm baseline-server --file data/file_50mb.bin ...` | HTTP/1.1 CS origin server |
| `python -m swarm baseline-client --url http://... ...` | HTTP/1.1 CS client |
| `python -m swarm ui [--port 8080]` | Interactive Swarm Lab control panel (live peers, topology, fault injection) |
| `python -m swarm dashboard [--backend emulation\|mininet] [--port 8080]` | Live dashboard |
| `python -m swarm run --mode p2p\|cs --n 8 --cond base --quick --backend emulation` | Single headless run |
| `python -m swarm experiments [--quick] [--conditions base,rtt100] [--reps 3]` | Full resumable matrix |
| `python -m swarm report` | Aggregate CSV + 7 matplotlib figures in `results/figures/` |
| `sudo -E .venv/bin/python -m swarm mn topo-check` | Print R1/R2 routes + traceroute (Mininet) |
| `sudo -E .venv/bin/python -m swarm mn calibrate` | iperf3 + ping sanity check (Mininet) |
| `sudo -E .venv/bin/python -m swarm mn capture-evidence` | Record `.pcapng` traces (Mininet) |

---

## Network Topology (Mininet Backend)

```
Subnet A (10.0.1.0/24)      Subnet B (10.0.2.0/24)      Subnet C (10.0.3.0/24)
  Tracker: 10.0.1.10:5000                                   L9..L16: 10.0.3.11-18
  Seed:    10.0.1.11:6881     L1..L8: 10.0.2.11-18:6881
        |                           |                               |
       R1 (10.0.1.1 / 10.0.2.1) ---[Transit 10.0.0.0/30]--- R2 (10.0.3.1)
                                  tc netem: RTT / loss
```

**Path note:** A↔B traffic crosses only R1. A↔C and B↔C traffic crosses the R1→R2 transit link.

---

## Wireshark Evidence

```bash
# Load the Lua dissector
wireshark --lua-script tools/p2pswarm.lua results/captures/peer_handshake_bitfield.pcapng

# Display filters
p2pswarm.type == 0        # HANDSHAKE
p2pswarm.type == 3        # PIECE transfers
tcp.port == 5000          # Tracker announces
```

---

## Emulation Backend Note

The `emulation` backend runs all processes on `127.0.0.1`. Network impairments are **modelled** at the application layer:

- **RTT:** an order-preserving per-connection delay queue adds `rtt/2` per send direction for cross-transit pairs (A↔C, B↔C).
- **Loss:** modelled via the Mathis TCP throughput formula (`1.22 * MSS / (RTT * sqrt(p))`), not real packet loss.

All results dashboard views and CSV rows carry a `backend` badge (`MININET` or `EMULATED`). **Final graded results use the Mininet backend only.**

---

## Known Limitations

- Mininet requires Linux kernel + root; not available natively on Windows (use WSL2 with `sch_netem` and `sch_tbf` kernel modules).
- The dashboard binds to `127.0.0.1` only (local demo tool, no authentication).
- Trackerless DHT, NAT traversal, and encryption are out of scope.
- No automated tests per project specification (Section 0 of `IMPLEMENTATION_PLAN.md`).
