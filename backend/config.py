"""Environment-backed application settings with safe local defaults."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    environment: str = "local"
    adapter_mode: str = "local"


def get_settings() -> Settings:
    """Load settings; Phase 1 deliberately supports local adapters only."""
    mode = os.getenv("EVENT_MESH_ADAPTER_MODE", "local").strip().lower()
    if mode != "local":
        raise ValueError("Phase 1 supports EVENT_MESH_ADAPTER_MODE=local only")
    return Settings(
        environment=os.getenv("EVENT_MESH_ENVIRONMENT", "local"),
        adapter_mode=mode,
    )
