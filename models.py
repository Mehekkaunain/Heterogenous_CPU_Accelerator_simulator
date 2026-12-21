"""Core data models for tasks, hardware configuration, and simulation results."""

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

DeviceType = Literal["CPU", "ACCEL"]


@dataclass(frozen=True)
class Task:
    """Represents a computational task in a heterogeneous workload.

    Attributes:
        task_id: Unique task identifier (e.g., "T1").
        operations_gflop: Total computational work in GFLOPs.
        data_in_mb: Host-to-device (H2D) input data size in MB.
        data_out_mb: Device-to-host (D2H) output data size in MB.
        parallel_fraction: Fraction of work that can be parallelized [0.0, 1.0].
        arrival_ms: Arrival timestamp of the task in milliseconds.
        name: Optional descriptive task name.
    """

    task_id: str
    operations_gflop: float
    data_in_mb: float
    data_out_mb: float
    parallel_fraction: float = 1.0
    arrival_ms: float = 0.0
    name: str = ""

    def __post_init__(self) -> None:
        if self.operations_gflop < 0:
            raise ValueError(f"Task {self.task_id}: operations_gflop must be >= 0")
        if self.data_in_mb < 0 or self.data_out_mb < 0:
            raise ValueError(f"Task {self.task_id}: data sizes must be >= 0")
        if not 0.0 <= self.parallel_fraction <= 1.0:
            raise ValueError(
                f"Task {self.task_id}: parallel_fraction must be in [0.0, 1.0]"
            )
        if self.arrival_ms < 0:
            raise ValueError(f"Task {self.task_id}: arrival_ms must be >= 0")

    @property
    def total_data_mb(self) -> float:
        """Total bidirectional data movement in MB."""
        return self.data_in_mb + self.data_out_mb


@dataclass(frozen=True)
class HardwareConfig:
    """Configurable hardware parameters for the CPU, accelerator, and interconnect.

    Unit consistency:
        - Speeds in GFLOP/s, operations in GFLOP -> time in ms via * 1000.
        - Data in MB, bandwidth in GB/s (1 GB/s = 1000 MB/s) -> data_mb / bandwidth_gbps = ms.
    """

    cpu_speed_gflops: float = 50.0
    accel_speed_gflops: float = 500.0
    bandwidth_gbps: float = 10.0
    link_latency_ms: float = 0.05
    launch_overhead_ms: float = 0.05
    use_amdahl: bool = True

    def __post_init__(self) -> None:
        if self.cpu_speed_gflops <= 0 or self.accel_speed_gflops <= 0:
            raise ValueError("Compute speeds must be > 0")
        if self.bandwidth_gbps <= 0:
            raise ValueError("bandwidth_gbps must be > 0")
        if self.link_latency_ms < 0 or self.launch_overhead_ms < 0:
            raise ValueError("Latencies and overheads must be >= 0")


@dataclass
class ScheduledTask:
    """Execution trace record for a single scheduled task."""

    task: Task
    device: DeviceType
    start_ms: float
    finish_ms: float
    compute_ms: float
    h2d_start_ms: float = 0.0
    h2d_end_ms: float = 0.0
    exec_start_ms: float = 0.0
    exec_end_ms: float = 0.0
    d2h_start_ms: float = 0.0
    d2h_end_ms: float = 0.0
    h2d_ms: float = 0.0
    d2h_ms: float = 0.0
    launch_ms: float = 0.0
    standalone_cpu_ms: float = 0.0
    standalone_offload_ms: float = 0.0

    @property
    def total_transfer_ms(self) -> float:
        return self.h2d_ms + self.d2h_ms

    @property
    def total_duration_ms(self) -> float:
        return self.finish_ms - self.start_ms


@dataclass
class SimulationResult:
    """Aggregated simulation trace and performance metrics for a policy run."""

    policy: str
    config: HardwareConfig
    schedule: List[ScheduledTask] = field(default_factory=list)
    makespan_ms: float = 0.0
    cpu_busy_ms: float = 0.0
    accel_busy_ms: float = 0.0
    link_busy_ms: float = 0.0
    total_transfer_ms: float = 0.0
    total_launch_ms: float = 0.0
    total_cpu_compute_ms: float = 0.0
    total_accel_compute_ms: float = 0.0
    tasks_on_cpu: int = 0
    tasks_on_accel: int = 0
    speedup_vs_cpu: Optional[float] = None

    @property
    def cpu_utilization_pct(self) -> float:
        return (self.cpu_busy_ms / self.makespan_ms * 100.0) if self.makespan_ms > 0 else 0.0

    @property
    def accel_utilization_pct(self) -> float:
        return (self.accel_busy_ms / self.makespan_ms * 100.0) if self.makespan_ms > 0 else 0.0

    @property
    def link_utilization_pct(self) -> float:
        return (self.link_busy_ms / self.makespan_ms * 100.0) if self.makespan_ms > 0 else 0.0

    @property
    def transfer_share_of_offload_pct(self) -> float:
        offload_work = self.total_transfer_ms + self.total_launch_ms + self.total_accel_compute_ms
        return (self.total_transfer_ms / offload_work * 100.0) if offload_work > 0 else 0.0

    def to_summary_dict(self) -> Dict[str, object]:
        """Return a flat dictionary of summary KPIs for reporting and tables."""
        return {
            "policy": self.policy,
            "makespan_ms": round(self.makespan_ms, 4),
            "speedup_vs_cpu": round(self.speedup_vs_cpu, 4) if self.speedup_vs_cpu is not None else None,
            "tasks_on_cpu": self.tasks_on_cpu,
            "tasks_on_accel": self.tasks_on_accel,
            "cpu_busy_ms": round(self.cpu_busy_ms, 4),
            "accel_busy_ms": round(self.accel_busy_ms, 4),
            "total_transfer_ms": round(self.total_transfer_ms, 4),
            "total_launch_ms": round(self.total_launch_ms, 4),
            "cpu_utilization_pct": round(self.cpu_utilization_pct, 2),
            "accel_utilization_pct": round(self.accel_utilization_pct, 2),
            "link_utilization_pct": round(self.link_utilization_pct, 2),
            "transfer_share_of_offload_pct": round(self.transfer_share_of_offload_pct, 2),
        }
