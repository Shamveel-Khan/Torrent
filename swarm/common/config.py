"""Configuration loader for config.toml using stdlib tomllib."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import tomllib


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config.toml"


@dataclass(slots=True)
class FileConfig:
    chunk_size: int = 262144
    default_size_mb: int = 50
    seed_value: int = 1


@dataclass(slots=True)
class TrackerConfig:
    host: str = "0.0.0.0"
    port: int = 5000
    announce_interval: int = 15
    peer_timeout: int = 45
    max_peers_returned: int = 30


@dataclass(slots=True)
class PeerConfig:
    listen_port: int = 6881
    max_connections: int = 8
    min_connections: int = 4
    pipeline_depth: int = 5
    request_timeout: int = 10
    random_first_count: int = 4
    reconnect_interval: int = 5
    corrupt_prob: float = 0.0


@dataclass(slots=True)
class RatesConfig:
    seed_upload: float = 20.0
    peer_upload: float = 5.0


@dataclass(slots=True)
class ConditionConfig:
    name: str
    rtt_ms: float
    loss_pct: float


@dataclass(slots=True)
class ExperimentConfig:
    n_values: list[int] = field(default_factory=lambda: [2, 4, 8, 16])
    reps: int = 3
    conditions: list[ConditionConfig] = field(default_factory=list)
    quick_file_mb: int = 10


@dataclass(slots=True)
class MininetConfig:
    switch: str = "ovs"
    transit_netem_limit: int = 1000


@dataclass(slots=True)
class AppConfig:
    file: FileConfig
    tracker: TrackerConfig
    peer: PeerConfig
    rates: RatesConfig
    experiment: ExperimentConfig
    mininet: MininetConfig


def load_config(path: Path | None = None) -> AppConfig:
    """Load config.toml from the given path or repository root."""
    cfg_path = path or DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {cfg_path}")
    with cfg_path.open("rb") as f:
        raw = tomllib.load(f)

    file_cfg = FileConfig(**raw.get("file", {}))
    tracker_cfg = TrackerConfig(**raw.get("tracker", {}))
    peer_cfg = PeerConfig(**raw.get("peer", {}))
    rates_cfg = RatesConfig(**raw.get("rates", {}))

    exp_raw = dict(raw.get("experiment", {}))
    conds = [ConditionConfig(**c) for c in exp_raw.pop("conditions", [])]
    exp_cfg = ExperimentConfig(**exp_raw, conditions=conds)

    mn_cfg = MininetConfig(**raw.get("mininet", {}))
    return AppConfig(
        file=file_cfg,
        tracker=tracker_cfg,
        peer=peer_cfg,
        rates=rates_cfg,
        experiment=exp_cfg,
        mininet=mn_cfg,
    )
