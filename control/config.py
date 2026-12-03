"""Settings from .env. No hardcoded hosts anywhere else."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class WorkerConfig:
    id: str
    base_url: str
    kv_capacity_tokens: int


@dataclass(frozen=True)
class Settings:
    workers: tuple[WorkerConfig, ...]
    model: str
    placement_policy: str
    overflow_base_url: str | None
    overflow_model: str | None


def load() -> Settings:
    host = os.environ.get("ENGINE_HOST", "127.0.0.1")
    kv = int(os.environ.get("KV_CAPACITY_TOKENS", "0"))
    ports = [p.strip() for p in os.environ.get("WORKER_PORTS", "8001,8002").split(",") if p.strip()]
    return Settings(
        workers=tuple(
            WorkerConfig(id=f"worker-{i}", base_url=f"http://{host}:{p}", kv_capacity_tokens=kv)
            for i, p in enumerate(ports)
        ),
        model=os.environ.get("MODEL", "Qwen/Qwen2.5-7B-Instruct"),
        placement_policy=os.environ.get("PLACEMENT_POLICY", "prefix_then_load"),
        overflow_base_url=os.environ.get("OVERFLOW_BASE_URL") or None,
        overflow_model=os.environ.get("OVERFLOW_MODEL") or None,
    )
