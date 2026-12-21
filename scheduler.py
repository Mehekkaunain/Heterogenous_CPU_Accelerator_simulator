"""Scheduling policies for heterogeneous CPU-Accelerator task allocation."""

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "simulator"

from typing import Dict, Literal, Sequence

from .engine import PolicyDecisionFn, SimulatorEngine
from .models import DeviceType, HardwareConfig, SimulationResult, Task
from .timing import TimingBreakdown

PolicyName = Literal["always_cpu", "always_accel", "cost_based", "greedy_eft"]

POLICIES: tuple[PolicyName, ...] = (
    "always_cpu",
    "always_accel",
    "cost_based",
    "greedy_eft",
)


def policy_always_cpu(
    task: Task,
    timing: TimingBreakdown,
    cpu_free_ms: float,
    accel_free_ms: float,
    link_free_ms: float,
) -> DeviceType:
    """Baseline policy: execute every task on the CPU."""
    return "CPU"


def policy_always_accel(
    task: Task,
    timing: TimingBreakdown,
    cpu_free_ms: float,
    accel_free_ms: float,
    link_free_ms: float,
) -> DeviceType:
    """Naive offload policy: offload every task to the accelerator."""
    return "ACCEL"


def policy_cost_based(
    task: Task,
    timing: TimingBreakdown,
    cpu_free_ms: float,
    accel_free_ms: float,
    link_free_ms: float,
) -> DeviceType:
    """Static break-even policy: offload iff standalone offload_ms < cpu_ms."""
    return "ACCEL" if timing.beneficial_to_offload else "CPU"


def policy_greedy_eft(
    task: Task,
    timing: TimingBreakdown,
    cpu_free_ms: float,
    accel_free_ms: float,
    link_free_ms: float,
) -> DeviceType:
    """Dynamic Earliest-Finish-Time (EFT) policy accounting for device queues."""
    _, cpu_finish = SimulatorEngine.preview_cpu_finish(task, timing, cpu_free_ms)
    _, accel_finish, *_ = SimulatorEngine.preview_accel_timeline(
        task, timing, accel_free_ms, link_free_ms
    )
    if task.parallel_fraction <= 0.0:
        # Still check EFT; if CPU is busy and accel happens to finish sooner? Usually
        # sequential tasks gain nothing on accel, so EFT naturally favors CPU unless CPU is deeply queued.
        return "ACCEL" if accel_finish < cpu_finish else "CPU"
    return "ACCEL" if accel_finish < cpu_finish else "CPU"


POLICY_REGISTRY: Dict[str, PolicyDecisionFn] = {
    "always_cpu": policy_always_cpu,
    "always_accel": policy_always_accel,
    "cost_based": policy_cost_based,
    "greedy_eft": policy_greedy_eft,
}


def run_policy(
    tasks: Sequence[Task],
    config: HardwareConfig,
    policy: PolicyName,
    baseline_cpu_makespan_ms: float | None = None,
) -> SimulationResult:
    """Run a single scheduling policy on a workload."""
    if policy not in POLICY_REGISTRY:
        raise ValueError(f"Unknown policy '{policy}'. Valid: {list(POLICY_REGISTRY)}")
    engine = SimulatorEngine(config)
    if baseline_cpu_makespan_ms is None and policy != "always_cpu":
        cpu_res = engine.run(tasks, "always_cpu", policy_always_cpu)
        baseline_cpu_makespan_ms = cpu_res.makespan_ms
    elif baseline_cpu_makespan_ms is None and policy == "always_cpu":
        res = engine.run(tasks, "always_cpu", policy_always_cpu)
        res.speedup_vs_cpu = 1.0
        return res

    return engine.run(
        tasks,
        policy,
        POLICY_REGISTRY[policy],
        baseline_cpu_makespan_ms=baseline_cpu_makespan_ms,
    )


def run_all_policies(
    tasks: Sequence[Task], config: HardwareConfig
) -> Dict[str, SimulationResult]:
    """Run all 4 scheduling policies on the same workload and hardware config."""
    engine = SimulatorEngine(config)
    cpu_result = engine.run(tasks, "always_cpu", policy_always_cpu)
    cpu_result.speedup_vs_cpu = 1.0
    baseline_ms = cpu_result.makespan_ms

    results: Dict[str, SimulationResult] = {"always_cpu": cpu_result}
    for policy in ("always_accel", "cost_based", "greedy_eft"):
        results[policy] = engine.run(
            tasks,
            policy,
            POLICY_REGISTRY[policy],
            baseline_cpu_makespan_ms=baseline_ms,
        )
    return results


if __name__ == "__main__":
    from pathlib import Path
    from .workload import generate_synthetic_workload, load_workload

    sample_path = Path(__file__).resolve().parent.parent / "workloads" / "tiny_hand_verified.csv"
    sample_tasks = (
        load_workload(sample_path)
        if sample_path.exists()
        else generate_synthetic_workload(6, "mixed", seed=42)
    )
    sample_cfg = HardwareConfig()
    summary = run_all_policies(sample_tasks, sample_cfg)
    print("Scheduler quick check (default hardware config):")
    for name, res in summary.items():
        print(
            f"  {name:14s} | makespan={res.makespan_ms:7.3f} ms | "
            f"speedup={res.speedup_vs_cpu or 1.0:5.2f}x | "
            f"CPU={res.tasks_on_cpu}, ACCEL={res.tasks_on_accel}"
        )
