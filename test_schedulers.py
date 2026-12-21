"""Hand-verified scheduler tests across all 4 policies and edge-case workloads."""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from simulator.models import HardwareConfig
from simulator.scheduler import run_all_policies
from simulator.workload import load_workload

WORKLOAD_DIR = Path(__file__).resolve().parent.parent / "workloads"


class TestSchedulers(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = HardwareConfig(
            cpu_speed_gflops=50.0,
            accel_speed_gflops=500.0,
            bandwidth_gbps=10.0,
            link_latency_ms=0.05,
            launch_overhead_ms=0.05,
            use_amdahl=True,
        )

    def test_tiny_hand_verified_all_policies(self) -> None:
        tasks = load_workload(WORKLOAD_DIR / "tiny_hand_verified.csv")
        results = run_all_policies(tasks, self.cfg)

        # Hand-verified makespans:
        # always_cpu: 10.0 + 5.0 + 4.0 + 16.0 = 35.00 ms
        self.assertAlmostEqual(results["always_cpu"].makespan_ms, 35.0, places=5)
        self.assertEqual(results["always_cpu"].tasks_on_cpu, 4)
        self.assertEqual(results["always_cpu"].tasks_on_accel, 0)

        # always_accel: 2.15 + 10.65 + 4.19 + 3.97 = 20.96 ms (sequential link + accel chain)
        self.assertAlmostEqual(results["always_accel"].makespan_ms, 20.96, places=5)
        self.assertEqual(results["always_accel"].tasks_on_accel, 4)

        # cost_based: T1, T4 on Accel (2.15 + 3.97 = 6.12 ms), T2, T3 on CPU (5.0 + 4.0 = 9.00 ms)
        cb = results["cost_based"]
        self.assertAlmostEqual(cb.makespan_ms, 9.0, places=5)
        self.assertEqual(cb.tasks_on_cpu, 2)
        self.assertEqual(cb.tasks_on_accel, 2)
        self.assertEqual([s.device for s in cb.schedule], ["ACCEL", "CPU", "CPU", "ACCEL"])
        self.assertAlmostEqual(cb.speedup_vs_cpu or 0.0, 35.0 / 9.0, places=4)

        # greedy_eft: T1->ACCEL(2.15), T2->CPU(5.0), T3->ACCEL(6.34 < 9.0), T4->ACCEL(10.31 < 21.0)
        eft = results["greedy_eft"]
        self.assertAlmostEqual(eft.makespan_ms, 10.31, places=5)
        self.assertEqual([s.device for s in eft.schedule], ["ACCEL", "CPU", "ACCEL", "ACCEL"])

    def test_cpu_friendly_workload_avoids_offloading(self) -> None:
        tasks = load_workload(WORKLOAD_DIR / "cpu_friendly.csv")
        results = run_all_policies(tasks, self.cfg)

        # Naive offloading should be significantly SLOWER than always_cpu!
        self.assertGreater(results["always_accel"].makespan_ms, results["always_cpu"].makespan_ms)
        self.assertLess(results["always_accel"].speedup_vs_cpu or 1.0, 1.0)

        # Cost-based should keep all CPU-friendly tasks on CPU
        self.assertEqual(results["cost_based"].tasks_on_accel, 0)
        self.assertAlmostEqual(
            results["cost_based"].makespan_ms, results["always_cpu"].makespan_ms, places=5
        )

    def test_accel_friendly_workload_benefits_from_offload(self) -> None:
        tasks = load_workload(WORKLOAD_DIR / "accel_friendly.csv")
        results = run_all_policies(tasks, self.cfg)

        # Offloading yields massive speedup
        self.assertGreater(results["always_accel"].speedup_vs_cpu or 0.0, 5.0)
        # Greedy EFT should be <= always_accel (by using idle CPU for at least 1 task if faster)
        self.assertLessEqual(results["greedy_eft"].makespan_ms, results["always_accel"].makespan_ms)

    def test_edge_cases_workload_runs_cleanly(self) -> None:
        tasks = load_workload(WORKLOAD_DIR / "edge_cases.json")
        results = run_all_policies(tasks, self.cfg)

        # Cost-based: E1 (0 data) -> ACCEL, E2 (huge data) -> CPU, E3 (0 ops) -> CPU,
        # E4 (p=0.0) -> CPU, E5 (in only) -> ACCEL
        cb = results["cost_based"]
        self.assertEqual([s.device for s in cb.schedule], ["ACCEL", "CPU", "CPU", "CPU", "ACCEL"])


if __name__ == "__main__":
    unittest.main()
