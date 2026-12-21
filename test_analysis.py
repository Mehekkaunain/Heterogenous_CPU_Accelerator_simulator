"""Tests for workload IO roundtrip and sensitivity analysis sweeps."""

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from simulator.analysis import (
    find_workload_breakeven_bandwidth,
    sweep_accel_speed,
    sweep_bandwidth,
)
from simulator.models import HardwareConfig
from simulator.workload import generate_synthetic_workload, load_workload, save_workload

WORKLOAD_DIR = Path(__file__).resolve().parent.parent / "workloads"


class TestAnalysisAndWorkloadIO(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = HardwareConfig()

    def test_csv_and_json_roundtrip(self) -> None:
        tasks = generate_synthetic_workload(6, "mixed", seed=7)
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "sample.csv"
            json_path = Path(tmp) / "sample.json"
            save_workload(tasks, csv_path)
            save_workload(tasks, json_path)

            loaded_csv = load_workload(csv_path)
            loaded_json = load_workload(json_path)
            self.assertEqual(loaded_csv, tasks)
            self.assertEqual(loaded_json, tasks)

    def test_bandwidth_and_speed_sweeps(self) -> None:
        tasks = load_workload(WORKLOAD_DIR / "mixed_realistic.json")
        bw_df = sweep_bandwidth(tasks, self.cfg, [2.0, 10.0, 32.0])
        self.assertEqual(len(bw_df), 12)  # 3 bandwidths * 4 policies

        # Higher bandwidth should never increase always_accel makespan
        acc_rows = bw_df[bw_df["policy"] == "always_accel"].sort_values("bandwidth_gbps")
        makespans = acc_rows["makespan_ms"].tolist()
        self.assertGreater(makespans[0], makespans[1])
        self.assertGreater(makespans[1], makespans[2])

        sp_df = sweep_accel_speed(tasks, self.cfg, [100.0, 500.0])
        self.assertEqual(len(sp_df), 8)

    def test_breakeven_bandwidth_finder(self) -> None:
        tasks = load_workload(WORKLOAD_DIR / "mixed_realistic.json")
        be_bw = find_workload_breakeven_bandwidth(tasks, self.cfg)
        self.assertIsNotNone(be_bw)
        assert be_bw is not None
        self.assertGreater(be_bw, 0.5)
        self.assertLess(be_bw, 50.0)


if __name__ == "__main__":
    unittest.main()
