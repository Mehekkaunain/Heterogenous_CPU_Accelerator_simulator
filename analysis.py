"""Sensitivity analysis, break-even sweeping, and comparative reporting helpers."""

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "simulator"

from dataclasses import replace
from typing import Dict, List, Sequence

import pandas as pd

from .models import HardwareConfig, SimulationResult, Task
from .scheduler import run_all_policies


def results_to_dataframe(results: Dict[str, SimulationResult]) -> pd.DataFrame:
    """Convert a dictionary of policy SimulationResults into a clean DataFrame."""
    rows = [res.to_summary_dict() for res in results.values()]
    return pd.DataFrame(rows)


def sweep_bandwidth(
    tasks: Sequence[Task],
    base_config: HardwareConfig,
    bandwidths_gbps: Sequence[float],
) -> pd.DataFrame:
    """Run all policies across a range of interconnect bandwidth values."""
    records: List[Dict[str, object]] = []
    for bw in bandwidths_gbps:
        cfg = replace(base_config, bandwidth_gbps=float(bw))
        res_map = run_all_policies(tasks, cfg)
        for policy_name, res in res_map.items():
            row = res.to_summary_dict()
            row["bandwidth_gbps"] = float(bw)
            records.append(row)
    return pd.DataFrame(records)


def sweep_accel_speed(
    tasks: Sequence[Task],
    base_config: HardwareConfig,
    accel_speeds_gflops: Sequence[float],
) -> pd.DataFrame:
    """Run all policies across a range of accelerator compute speeds."""
    records: List[Dict[str, object]] = []
    for speed in accel_speeds_gflops:
        cfg = replace(base_config, accel_speed_gflops=float(speed))
        res_map = run_all_policies(tasks, cfg)
        for policy_name, res in res_map.items():
            row = res.to_summary_dict()
            row["accel_speed_gflops"] = float(speed)
            records.append(row)
    return pd.DataFrame(records)


def find_workload_breakeven_bandwidth(
    tasks: Sequence[Task],
    base_config: HardwareConfig,
    low_gbps: float = 0.25,
    high_gbps: float = 100.0,
    steps: int = 40,
) -> float | None:
    """Binary-search the minimum bandwidth where always_accel beats always_cpu."""
    def accel_beats_cpu(bw: float) -> bool:
        cfg = replace(base_config, bandwidth_gbps=bw)
        res = run_all_policies(tasks, cfg)
        return res["always_accel"].makespan_ms < res["always_cpu"].makespan_ms

    if not accel_beats_cpu(high_gbps):
        return None
    if accel_beats_cpu(low_gbps):
        return low_gbps

    lo, hi = low_gbps, high_gbps
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        if accel_beats_cpu(mid):
            hi = mid
        else:
            lo = mid
    return round(hi, 4)
