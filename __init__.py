"""
Heterogeneous CPU-Accelerator Architecture Simulator
====================================================
A modular discrete-event architecture simulator modelling task scheduling,
Amdahl-aware compute execution, and PCIe-style host-device data transfers.
"""

from .models import HardwareConfig, ScheduledTask, SimulationResult, Task
from .timing import (
    TimingBreakdown,
    compute_accel_time_ms,
    compute_arithmetic_intensity,
    compute_breakeven_operations,
    compute_cpu_time_ms,
    compute_timing_breakdown,
    compute_transfer_time_ms,
)
from .engine import SimulatorEngine
from .scheduler import POLICIES, PolicyName, run_all_policies
from .workload import generate_synthetic_workload, load_workload, save_workload

__all__ = [
    "HardwareConfig",
    "POLICIES",
    "PolicyName",
    "ScheduledTask",
    "SimulationResult",
    "SimulatorEngine",
    "Task",
    "TimingBreakdown",
    "compute_accel_time_ms",
    "compute_arithmetic_intensity",
    "compute_breakeven_operations",
    "compute_cpu_time_ms",
    "compute_timing_breakdown",
    "compute_transfer_time_ms",
    "generate_synthetic_workload",
    "load_workload",
    "run_all_policies",
    "save_workload",
]
