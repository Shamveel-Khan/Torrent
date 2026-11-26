"""Mininet network backend (Arch Linux + root only)."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any

from swarm.backends.base import Backend
from swarm.common.config import AppConfig


def check_mininet_prereqs() -> tuple[bool, str]:
    """Verify Linux, root privileges, and Mininet/tc/ethtool availability."""
    if not sys.platform.startswith("linux"):
        return False, "Mininet backend requires Linux (use --backend emulation on Windows/macOS)."
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        return False, "Mininet backend requires root. Run with: sudo -E .venv/bin/python -m swarm ..."
    try:
        import mininet.net  # noqa: F401
    except ImportError:
        return False, "Python 'mininet' package not found. On Arch: yay -S mininet (and use --system-site-packages venv)."
    for tool in ("tc", "ip", "ethtool", "iperf3"):
        if shutil.which(tool) is None:
            return False, f"Required system tool '{tool}' not found in PATH."
    return True, "ok"


def host_ip_for(name: str) -> str:
    """Return static IP address for a logical node name."""
    if name == "tracker":
        return "10.0.1.10"
    if name == "seed":
        return "10.0.1.11"
    if name.startswith("l"):
        idx = int(name[1:])
        if 1 <= idx <= 8:
            return f"10.0.2.{10 + idx}"
        if 9 <= idx <= 16:
            return f"10.0.3.{10 + (idx - 8)}"
    raise ValueError(f"Unknown Mininet host name: {name}")


def select_leechers(n: int) -> list[str]:
    """Select N/2 leechers from group B (l1..l8) and N/2 from group C (l9..l16)."""
    if n < 2 or n > 16 or n % 2 != 0:
        raise ValueError(f"N must be an even integer between 2 and 16 (got {n})")
    half = n // 2
    return [f"l{i}" for i in range(1, half + 1)] + [f"l{8 + i}" for i in range(1, half + 1)]


class MininetBackend(Backend):
    name = "mininet"

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.net = None
        self.hosts: dict[str, Any] = {}
        self.procs: dict[str, Any] = {}
        self.r1 = None
        self.r2 = None
        self.r1_transit_if: str = ""
        self.r2_transit_if: str = ""
        self._netem_applied = False
        self._capture_procs: list[Any] = []

    def build(self, n_leechers: int = 16, mode: str = "p2p") -> None:
        ok, msg = check_mininet_prereqs()
        if not ok:
            raise RuntimeError(msg)

        from mininet.link import Link
        from mininet.net import Mininet
        from mininet.node import LinuxBridge, Node, OVSSwitch

        class LinuxRouter(Node):
            def config(self, **params):
                super().config(**params)
                self.cmd("sysctl -w net.ipv4.ip_forward=1")

            def terminate(self):
                self.cmd("sysctl -w net.ipv4.ip_forward=0")
                super().terminate()

        switch_cls = OVSSwitch if self.cfg.mininet.switch == "ovs" else LinuxBridge
        self.net = Mininet(switch=switch_cls, link=Link, autoSetMacs=True, controller=None)

        s1 = self.net.addSwitch("s1", failMode="standalone")
        s2 = self.net.addSwitch("s2", failMode="standalone")
        s3 = self.net.addSwitch("s3", failMode="standalone")

        self.r1 = self.net.addHost("r1", cls=LinuxRouter, ip="10.0.1.1/24")
        self.r2 = self.net.addHost("r2", cls=LinuxRouter, ip="10.0.3.1/24")

        # Router links
        self.net.addLink(self.r1, s1, intfName1="r1-eth0", params1={"ip": "10.0.1.1/24"})
        self.net.addLink(self.r1, s2, intfName1="r1-eth1", params1={"ip": "10.0.2.1/24"})
        self.net.addLink(
            self.r1,
            self.r2,
            intfName1="r1-eth2",
            intfName2="r2-eth1",
            params1={"ip": "10.0.0.1/30"},
            params2={"ip": "10.0.0.2/30"},
        )
        self.net.addLink(self.r2, s3, intfName1="r2-eth0", params1={"ip": "10.0.3.1/24"})
        self.r1_transit_if = "r1-eth2"
        self.r2_transit_if = "r2-eth1"

        # Subnet A
        tracker = self.net.addHost("tracker", ip="10.0.1.10/24", defaultRoute="via 10.0.1.1")
        seed = self.net.addHost("seed", ip="10.0.1.11/24", defaultRoute="via 10.0.1.1")
        self.net.addLink(tracker, s1)
        self.net.addLink(seed, s1)
        self.hosts["tracker"] = tracker
        self.hosts["seed"] = seed

        # Subnets B & C
        for name in select_leechers(n_leechers):
            ip = host_ip_for(name)
            gw = "10.0.2.1" if ip.startswith("10.0.2.") else "10.0.3.1"
            sw = s2 if ip.startswith("10.0.2.") else s3
            h = self.net.addHost(name, ip=f"{ip}/24", defaultRoute=f"via {gw}")
            self.net.addLink(h, sw)
            self.hosts[name] = h

        self.net.start()

        # Static routes
        self.r1.cmd("ip route add 10.0.3.0/24 via 10.0.0.2")
        self.r2.cmd("ip route add 10.0.1.0/24 via 10.0.0.1")
        self.r2.cmd("ip route add 10.0.2.0/24 via 10.0.0.1")

        # Disable offloads and apply tc tbf upload caps on hosts
        for name, h in self.hosts.items():
            iface = h.defaultIntf().name
            h.cmd(f"ethtool -K {iface} tso off gso off gro off >/dev/null 2>&1 || true")
            if name == "seed":
                rate = f"{int(self.cfg.rates.seed_upload)}mbit"
                h.cmd(f"tc qdisc replace dev {iface} root tbf rate {rate} burst 32kbit latency 400ms")
            elif name.startswith("l"):
                rate = f"{int(self.cfg.rates.peer_upload)}mbit"
                h.cmd(f"tc qdisc replace dev {iface} root tbf rate {rate} burst 32kbit latency 400ms")

        self.r1.cmd(f"ethtool -K {self.r1_transit_if} tso off gso off gro off >/dev/null 2>&1 || true")
        self.r2.cmd(f"ethtool -K {self.r2_transit_if} tso off gso off gro off >/dev/null 2>&1 || true")

    def apply_condition(self, rtt_ms: float, loss_pct: float) -> None:
        if self.r1 is None or self.r2 is None:
            return
        half_delay = f"{rtt_ms / 2.0:.2f}ms"
        limit = self.cfg.mininet.transit_netem_limit
        op = "change" if self._netem_applied else "replace"
        loss_part = f"loss {loss_pct}%" if loss_pct > 0 else ""
        self.r1.cmd(f"tc qdisc {op} dev {self.r1_transit_if} root netem delay {half_delay} {loss_part} limit {limit}")
        self.r2.cmd(f"tc qdisc {op} dev {self.r2_transit_if} root netem delay {half_delay} {loss_part} limit {limit}")
        self._netem_applied = True

    def start_node(self, name: str, argv: list[str], log_path: Path | None = None) -> Any:
        h = self.hosts[name]
        stdout_f = log_path.open("w", encoding="utf-8") if log_path else subprocess.DEVNULL
        proc = h.popen(argv, stdout=stdout_f, stderr=subprocess.STDOUT)
        self.procs[name] = proc
        return proc

    def kill_node(self, name: str) -> bool:
        proc = self.procs.get(name)
        if proc is None:
            return False
        proc.kill()
        return True

    def wait_all(self, timeout_s: float) -> None:
        deadline = time.time() + timeout_s
        for name, proc in self.procs.items():
            if name.startswith("l"):
                rem = max(0.1, deadline - time.time())
                try:
                    proc.wait(timeout=rem)
                except subprocess.TimeoutExpired:
                    pass

    def show_routes(self) -> dict[str, str]:
        if self.r1 is None or self.r2 is None:
            return {}
        return {
            "r1": self.r1.cmd("ip route"),
            "r2": self.r2.cmd("ip route"),
        }

    def traceroute(self, src: str, dst: str) -> str:
        if src not in self.hosts or dst not in self.hosts:
            return f"Unknown host: {src} or {dst}"
        return self.hosts[src].cmd(f"traceroute -n -w 1 {host_ip_for(dst)}")

    def calibrate(self, rtt_ms: float = 20.0, loss_pct: float = 0.0) -> str:
        self.apply_condition(rtt_ms, loss_pct)
        lines: list[str] = []
        # Ping seed -> l1 (same side of transit) and seed -> l9 (across transit)
        lines.append("=== Ping seed -> l1 (Subnet A -> B, no transit) ===")
        lines.append(self.hosts["seed"].cmd("ping -c 4 -i 0.2 10.0.2.11"))
        lines.append("=== Ping seed -> l9 (Subnet A -> C, across transit) ===")
        lines.append(self.hosts["seed"].cmd("ping -c 4 -i 0.2 10.0.3.11"))

        # iperf3 seed -> l1 (~20 Mbps) and l1 -> l9 (~5 Mbps)
        self.hosts["l1"].cmd("iperf3 -s -D -1")
        self.hosts["l9"].cmd("iperf3 -s -D -1")
        time.sleep(0.5)
        lines.append("=== iperf3 seed -> l1 (target ~20 Mbps) ===")
        lines.append(self.hosts["seed"].cmd("iperf3 -c 10.0.2.11 -t 4"))
        lines.append("=== iperf3 l1 -> l9 (target ~5 Mbps) ===")
        lines.append(self.hosts["l1"].cmd("iperf3 -c 10.0.3.11 -t 4"))
        return "\n".join(lines)

    def start_capture(self, host_name: str, bpf_filter: str, out_file: Path) -> Any:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        h = self.r1 if host_name == "r1" else self.hosts[host_name]
        iface = self.r1_transit_if if host_name == "r1" else h.defaultIntf().name
        proc = h.popen(["dumpcap", "-i", iface, "-f", bpf_filter, "-s", "200", "-w", str(out_file)])
        self._capture_procs.append(proc)
        return proc

    def stop_capture(self) -> None:
        for proc in self._capture_procs:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self._capture_procs.clear()

    def teardown(self) -> None:
        self.stop_capture()
        for proc in self.procs.values():
            try:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self.procs.clear()
        if self.net is not None:
            try:
                self.net.stop()
            except Exception:
                subprocess.run(["mn", "-c"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.net = None


def restore_sudo_ownership(paths: list[Path]) -> None:
    """Chown files created under sudo back to SUDO_UID:SUDO_GID."""
    uid_str = os.environ.get("SUDO_UID")
    gid_str = os.environ.get("SUDO_GID")
    if not uid_str or not gid_str or not hasattr(os, "chown"):
        return
    uid, gid = int(uid_str), int(gid_str)
    for root in paths:
        if not root.exists():
            continue
        os.chown(root, uid, gid)
        if root.is_dir():
            for p in root.rglob("*"):
                try:
                    os.chown(p, uid, gid)
                except OSError:
                    pass
