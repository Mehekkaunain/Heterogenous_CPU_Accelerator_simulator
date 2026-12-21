"""Interactive Tkinter GUI for the Heterogeneous CPU-Accelerator Simulator."""

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.patches as mpatches
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from simulator.models import HardwareConfig
from simulator.scheduler import run_all_policies
from simulator.visualization import COLORS
from simulator.workload import generate_synthetic_workload, load_workload


class SimulatorGUI(tk.Tk):
    """Interactive desktop GUI with hardware sliders, live Gantt chart, and KPI table."""

    def __init__(self, initial_workload: str | None = None) -> None:
        super().__init__()
        self.title("Heterogeneous CPU–Accelerator Architecture Simulator | 26MSDFR040")
        self.geometry("1260x820")
        self.configure(bg="#F8FAFC")

        self.tasks = []
        self.workload_label = "mixed_realistic"

        self._build_layout()
        default_file = (
            Path(initial_workload)
            if initial_workload
            else PROJECT_ROOT / "workloads" / "mixed_realistic.json"
        )
        if default_file.exists():
            self._load_file(default_file)
        else:
            self._load_synthetic("mixed")

    def _build_layout(self) -> None:
        # Left Control Panel
        ctrl = ttk.Frame(self, padding=12)
        ctrl.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(ctrl, text="Hardware Configuration", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 8))

        self.cpu_var = tk.DoubleVar(value=50.0)
        self.acc_var = tk.DoubleVar(value=500.0)
        self.bw_var = tk.DoubleVar(value=10.0)
        self.lat_var = tk.DoubleVar(value=0.05)
        self.launch_var = tk.DoubleVar(value=0.05)
        self.amdahl_var = tk.BooleanVar(value=True)

        self._add_slider(ctrl, "CPU Speed (GFLOP/s)", self.cpu_var, 10, 200, 5)
        self._add_slider(ctrl, "Accel Speed (GFLOP/s)", self.acc_var, 50, 2000, 25)
        self._add_slider(ctrl, "Bandwidth (GB/s)", self.bw_var, 1, 64, 1)
        self._add_slider(ctrl, "Link Latency (ms)", self.lat_var, 0.0, 2.0, 0.05)
        self._add_slider(ctrl, "Launch Overhead (ms)", self.launch_var, 0.0, 2.0, 0.05)

        ttk.Checkbutton(
            ctrl,
            text="Apply Amdahl Parallel Fraction (p)",
            variable=self.amdahl_var,
            command=self.run_and_render,
        ).pack(anchor="w", pady=6)

        ttk.Separator(ctrl, orient="horizontal").pack(fill="x", pady=10)
        ttk.Label(ctrl, text="Workload Source", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 6))

        ttk.Button(ctrl, text="Load CSV / JSON Workload...", command=self._browse_file).pack(fill="x", pady=3)
        ttk.Button(ctrl, text="Synthetic: Mixed (12 tasks)", command=lambda: self._load_synthetic("mixed")).pack(fill="x", pady=3)
        ttk.Button(ctrl, text="Synthetic: CPU-Heavy", command=lambda: self._load_synthetic("cpu_heavy")).pack(fill="x", pady=3)
        ttk.Button(ctrl, text="Synthetic: Accel-Heavy", command=lambda: self._load_synthetic("accel_heavy")).pack(fill="x", pady=3)

        self.status_lbl = ttk.Label(ctrl, text="", foreground="#334155", wraplength=240)
        self.status_lbl.pack(anchor="w", pady=(10, 0))

        ttk.Button(ctrl, text="Run Simulation", command=self.run_and_render).pack(fill="x", pady=(14, 4))

        # Right Main Panel
        main = ttk.Frame(self, padding=10)
        main.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # KPI Table
        cols = ("policy", "makespan", "speedup", "cpu_tasks", "acc_tasks", "cpu_util", "acc_util", "tx_ms")
        self.tree = ttk.Treeview(main, columns=cols, show="headings", height=5)
        headings = {
            "policy": "Policy",
            "makespan": "Makespan (ms)",
            "speedup": "Speedup",
            "cpu_tasks": "CPU Tasks",
            "acc_tasks": "Accel Tasks",
            "cpu_util": "CPU Util %",
            "acc_util": "Accel Util %",
            "tx_ms": "Transfer (ms)",
        }
        for col, text in headings.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=110, anchor="center")
        self.tree.pack(fill="x", pady=(0, 8))

        # Embedded Matplotlib Gantt Figure
        self.fig = Figure(figsize=(9.5, 6.2), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=main)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _add_slider(self, parent, label: str, var: tk.DoubleVar, lo: float, hi: float, res: float) -> None:
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=4)
        top = ttk.Frame(frame)
        top.pack(fill="x")
        ttk.Label(top, text=label).pack(side=tk.LEFT)
        val_lbl = ttk.Label(top, text=f"{var.get():.2f}", font=("Consolas", 9, "bold"))
        val_lbl.pack(side=tk.RIGHT)

        def on_slide(val: str) -> None:
            val_lbl.configure(text=f"{float(val):.2f}")
            self.run_and_render()

        scale = tk.Scale(
            frame,
            from_=lo,
            to=hi,
            resolution=res,
            orient=tk.HORIZONTAL,
            variable=var,
            showvalue=False,
            command=on_slide,
            length=230,
        )
        scale.pack(fill="x")

    def _browse_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Workload File",
            filetypes=[("Workload Files", "*.csv *.json"), ("All Files", "*.*")],
        )
        if path:
            self._load_file(Path(path))

    def _load_file(self, path: Path) -> None:
        try:
            self.tasks = load_workload(path)
            self.workload_label = path.name
            self.status_lbl.configure(text=f"Loaded: {path.name} ({len(self.tasks)} tasks)")
            self.run_and_render()
        except Exception as exc:
            messagebox.showerror("Load Error", str(exc))

    def _load_synthetic(self, profile: str) -> None:
        self.tasks = generate_synthetic_workload(12, profile, seed=42)  # type: ignore[arg-type]
        self.workload_label = f"synthetic_{profile}"
        self.status_lbl.configure(text=f"Loaded: {self.workload_label} (12 tasks)")
        self.run_and_render()

    def run_and_render(self) -> None:
        if not self.tasks:
            return
        cfg = HardwareConfig(
            cpu_speed_gflops=max(1.0, float(self.cpu_var.get())),
            accel_speed_gflops=max(1.0, float(self.acc_var.get())),
            bandwidth_gbps=max(0.1, float(self.bw_var.get())),
            link_latency_ms=float(self.lat_var.get()),
            launch_overhead_ms=float(self.launch_var.get()),
            use_amdahl=bool(self.amdahl_var.get()),
        )
        results = run_all_policies(self.tasks, cfg)

        for row in self.tree.get_children():
            self.tree.delete(row)
        for policy, res in results.items():
            self.tree.insert(
                "",
                "end",
                values=(
                    policy,
                    f"{res.makespan_ms:.3f}",
                    f"{res.speedup_vs_cpu or 1.0:.2f}x",
                    res.tasks_on_cpu,
                    res.tasks_on_accel,
                    f"{res.cpu_utilization_pct:.1f}%",
                    f"{res.accel_utilization_pct:.1f}%",
                    f"{res.total_transfer_ms:.3f}",
                ),
            )

        self.fig.clear()
        policies = list(results.keys())
        max_ms = max((r.makespan_ms for r in results.values()), default=1.0) or 1.0
        axes = self.fig.subplots(len(policies), 1, sharex=True)
        lane_y = {"CPU": 2, "Link": 1, "Accel": 0}

        for ax, policy in zip(axes, policies):
            res = results[policy]
            for st in res.schedule:
                if st.device == "CPU":
                    ax.barh(lane_y["CPU"], st.finish_ms - st.start_ms, left=st.start_ms, height=0.55, color=COLORS["CPU"])
                else:
                    if st.h2d_ms > 0:
                        ax.barh(lane_y["Link"], st.h2d_ms, left=st.h2d_start_ms, height=0.55, color=COLORS["H2D"])
                    ax.barh(lane_y["Accel"], st.exec_end_ms - st.exec_start_ms, left=st.exec_start_ms, height=0.55, color=COLORS["ACCEL"])
                    if st.d2h_ms > 0:
                        ax.barh(lane_y["Link"], st.d2h_ms, left=st.d2h_start_ms, height=0.55, color=COLORS["D2H"])
            ax.axvline(res.makespan_ms, color="#111827", linestyle="--", lw=1.1)
            ax.set_yticks([0, 1, 2])
            ax.set_yticklabels(["Accel", "Link", "CPU"])
            ax.set_title(f"{policy} — Makespan: {res.makespan_ms:.2f} ms ({res.speedup_vs_cpu or 1.0:.2f}x)", loc="left", fontsize=9.5, fontweight="bold")
            ax.grid(True, alpha=0.3)

        axes[-1].set_xlim(0, max_ms * 1.12)
        axes[-1].set_xlabel("Time (ms)")
        patches = [
            mpatches.Patch(color=COLORS["CPU"], label="CPU"),
            mpatches.Patch(color=COLORS["H2D"], label="H2D"),
            mpatches.Patch(color=COLORS["ACCEL"], label="Accel"),
            mpatches.Patch(color=COLORS["D2H"], label="D2H"),
        ]
        self.fig.legend(handles=patches, loc="upper right", ncol=4, fontsize=8.5)
        self.fig.tight_layout(rect=[0, 0, 1, 0.95])
        self.canvas.draw()


if __name__ == "__main__":
    app = SimulatorGUI()
    app.mainloop()
