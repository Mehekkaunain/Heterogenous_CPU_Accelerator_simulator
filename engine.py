"""Discrete-event timeline simulation engine for CPU, Accelerator, and Interconnect."""

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "simulator"

from typing import Callable, List, Sequence, Tuple

from .models import DeviceType, HardwareConfig, ScheduledTask, SimulationResult, Task
from .timing import TimingBreakdown, compute_timing_breakdown


PolicyDecisionFn = Callable[
    [Task, TimingBreakdown, float, float, float], DeviceType
]


class SimulatorEngine:
    """Simulates heterogeneous execution across CPU, Accelerator, and PCIe Interconnect."""

    def __init__(self, config: HardwareConfig) -> None:
        self.config = config

    @staticmethod
    def preview_cpu_finish(
        task: Task, timing: TimingBreakdown, cpu_free_ms: float
    ) -> Tuple[float, float]:
        """Return (start_ms, finish_ms) if task executes on CPU."""
        start_ms = max(task.arrival_ms, cpu_free_ms)
        finish_ms = start_ms + timing.cpu_ms
        return start_ms, finish_ms

    @staticmethod
    def preview_accel_timeline(
        task: Task,
        timing: TimingBreakdown,
        accel_free_ms: float,
        link_free_ms: float,
    ) -> Tuple[float, float, float, float, float, float, float, float]:
        """Return (start_ms, finish_ms, h2d_start, h2d_end, exec_start, exec_end, d2h_start, d2h_end)."""
        if timing.h2d_ms > 0.0:
            h2d_start = max(task.arrival_ms, link_free_ms)
            h2d_end = h2d_start + timing.h2d_ms
            link_after_h2d = h2d_end
        else:
            h2d_start = task.arrival_ms
            h2d_end = task.arrival_ms
            link_after_h2d = link_free_ms

        exec_start = max(h2d_end, accel_free_ms)
        exec_end = exec_start + timing.launch_ms + timing.accel_compute_ms

        if timing.d2h_ms > 0.0:
            d2h_start = max(exec_end, link_after_h2d)
            d2h_end = d2h_start + timing.d2h_ms
        else:
            d2h_start = exec_end
            d2h_end = exec_end

        start_ms = h2d_start if timing.h2d_ms > 0.0 else exec_start
        finish_ms = d2h_end
        return (
            start_ms,
            finish_ms,
            h2d_start,
            h2d_end,
            exec_start,
            exec_end,
            d2h_start,
            d2h_end,
        )

    def run(
        self,
        tasks: Sequence[Task],
        policy_name: str,
        decision_fn: PolicyDecisionFn,
        baseline_cpu_makespan_ms: float | None = None,
    ) -> SimulationResult:
        """Execute a workload under a given scheduling decision function."""
        ordered_tasks = sorted(
            enumerate(tasks), key=lambda item: (item[1].arrival_ms, item[0])
        )

        cpu_free_ms = 0.0
        accel_free_ms = 0.0
        link_free_ms = 0.0

        schedule: List[ScheduledTask] = []
        cpu_busy_ms = 0.0
        accel_busy_ms = 0.0
        link_busy_ms = 0.0
        total_transfer_ms = 0.0
        total_launch_ms = 0.0
        total_cpu_compute_ms = 0.0
        total_accel_compute_ms = 0.0
        tasks_on_cpu = 0
        tasks_on_accel = 0

        for _, task in ordered_tasks:
            timing = compute_timing_breakdown(task, self.config)
            device = decision_fn(task, timing, cpu_free_ms, accel_free_ms, link_free_ms)

            if device == "CPU":
                start_ms, finish_ms = self.preview_cpu_finish(task, timing, cpu_free_ms)
                cpu_free_ms = finish_ms
                cpu_busy_ms += timing.cpu_ms
                total_cpu_compute_ms += timing.cpu_ms
                tasks_on_cpu += 1

                schedule.append(
                    ScheduledTask(
                        task=task,
                        device="CPU",
                        start_ms=start_ms,
                        finish_ms=finish_ms,
                        compute_ms=timing.cpu_ms,
                        exec_start_ms=start_ms,
                        exec_end_ms=finish_ms,
                        standalone_cpu_ms=timing.cpu_ms,
                        standalone_offload_ms=timing.total_offload_ms,
                    )
                )
            else:
                (
                    start_ms,
                    finish_ms,
                    h2d_start,
                    h2d_end,
                    exec_start,
                    exec_end,
                    d2h_start,
                    d2h_end,
                ) = self.preview_accel_timeline(task, timing, accel_free_ms, link_free_ms)

                accel_free_ms = exec_end
                if timing.d2h_ms > 0.0:
                    link_free_ms = d2h_end
                elif timing.h2d_ms > 0.0:
                    link_free_ms = h2d_end

                accel_work_ms = timing.launch_ms + timing.accel_compute_ms
                accel_busy_ms += accel_work_ms
                link_busy_ms += timing.h2d_ms + timing.d2h_ms
                total_transfer_ms += timing.h2d_ms + timing.d2h_ms
                total_launch_ms += timing.launch_ms
                total_accel_compute_ms += timing.accel_compute_ms
                tasks_on_accel += 1

                schedule.append(
                    ScheduledTask(
                        task=task,
                        device="ACCEL",
                        start_ms=start_ms,
                        finish_ms=finish_ms,
                        compute_ms=timing.accel_compute_ms,
                        h2d_start_ms=h2d_start,
                        h2d_end_ms=h2d_end,
                        exec_start_ms=exec_start,
                        exec_end_ms=exec_end,
                        d2h_start_ms=d2h_start,
                        d2h_end_ms=d2h_end,
                        h2d_ms=timing.h2d_ms,
                        d2h_ms=timing.d2h_ms,
                        launch_ms=timing.launch_ms,
                        standalone_cpu_ms=timing.cpu_ms,
                        standalone_offload_ms=timing.total_offload_ms,
                    )
                )

        makespan_ms = max((item.finish_ms for item in schedule), default=0.0)
        speedup: float | None = None
        if baseline_cpu_makespan_ms is not None and makespan_ms > 0.0:
            speedup = baseline_cpu_makespan_ms / makespan_ms
        elif baseline_cpu_makespan_ms == 0.0 and makespan_ms == 0.0:
            speedup = 1.0

        return SimulationResult(
            policy=policy_name,
            config=self.config,
            schedule=schedule,
            makespan_ms=makespan_ms,
            cpu_busy_ms=cpu_busy_ms,
            accel_busy_ms=accel_busy_ms,
            link_busy_ms=link_busy_ms,
            total_transfer_ms=total_transfer_ms,
            total_launch_ms=total_launch_ms,
            total_cpu_compute_ms=total_cpu_compute_ms,
            total_accel_compute_ms=total_accel_compute_ms,
            tasks_on_cpu=tasks_on_cpu,
            tasks_on_accel=tasks_on_accel,
            speedup_vs_cpu=speedup,
        )
