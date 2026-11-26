"""Kurose-Ross theoretical distribution bounds and Mathis throughput model."""

from __future__ import annotations

import math


def d_cs(n: int, file_mbit: float, u_s_mbps: float) -> float:
    """Client-server distribution time bound in seconds: N * F / u_s."""
    return (n * file_mbit) / u_s_mbps


def d_p2p(
    n: int,
    file_mbit: float,
    u_s_mbps: float,
    u_i_mbps: float,
    d_min_mbps: float | None = None,
) -> float:
    """P2P distribution time bound in seconds."""
    bounds = [file_mbit / u_s_mbps, (n * file_mbit) / (u_s_mbps + n * u_i_mbps)]
    if d_min_mbps is not None and d_min_mbps > 0:
        bounds.append(file_mbit / d_min_mbps)
    return max(bounds)


def mathis_throughput_bps(rtt_ms: float, loss_pct: float, mss_bytes: int = 1460) -> float:
    """TCP Mathis throughput model in bits per second for emulated loss."""
    if loss_pct <= 0:
        return float("inf")
    rtt_s = max(rtt_ms, 1.0) / 1000.0
    p = loss_pct / 100.0
    bytes_per_sec = (1.22 * mss_bytes) / (rtt_s * math.sqrt(p))
    return bytes_per_sec * 8.0
