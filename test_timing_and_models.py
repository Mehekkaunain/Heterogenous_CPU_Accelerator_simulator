"""Unit tests for core models, timing equations, Amdahl's Law, and edge cases."""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from simulator.models import HardwareConfig, Task
from simulator.timing import (
    compute_accel_time_ms,
    compute_arithmetic_intensity,
    compute_breakeven_operations,
    compute_cpu_time_ms,
    compute_timing_breakdown,
    compute_transfer_time_ms,
)


class TestTimingAndModels(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = HardwareConfig(
            cpu_speed_gflops=50.0,
            accel_speed_gflops=500.0,
            bandwidth_gbps=10.0,
            link_latency_ms=0.05,
            launch_overhead_ms=0.05,
            use_amdahl=True,
        )

    def test_cpu_and_accel_parallel_timing(self) -> None:
        task = Task("T1", operations_gflop=0.5, data_in_mb=5.0, data_out_mb=5.0, parallel_fraction=1.0)
        self.assertAlmostEqual(compute_cpu_time_ms(task, self.cfg), 10.0, places=6)
        self.assertAlmostEqual(compute_accel_time_ms(task, self.cfg), 1.0, places=6)
        self.assertAlmostEqual(compute_transfer_time_ms(5.0, self.cfg), 0.55, places=6)

        tb = compute_timing_breakdown(task, self.cfg)
        self.assertAlmostEqual(tb.total_offload_ms, 2.15, places=6)
        self.assertTrue(tb.beneficial_to_offload)

    def test_amdahl_sequential_task(self) -> None:
        task = Task("T3", operations_gflop=0.2, data_in_mb=2.0, data_out_mb=2.0, parallel_fraction=0.1)
        self.assertAlmostEqual(compute_cpu_time_ms(task, self.cfg), 4.0, places=6)
        # 0.9*0.2/50*1000 + 0.1*0.2/500*1000 = 3.6 + 0.04 = 3.64 ms
        self.assertAlmostEqual(compute_accel_time_ms(task, self.cfg), 3.64, places=6)
        tb = compute_timing_breakdown(task, self.cfg)
        # 0.25 + 0.05 + 3.64 + 0.25 = 4.19 ms > 4.0 ms
        self.assertAlmostEqual(tb.total_offload_ms, 4.19, places=6)
        self.assertFalse(tb.beneficial_to_offload)

    def test_zero_data_and_zero_ops_edge_cases(self) -> None:
        zero_data = Task("E1", operations_gflop=1.0, data_in_mb=0.0, data_out_mb=0.0, parallel_fraction=1.0)
        tb1 = compute_timing_breakdown(zero_data, self.cfg)
        self.assertEqual(tb1.h2d_ms, 0.0)
        self.assertEqual(tb1.d2h_ms, 0.0)
        self.assertAlmostEqual(tb1.total_offload_ms, 2.05, places=6)
        self.assertEqual(compute_arithmetic_intensity(zero_data), float("inf"))

        zero_ops = Task("E3", operations_gflop=0.0, data_in_mb=0.0, data_out_mb=0.0, parallel_fraction=1.0)
        tb2 = compute_timing_breakdown(zero_ops, self.cfg)
        self.assertEqual(tb2.cpu_ms, 0.0)
        self.assertEqual(tb2.total_offload_ms, 0.0)
        self.assertFalse(tb2.beneficial_to_offload)

    def test_analytical_breakeven_operations(self) -> None:
        # For 50 MB in + 50 MB out: tx_in = 5.05, tx_out = 5.05, launch = 0.05 -> fixed = 10.15 ms
        # gain per GFLOP = 1000/50 - 1000/500 = 20 - 2 = 18 ms/GFLOP
        # breakeven ops = 10.15 / 18 = 0.563888... GFLOP
        be_ops = compute_breakeven_operations(50.0, 50.0, self.cfg, parallel_fraction=1.0)
        self.assertAlmostEqual(be_ops, 10.15 / 18.0, places=6)

        # Just below vs just above break-even
        below = Task("B", operations_gflop=be_ops - 0.01, data_in_mb=50.0, data_out_mb=50.0)
        above = Task("A", operations_gflop=be_ops + 0.01, data_in_mb=50.0, data_out_mb=50.0)
        self.assertFalse(compute_timing_breakdown(below, self.cfg).beneficial_to_offload)
        self.assertTrue(compute_timing_breakdown(above, self.cfg).beneficial_to_offload)

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            Task("BAD", operations_gflop=-1.0, data_in_mb=1.0, data_out_mb=1.0)
        with self.assertRaises(ValueError):
            Task("BAD2", operations_gflop=1.0, data_in_mb=1.0, data_out_mb=1.0, parallel_fraction=1.5)
        with self.assertRaises(ValueError):
            HardwareConfig(bandwidth_gbps=0.0)


if __name__ == "__main__":
    unittest.main()
