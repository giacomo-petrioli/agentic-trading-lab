from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def project_root() -> Path:
    override = os.environ.get("ATL_BASE_DIR")
    if override:
        return Path(override).resolve()
    return Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class ProjectPaths:
    root: Path
    data_cache: Path
    data_raw: Path
    data_processed: Path
    experiment_manifests: Path
    experiment_runs: Path
    reports: Path


def get_paths() -> ProjectPaths:
    root = project_root()
    return ProjectPaths(
        root=root,
        data_cache=root / "data" / "cache",
        data_raw=root / "data" / "raw",
        data_processed=root / "data" / "processed",
        experiment_manifests=root / "experiments" / "manifests",
        experiment_runs=root / "experiments" / "runs",
        reports=root / "reports",
    )


def ensure_project_dirs() -> ProjectPaths:
    paths = get_paths()
    for path in (
        paths.data_cache,
        paths.data_raw,
        paths.data_processed,
        paths.experiment_manifests,
        paths.experiment_runs,
        paths.reports,
    ):
        path.mkdir(parents=True, exist_ok=True)
    return paths
