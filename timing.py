"""Analytical timing equations for CPU, Accelerator, and Interconnect transfers."""

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "simulator"

from dataclasses import dataclass

from .models import HardwareConfig, Task


@dataclass(frozen=True)
class TimingBreakdown:
    """Detailed standalone timing breakdown for a task on a given hardware config."""

    cpu_ms: float
    h2d_ms: float
    launch_ms: float
    accel_compute_ms: float
    d2h_ms: float
    total_offload_ms: float
    beneficial_to_offload: bool
    arithmetic_intensity_gflop_per_mb: float


def compute_cpu_time_ms(task: Task, config: HardwareConfig) -> float:
    """Compute CPU execution time in milliseconds: (operations / cpu_speed) * 1000."""
    if task.operations_gflop == 0.0:
        return 0.0
    return (task.operations_gflop / config.cpu_speed_gflops) * 1000.0


def compute_accel_time_ms(task: Task, config: HardwareConfig) -> float:
    """Compute accelerator kernel compute time in milliseconds (excluding transfer/launch).

    When config.use_amdahl is True, applies Amdahl's Law split:
        T_accel = ((1 - p) * ops / cpu_speed + p * ops / accel_speed) * 1000
    where p = task.parallel_fraction. When p = 1.0, reduces to (ops / accel_speed) * 1000.
    """
    if task.operations_gflop == 0.0:
        return 0.0
    if not config.use_amdahl:
        return (task.operations_gflop / config.accel_speed_gflops) * 1000.0

    p = task.parallel_fraction
    seq_ms = ((1.0 - p) * task.operations_gflop / config.cpu_speed_gflops) * 1000.0
    par_ms = (p * task.operations_gflop / config.accel_speed_gflops) * 1000.0
    return seq_ms + par_ms


def compute_transfer_time_ms(data_mb: float, config: HardwareConfig) -> float:
    """Compute interconnect transfer time in milliseconds: latency + data_mb / bandwidth_gbps.

    Returns 0.0 when data_mb == 0.0 (no transfer initiated).
    Note: data_mb / bandwidth_gbps is directly in ms because 1 GB/s = 1000 MB/s = 1 MB/ms.
    """
    if data_mb <= 0.0:
        return 0.0
    return config.link_latency_ms + (data_mb / config.bandwidth_gbps)


def compute_arithmetic_intensity(task: Task) -> float:
    """Compute compute-to-communication ratio in GFLOP / MB."""
    if task.total_data_mb <= 0.0:
        return float("inf") if task.operations_gflop > 0 else 0.0
    return task.operations_gflop / task.total_data_mb


def compute_timing_breakdown(task: Task, config: HardwareConfig) -> TimingBreakdown:
    """Compute full standalone CPU vs Offload timing breakdown for a task."""
    cpu_ms = compute_cpu_time_ms(task, config)
    h2d_ms = compute_transfer_time_ms(task.data_in_mb, config)
    d2h_ms = compute_transfer_time_ms(task.data_out_mb, config)
    launch_ms = config.launch_overhead_ms if task.operations_gflop > 0 else 0.0
    accel_compute_ms = compute_accel_time_ms(task, config)
    total_offload_ms = h2d_ms + launch_ms + accel_compute_ms + d2h_ms
    beneficial = total_offload_ms < cpu_ms and task.parallel_fraction > 0.0

    return TimingBreakdown(
        cpu_ms=cpu_ms,
        h2d_ms=h2d_ms,
        launch_ms=launch_ms,
        accel_compute_ms=accel_compute_ms,
        d2h_ms=d2h_ms,
        total_offload_ms=total_offload_ms,
        beneficial_to_offload=beneficial,
        arithmetic_intensity_gflop_per_mb=compute_arithmetic_intensity(task),
    )


def compute_breakeven_operations(
    data_in_mb: float,
    data_out_mb: float,
    config: HardwareConfig,
    parallel_fraction: float = 1.0,
) -> float:
    """Analytically compute minimum GFLOPs where standalone offload beats CPU execution.

    Returns float('inf') if offloading can never beat CPU (e.g., accel <= cpu or p == 0).
    """
    if parallel_fraction <= 0.0 or config.accel_speed_gflops <= config.cpu_speed_gflops:
        return float("inf")

    # Effective speed gain per GFLOP in ms/GFLOP
    # cpu_ms_per_gflop - accel_ms_per_gflop = p * (1000/cpu_speed - 1000/accel_speed)
    p = parallel_fraction if config.use_amdahl else 1.0
    gain_ms_per_gflop = p * (
        1000.0 / config.cpu_speed_gflops - 1000.0 / config.accel_speed_gflops
    )
    if gain_ms_per_gflop <= 0.0:
        return float("inf")

    fixed_overhead_ms = (
        compute_transfer_time_ms(data_in_mb, config)
        + compute_transfer_time_ms(data_out_mb, config)
        + config.launch_overhead_ms
    )
    return fixed_overhead_ms / gain_ms_per_gflop
