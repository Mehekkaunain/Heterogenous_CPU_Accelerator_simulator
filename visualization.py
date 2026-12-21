"""Visualization utilities: Gantt charts, policy comparisons, sensitivity plots, and architecture diagrams."""

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "simulator"

from pathlib import Path
from typing import Dict

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import pandas as pd

from .models import SimulationResult

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "figure.facecolor": "white",
        "axes.facecolor": "#F8FAFC",
        "axes.grid": True,
        "grid.alpha": 0.35,
        "grid.linestyle": "--",
    }
)

COLORS = {
    "CPU": "#2563EB",
    "H2D": "#F59E0B",
    "ACCEL": "#10B981",
    "D2H": "#EF4444",
}


def plot_gantt_comparison(
    results: Dict[str, SimulationResult],
    output_path: str | Path,
    title: str = "Execution Timeline (Gantt Chart) Across Scheduling Policies",
) -> Path:
    """Render a multi-policy Gantt chart across CPU, Interconnect, and Accelerator lanes."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    policies = list(results.keys())
    max_makespan = max((r.makespan_ms for r in results.values()), default=1.0)
    if max_makespan <= 0:
        max_makespan = 1.0

    fig, axes = plt.subplots(
        len(policies), 1, figsize=(13, 2.7 * len(policies)), sharex=True
    )
    if len(policies) == 1:
        axes = [axes]

    lane_y = {"CPU": 2, "Interconnect (PCIe)": 1, "Accelerator": 0}

    for ax, policy in zip(axes, policies):
        res = results[policy]
        for st in res.schedule:
            if st.device == "CPU":
                dur = st.finish_ms - st.start_ms
                if dur > 0:
                    ax.barh(
                        lane_y["CPU"],
                        dur,
                        left=st.start_ms,
                        height=0.55,
                        color=COLORS["CPU"],
                        edgecolor="#1E3A8A",
                        linewidth=0.8,
                    )
                    if dur / max_makespan > 0.035:
                        ax.text(
                            st.start_ms + dur / 2,
                            lane_y["CPU"],
                            st.task.task_id,
                            ha="center",
                            va="center",
                            color="white",
                            fontsize=8,
                            fontweight="bold",
                        )
            else:
                if st.h2d_ms > 0:
                    ax.barh(
                        lane_y["Interconnect (PCIe)"],
                        st.h2d_ms,
                        left=st.h2d_start_ms,
                        height=0.55,
                        color=COLORS["H2D"],
                        edgecolor="#92400E",
                        linewidth=0.7,
                    )
                    if st.h2d_ms / max_makespan > 0.035:
                        ax.text(
                            st.h2d_start_ms + st.h2d_ms / 2,
                            lane_y["Interconnect (PCIe)"],
                            f"{st.task.task_id}↓",
                            ha="center",
                            va="center",
                            color="#1F2937",
                            fontsize=7.5,
                            fontweight="bold",
                        )

                accel_dur = st.exec_end_ms - st.exec_start_ms
                if accel_dur > 0:
                    ax.barh(
                        lane_y["Accelerator"],
                        accel_dur,
                        left=st.exec_start_ms,
                        height=0.55,
                        color=COLORS["ACCEL"],
                        edgecolor="#065F46",
                        linewidth=0.8,
                    )
                    if accel_dur / max_makespan > 0.035:
                        ax.text(
                            st.exec_start_ms + accel_dur / 2,
                            lane_y["Accelerator"],
                            st.task.task_id,
                            ha="center",
                            va="center",
                            color="white",
                            fontsize=8,
                            fontweight="bold",
                        )

                if st.d2h_ms > 0:
                    ax.barh(
                        lane_y["Interconnect (PCIe)"],
                        st.d2h_ms,
                        left=st.d2h_start_ms,
                        height=0.55,
                        color=COLORS["D2H"],
                        edgecolor="#991B1B",
                        linewidth=0.7,
                    )
                    if st.d2h_ms / max_makespan > 0.035:
                        ax.text(
                            st.d2h_start_ms + st.d2h_ms / 2,
                            lane_y["Interconnect (PCIe)"],
                            f"{st.task.task_id}↑",
                            ha="center",
                            va="center",
                            color="white",
                            fontsize=7.5,
                            fontweight="bold",
                        )

        ax.axvline(res.makespan_ms, color="#111827", linestyle="--", linewidth=1.3)
        ax.text(
            res.makespan_ms + max_makespan * 0.01,
            1.0,
            f"Makespan: {res.makespan_ms:.2f} ms\nSpeedup: {res.speedup_vs_cpu or 1.0:.2f}x",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color="#111827",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#CBD5E1"),
        )
        ax.set_yticks([0, 1, 2])
        ax.set_yticklabels(["Accelerator", "Interconnect", "CPU"])
        ax.set_ylim(-0.6, 2.6)
        ax.set_title(
            f"Policy: {policy}  (CPU tasks: {res.tasks_on_cpu}, Offloaded: {res.tasks_on_accel})",
            loc="left",
            fontweight="bold",
        )

    axes[-1].set_xlim(0, max_makespan * 1.18)
    axes[-1].set_xlabel("Simulation Time (ms)")

    legend_patches = [
        mpatches.Patch(color=COLORS["CPU"], label="CPU Execution"),
        mpatches.Patch(color=COLORS["H2D"], label="H2D Transfer (Host -> Accel)"),
        mpatches.Patch(color=COLORS["ACCEL"], label="Accelerator Launch + Compute"),
        mpatches.Patch(color=COLORS["D2H"], label="D2H Transfer (Accel -> Host)"),
    ]
    fig.suptitle(title, fontsize=13, fontweight="bold", y=0.995)
    fig.legend(
        handles=legend_patches,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.965),
        ncol=4,
        frameon=True,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def plot_policy_comparison(
    results: Dict[str, SimulationResult],
    output_path: str | Path,
    title: str = "Scheduling Policy Comparison",
) -> Path:
    """Plot makespan, speedup, and resource utilization across policies."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    policies = list(results.keys())
    makespans = [results[p].makespan_ms for p in policies]
    speedups = [results[p].speedup_vs_cpu or 1.0 for p in policies]
    cpu_utils = [results[p].cpu_utilization_pct for p in policies]
    acc_utils = [results[p].accel_utilization_pct for p in policies]
    link_utils = [results[p].link_utilization_pct for p in policies]

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))

    # 1. Makespan
    bars0 = axes[0].bar(policies, makespans, color=["#64748B", "#F59E0B", "#3B82F6", "#10B981"])
    axes[0].set_title("Total Makespan (ms) — Lower is Better", fontweight="bold")
    axes[0].set_ylabel("Makespan (ms)")
    axes[0].tick_params(axis="x", rotation=18)
    for bar, val in zip(bars0, makespans):
        axes[0].text(bar.get_x() + bar.get_width() / 2, val, f"{val:.2f}", ha="center", va="bottom", fontsize=9)

    # 2. Speedup vs CPU
    bars1 = axes[1].bar(policies, speedups, color=["#64748B", "#F59E0B", "#3B82F6", "#10B981"])
    axes[1].axhline(1.0, color="#DC2626", linestyle="--", linewidth=1.2, label="CPU Baseline (1.0x)")
    axes[1].set_title("Speedup vs Always-CPU — Higher is Better", fontweight="bold")
    axes[1].set_ylabel("Speedup (x)")
    axes[1].tick_params(axis="x", rotation=18)
    axes[1].legend(fontsize=8)
    for bar, val in zip(bars1, speedups):
        axes[1].text(bar.get_x() + bar.get_width() / 2, val, f"{val:.2f}x", ha="center", va="bottom", fontsize=9)

    # 3. Utilization
    x = range(len(policies))
    w = 0.25
    axes[2].bar([i - w for i in x], cpu_utils, width=w, color=COLORS["CPU"], label="CPU %")
    axes[2].bar(x, acc_utils, width=w, color=COLORS["ACCEL"], label="Accel %")
    axes[2].bar([i + w for i in x], link_utils, width=w, color=COLORS["H2D"], label="Link %")
    axes[2].set_xticks(list(x))
    axes[2].set_xticklabels(policies, rotation=18)
    axes[2].set_ylim(0, 110)
    axes[2].set_ylabel("Utilization (%)")
    axes[2].set_title("Device & Interconnect Utilization (%)", fontweight="bold")
    axes[2].legend(fontsize=8)

    fig.suptitle(title, fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def plot_sensitivity_sweep(
    df: pd.DataFrame,
    x_col: str,
    x_label: str,
    output_path: str | Path,
    title: str,
) -> Path:
    """Plot makespan & speedup sensitivity curves across policies."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
    style_map = {
        "always_cpu": ("#64748B", "--", "o"),
        "always_accel": ("#F59E0B", "-", "s"),
        "cost_based": ("#2563EB", "-", "^"),
        "greedy_eft": ("#10B981", "-", "D"),
    }

    for policy, group in df.groupby("policy"):
        group = group.sort_values(x_col)
        color, ls, marker = style_map.get(str(policy), ("#111827", "-", "o"))
        ax1.plot(group[x_col], group["makespan_ms"], label=policy, color=color, linestyle=ls, marker=marker, linewidth=2)
        ax2.plot(group[x_col], group["speedup_vs_cpu"], label=policy, color=color, linestyle=ls, marker=marker, linewidth=2)

    ax1.set_title("Makespan vs " + x_label, fontweight="bold")
    ax1.set_xlabel(x_label)
    ax1.set_ylabel("Makespan (ms)")
    ax1.legend()

    ax2.axhline(1.0, color="#DC2626", linestyle=":", linewidth=1.2, label="Break-even (1.0x)")
    ax2.set_title("Speedup vs " + x_label, fontweight="bold")
    ax2.set_xlabel(x_label)
    ax2.set_ylabel("Speedup (x)")
    ax2.legend()

    fig.suptitle(title, fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def generate_architecture_diagram(output_path: str | Path) -> Path:
    """Render a crisp block diagram of the Heterogeneous CPU-Accelerator Simulator."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(13, 7))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 7)
    ax.axis("off")

    def draw_box(x, y, w, h, title_text, body_text, fc, ec="#1E293B", title_fc="#1E293B"):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.12,rounding_size=0.18", facecolor=fc, edgecolor=ec, linewidth=1.8
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.35, title_text, ha="center", va="center", fontsize=10.5, fontweight="bold", color=title_fc)
        ax.text(x + w / 2, y + h / 2 - 0.2, body_text, ha="center", va="center", fontsize=8.8, color="#334155")

    def draw_arrow(x1, y1, x2, y2, label="", color="#334155", rad=0.0):
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color=color, lw=1.8, connectionstyle=f"arc3,rad={rad}"),
        )
        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            ax.text(mx, my + 0.16, label, ha="center", va="center", fontsize=8.2, fontweight="bold", color=color,
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.85))

    ax.text(6.5, 6.65, "Heterogeneous CPU–Accelerator Simulator — System Architecture", ha="center", va="center", fontsize=14, fontweight="bold", color="#0F172A")

    # Left: Workload & Config
    draw_box(0.4, 4.2, 2.7, 1.8, "1. Workload Input", "CSV / JSON Loader\nor Synthetic Generator\n(Ops, Data In/Out, p)", "#EFF6FF", "#2563EB", "#1D4ED8")
    draw_box(0.4, 1.5, 2.7, 1.8, "Hardware Config", "CPU Speed (GFLOP/s)\nAccel Speed (GFLOP/s)\nBandwidth (GB/s), Latency", "#F8FAFC", "#475569", "#334155")

    # Middle-Left: Timing & Scheduler
    draw_box(3.8, 2.7, 2.9, 2.6, "2. Scheduler & Timing", "Amdahl Timing Model\nPolicies:\n• Always-CPU\n• Always-Accel\n• Cost-Based (Break-even)\n• Greedy EFT (Queue-aware)", "#FEF3C7", "#D97706", "#B45309")

    # Right-Top: CPU
    draw_box(7.5, 4.6, 2.5, 1.5, "3A. Host CPU", "Sequential / Low-p\nExecution Queue\nT_cpu = Ops / S_cpu", "#DBEAFE", "#2563EB", "#1E40AF")

    # Right-Middle: Interconnect
    draw_box(7.5, 2.75, 2.5, 1.35, "3B. PCIe Interconnect", "Shared DMA Link Queue\nH2D & D2H Transfers\nT_tx = L + D / B", "#FEE2E2", "#DC2626", "#991B1B")

    # Right-Bottom: Accelerator
    draw_box(7.5, 0.85, 2.5, 1.4, "3C. Accelerator (GPU)", "Kernel Launch Overhead\nParallel Compute Engine\nT_acc = Amdahl(Ops, p)", "#D1FAE5", "#059669", "#065F46")

    # Far Right: Engine & Stats
    draw_box(10.6, 2.2, 2.1, 3.2, "4. Timeline &\nAnalytics Engine", "Makespan & Speedup\nCPU / Accel / Link Util %\nTransfer Share %\nGantt & Sensitivity Plots", "#EDE9FE", "#7C3AED", "#5B21B6")

    # Arrows
    draw_arrow(3.1, 5.1, 3.8, 4.4, "Task Stream")
    draw_arrow(3.1, 2.4, 3.8, 3.4, "HW Params")
    draw_arrow(6.7, 4.6, 7.5, 5.35, "CPU Tasks", color="#2563EB")
    draw_arrow(6.7, 3.6, 7.5, 3.45, "Offload (H2D)", color="#D97706")
    draw_arrow(8.25, 2.75, 8.25, 2.25, "DMA In", color="#059669")
    draw_arrow(9.25, 2.25, 9.25, 2.75, "DMA Out", color="#DC2626")
    draw_arrow(10.0, 5.35, 10.6, 4.5, "CPU Trace", color="#2563EB")
    draw_arrow(10.0, 3.4, 10.6, 3.8, "Link Trace", color="#DC2626")
    draw_arrow(10.0, 1.55, 10.6, 2.9, "Accel Trace", color="#059669")

    plt.tight_layout()
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out


def generate_scheduler_flowchart(output_path: str | Path) -> Path:
    """Render a clear flowchart of the scheduling and timing algorithm."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(12.2, 9.5))
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 10)
    ax.axis("off")

    def box(cx, cy, w, h, text, fc="#EFF6FF", ec="#1D4ED8"):
        rect = mpatches.FancyBboxPatch(
            (cx - w / 2, cy - h / 2), w, h, boxstyle="round,pad=0.08,rounding_size=0.15", facecolor=fc, edgecolor=ec, lw=1.6
        )
        ax.add_patch(rect)
        ax.text(cx, cy, text, ha="center", va="center", fontsize=8.8, fontweight="bold", color="#0F172A")

    def diamond(cx, cy, w, h, text, fc="#FEF3C7", ec="#D97706"):
        pts = [(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2), (cx - w / 2, cy)]
        poly = mpatches.Polygon(pts, closed=True, facecolor=fc, edgecolor=ec, lw=1.6)
        ax.add_patch(poly)
        ax.text(cx, cy, text, ha="center", va="center", fontsize=8.4, fontweight="bold", color="#0F172A")

    def arrow(x1, y1, x2, y2, label=""):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>,head_width=0.3,head_length=0.5", color="#334155", lw=1.5))
        if label:
            ax.text((x1 + x2) / 2 + 0.15, (y1 + y2) / 2 + 0.12, label, fontsize=8.2, fontweight="bold", color="#1E293B")

    ax.text(6.1, 9.65, "Scheduler & Heterogeneous Timing Model — Algorithm Flowchart", ha="center", va="center", fontsize=13, fontweight="bold", color="#0F172A")

    box(5.5, 8.9, 5.2, 0.65, "START: Load Workload (sorted by arrival_ms) & HardwareConfig\nInitialize cpu_free = 0, accel_free = 0, link_free = 0", fc="#E2E8F0", ec="#475569")
    arrow(5.5, 8.55, 5.5, 8.15)

    diamond(5.5, 7.6, 3.4, 1.0, "More tasks\nin queue?")
    arrow(7.2, 7.6, 10.4, 7.6, "No")
    box(10.4, 6.2, 2.5, 1.15, "Compute Makespan,\nSpeedup, Utilization &\nTransfer Share -> END", fc="#EDE9FE", ec="#7C3AED")
    arrow(10.4, 7.6, 10.4, 6.8)

    arrow(5.5, 7.08, 5.5, 6.65, "Yes")
    box(5.5, 6.1, 6.2, 0.95, "Compute Timing Breakdown for Task i:\nT_cpu = (Ops / S_cpu)*1000\nT_h2d = L + D_in/B,  T_d2h = L + D_out/B\nT_acc = ((1-p)*Ops/S_cpu + p*Ops/S_acc)*1000 + Launch", fc="#F0FDF4", ec="#15803D")

    arrow(5.5, 5.6, 5.5, 5.15)
    diamond(5.5, 4.5, 4.4, 1.2, "Policy Decision:\nAlways-CPU | Always-Accel |\nCost-Based | Greedy-EFT?")

    # Left branch: CPU
    arrow(3.3, 4.5, 2.3, 4.5, "CPU")
    box(2.3, 3.1, 3.4, 1.0, "Schedule on Host CPU:\nstart = max(arrival, cpu_free)\nfinish = start + T_cpu\ncpu_free = finish", fc="#DBEAFE", ec="#2563EB")

    # Right branch: Accel
    arrow(7.7, 4.5, 8.3, 4.5, "ACCEL")
    box(8.3, 3.1, 3.7, 1.35, "Schedule Offload Pipeline:\n1. H2D: max(arrival, link_free) + T_h2d\n2. Exec: max(h2d_end, accel_free) + T_acc\n3. D2H: max(exec_end, link_free) + T_d2h\nUpdate accel_free & link_free", fc="#D1FAE5", ec="#059669")

    # Note inside center on Decision criteria
    box(5.5, 2.0, 4.3, 0.85, "Decision Rules:\n• Cost-Based: T_h2d + T_acc + T_d2h < T_cpu\n• Greedy EFT: predicted_finish_accel < predicted_finish_cpu", fc="#FFFBEB", ec="#D97706")

    arrow(2.3, 2.58, 2.3, 1.3)
    arrow(8.3, 2.4, 8.3, 1.3)
    box(5.3, 0.95, 6.4, 0.65, "Record ScheduledTask Trace & Accumulate Busy / Transfer Counters\nLoop back to check next task", fc="#F1F5F9", ec="#475569")
    ax.plot([2.1, 0.25, 0.25], [0.95, 0.95, 7.6], color="#64748B", lw=1.4)
    ax.annotate("", xy=(3.78, 7.6), xytext=(0.25, 7.6), arrowprops=dict(arrowstyle="-|>,head_width=0.3,head_length=0.5", color="#64748B", lw=1.4))

    plt.tight_layout()
    fig.savefig(out, dpi=220)
    plt.close(fig)
    return out
