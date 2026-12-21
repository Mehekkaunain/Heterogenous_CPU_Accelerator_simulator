"""CLI and Interactive Runner for the Heterogeneous CPU-Accelerator Architecture Simulator."""

import argparse
import sys
from pathlib import Path
from typing import Sequence

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tabulate import tabulate

from simulator.analysis import (
    find_workload_breakeven_bandwidth,
    results_to_dataframe,
    sweep_accel_speed,
    sweep_bandwidth,
)
from simulator.models import HardwareConfig, Task
from simulator.scheduler import run_all_policies
from simulator.timing import compute_timing_breakdown
from simulator.visualization import (
    generate_architecture_diagram,
    generate_scheduler_flowchart,
    plot_gantt_comparison,
    plot_policy_comparison,
    plot_sensitivity_sweep,
)
from simulator.workload import generate_synthetic_workload, load_workload


def print_task_breakdown(tasks: Sequence[Task], config: HardwareConfig) -> None:
    """Print per-task analytical CPU vs Offload breakdown table."""
    rows = []
    for t in tasks:
        tb = compute_timing_breakdown(t, config)
        rows.append(
            [
                t.task_id,
                t.name or "-",
                f"{t.operations_gflop:.2f}",
                f"{t.data_in_mb:.1f}/{t.data_out_mb:.1f}",
                f"{t.parallel_fraction:.2f}",
                f"{tb.cpu_ms:.3f}",
                f"{tb.h2d_ms + tb.d2h_ms:.3f}",
                f"{tb.launch_ms + tb.accel_compute_ms:.3f}",
                f"{tb.total_offload_ms:.3f}",
                "ACCEL" if tb.beneficial_to_offload else "CPU",
            ]
        )
    headers = [
        "ID",
        "Name",
        "Ops(GF)",
        "In/Out(MB)",
        "p",
        "CPU(ms)",
        "Tx(ms)",
        "AccExec(ms)",
        "Offload(ms)",
        "StaticChoice",
    ]
    print("\n=== Per-Task Standalone Timing Breakdown ===")
    print(tabulate(rows, headers=headers, tablefmt="github"))


def run_simulation_suite(
    tasks: Sequence[Task],
    config: HardwareConfig,
    output_dir: Path,
    label: str = "workload",
    run_sweeps: bool = False,
) -> None:
    """Run all 4 policies, print formatted tables, and save plots + CSV outputs."""
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"\nRunning simulation for '{label}' ({len(tasks)} tasks)")
    print(
        f"Hardware: CPU={config.cpu_speed_gflops} GFLOP/s, "
        f"Accel={config.accel_speed_gflops} GFLOP/s, "
        f"BW={config.bandwidth_gbps} GB/s, "
        f"LinkLat={config.link_latency_ms} ms, Launch={config.launch_overhead_ms} ms, "
        f"Amdahl={config.use_amdahl}"
    )

    print_task_breakdown(tasks, config)

    results = run_all_policies(tasks, config)
    df = results_to_dataframe(results)

    print("\n=== Policy Comparison Summary ===")
    print(tabulate(df, headers="keys", tablefmt="github", showindex=False))

    df.to_csv(output_dir / f"{label}_summary.csv", index=False)
    plot_gantt_comparison(
        results,
        output_dir / f"{label}_gantt.png",
        title=f"Execution Timeline ({label})",
    )
    plot_policy_comparison(
        results,
        output_dir / f"{label}_comparison.png",
        title=f"Scheduling Policy Comparison ({label})",
    )

    be_bw = find_workload_breakeven_bandwidth(tasks, config)
    print(
        f"\nAnalytical Workload Break-Even Bandwidth (always_accel < always_cpu): "
        f"{f'{be_bw} GB/s' if be_bw is not None else 'Not reached up to 100 GB/s'}"
    )

    if run_sweeps:
        bw_df = sweep_bandwidth(tasks, config, [1, 2, 4, 8, 12, 16, 24, 32, 48, 64])
        bw_df.to_csv(output_dir / f"{label}_sweep_bandwidth.csv", index=False)
        plot_sensitivity_sweep(
            bw_df,
            "bandwidth_gbps",
            "Interconnect Bandwidth (GB/s)",
            output_dir / f"{label}_sensitivity_bandwidth.png",
            f"Bandwidth Sensitivity Analysis ({label})",
        )

        sp_df = sweep_accel_speed(tasks, config, [100, 200, 350, 500, 750, 1000, 1500, 2000])
        sp_df.to_csv(output_dir / f"{label}_sweep_accel_speed.csv", index=False)
        plot_sensitivity_sweep(
            sp_df,
            "accel_speed_gflops",
            "Accelerator Peak Speed (GFLOP/s)",
            output_dir / f"{label}_sensitivity_accel_speed.png",
            f"Accelerator Speed Sensitivity Analysis ({label})",
        )

    print(f"Outputs saved to: {output_dir.resolve()}")


def interactive_prompt() -> None:
    """Run an interactive terminal wizard to configure and run simulations."""
    print("=== Heterogeneous CPU-Accelerator Simulator (Interactive CLI) ===")
    choice = input("Load workload file (1) or generate synthetic workload (2)? [1/2]: ").strip() or "1"

    if choice == "1":
        default_wl = PROJECT_ROOT / "workloads" / "mixed_realistic.json"
        path_str = (
            input("Enter path to CSV/JSON workload [workloads/mixed_realistic.json]: ").strip()
            or str(default_wl)
        )
        wl_path = Path(path_str)
        if not wl_path.exists() and (PROJECT_ROOT / path_str).exists():
            wl_path = PROJECT_ROOT / path_str
        tasks = load_workload(wl_path)
        label = wl_path.stem
    else:
        num = int(input("Number of tasks [12]: ").strip() or "12")
        prof = input("Profile (mixed / cpu_heavy / accel_heavy) [mixed]: ").strip() or "mixed"
        seed = int(input("Random seed [42]: ").strip() or "42")
        tasks = generate_synthetic_workload(num_tasks=num, profile=prof, seed=seed)  # type: ignore[arg-type]
        label = f"synthetic_{prof}"

    cpu_s = float(input("CPU Speed (GFLOP/s) [50.0]: ").strip() or "50.0")
    acc_s = float(input("Accelerator Speed (GFLOP/s) [500.0]: ").strip() or "500.0")
    bw = float(input("Interconnect Bandwidth (GB/s) [10.0]: ").strip() or "10.0")
    lat = float(input("Link Latency (ms) [0.05]: ").strip() or "0.05")
    launch = float(input("Kernel Launch Overhead (ms) [0.05]: ").strip() or "0.05")
    sweeps = (input("Run sensitivity sweeps? [y/N]: ").strip().lower() == "y")

    cfg = HardwareConfig(
        cpu_speed_gflops=cpu_s,
        accel_speed_gflops=acc_s,
        bandwidth_gbps=bw,
        link_latency_ms=lat,
        launch_overhead_ms=launch,
    )
    run_simulation_suite(tasks, cfg, PROJECT_ROOT / "outputs", label=label, run_sweeps=sweeps)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Heterogeneous CPU-Accelerator Architecture Simulator"
    )
    parser.add_argument("--workload", type=str, help="Path to CSV or JSON workload file")
    parser.add_argument(
        "--synthetic",
        choices=["mixed", "cpu_heavy", "accel_heavy"],
        help="Generate synthetic workload profile instead of loading file",
    )
    parser.add_argument("--num-tasks", type=int, default=12, help="Synthetic task count")
    parser.add_argument("--seed", type=int, default=42, help="Synthetic RNG seed")
    parser.add_argument("--cpu-speed", type=float, default=50.0, help="CPU speed (GFLOP/s)")
    parser.add_argument("--accel-speed", type=float, default=500.0, help="Accel speed (GFLOP/s)")
    parser.add_argument("--bandwidth", type=float, default=10.0, help="PCIe bandwidth (GB/s)")
    parser.add_argument("--latency", type=float, default=0.05, help="Link latency (ms)")
    parser.add_argument("--launch", type=float, default=0.05, help="Kernel launch overhead (ms)")
    parser.add_argument("--no-amdahl", action="store_true", help="Ignore parallel_fraction")
    parser.add_argument("--sweep", action="store_true", help="Run bandwidth & speed sweeps")
    parser.add_argument("--diagrams", action="store_true", help="Generate block diagram & flowchart")
    parser.add_argument("--output-dir", type=str, default="outputs", help="Directory for charts/CSVs")
    parser.add_argument("--interactive", action="store_true", help="Launch interactive CLI prompt")

    args = parser.parse_args()
    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir

    if args.diagrams:
        generate_architecture_diagram(out_dir / "architecture_block_diagram.png")
        generate_scheduler_flowchart(out_dir / "scheduler_flowchart.png")
        print(f"Generated architecture & flowchart diagrams in {out_dir.resolve()}")

    if args.interactive:
        interactive_prompt()
        return

    if args.synthetic:
        tasks = generate_synthetic_workload(args.num_tasks, args.synthetic, args.seed)
        label = f"synthetic_{args.synthetic}"
    elif args.workload:
        wl_path = Path(args.workload)
        if not wl_path.exists() and (PROJECT_ROOT / args.workload).exists():
            wl_path = PROJECT_ROOT / args.workload
        tasks = load_workload(wl_path)
        label = wl_path.stem
    elif not args.diagrams:
        default_path = PROJECT_ROOT / "workloads" / "mixed_realistic.json"
        if default_path.exists():
            tasks = load_workload(default_path)
            label = "mixed_realistic"
        else:
            tasks = generate_synthetic_workload(12, "mixed", 42)
            label = "synthetic_mixed"
    else:
        return

    cfg = HardwareConfig(
        cpu_speed_gflops=args.cpu_speed,
        accel_speed_gflops=args.accel_speed,
        bandwidth_gbps=args.bandwidth,
        link_latency_ms=args.latency,
        launch_overhead_ms=args.launch,
        use_amdahl=not args.no_amdahl,
    )
    run_simulation_suite(tasks, cfg, out_dir, label=label, run_sweeps=args.sweep)


if __name__ == "__main__":
    main()
