# Deliverable 08: Final Project Report

---

## 1. Title Page and Declaration

**Title:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Course Activity:** Computer Architecture Simulation Project (December 2026)  
**Project Domain:** E – Multicore, GPU & Performance Architecture  
**Student Name:** Mehek Kaunain Saba  
**Register Number:** `26MSDFR040`  

### Declaration
I hereby declare that this simulation project titled *"Heterogeneous CPU–Accelerator Architecture Simulator"*, including all Python source modules, workloads, unit tests, diagrams, and analytical reports, has been designed, implemented, and verified by me as part of the Computer Architecture course activity (December 2026). All simulation results reported herein were generated directly from the implemented simulator and verified against hand calculations.

---

## 2. Introduction and Objectives

Modern computing architectures integrate latency-optimized CPUs with throughput-optimized accelerators (GPUs, NPUs, FPGAs). While accelerators achieve orders-of-magnitude higher peak FLOP/s on data-parallel workloads, offloading incurs non-trivial **Host-to-Device (H2D)** and **Device-to-Host (D2H)** interconnect transfers plus **kernel launch overhead**.

**Project Objectives:**
1. Build a modular Python simulator modeling CPU execution, accelerator execution (with Amdahl's Law parallel fraction $p$), and PCIe-style transfer latency ($L + D/B$).
2. Implement and compare four scheduling policies (`always_cpu`, `always_accel`, `cost_based`, and `greedy_eft`) on a discrete-event multi-resource timeline.
3. Quantify total makespan, speedup, device utilization, transfer overhead share, and analytical/empirical offload break-even points.
4. Provide interactive execution modes (CLI wizard, Tkinter GUI with real-time sliders, and Jupyter Notebook) backed by automated unit tests.

---

## 3. Background

- **Heterogeneous Computing:** CPUs excel at low-parallelism, branch-heavy, and I/O-bound tasks; accelerators excel at high-arithmetic-intensity parallel kernels.
- **Amdahl's Law:** For a task with parallel fraction $p$ and accelerator-to-CPU speed ratio $R = S_{\text{acc}}/S_{\text{cpu}}$, compute speedup is bounded by $S(p) = \frac{1}{(1-p) + p/R}$.
- **PCIe Transfer & Break-Even Point:** Offloading pays off only when total offload duration ($T_{\text{H2D}} + L_{\text{launch}} + T_{\text{acc\_compute}} + T_{\text{D2H}}$) improves completion time over CPU execution. Tasks below the critical arithmetic intensity ($W/D$) suffer net slowdown if naively offloaded.

---

## 4. System Architecture and Block Diagram

![System Architecture Block Diagram](assets/architecture_block_diagram.png)

The simulator is structured into four architectural stages:
1. **Workload & Config Layer** (`workload.py`, `models.py`): Validates CSV/JSON/synthetic task streams and hardware configurations.
2. **Timing & Scheduler Layer** (`timing.py`, `scheduler.py`): Evaluates per-task timing and selects `CPU` or `ACCEL` based on the active policy.
3. **Hardware Resource Queues** (`engine.py`): Maintains independent clocks `cpu_free_ms`, `link_free_ms`, and `accel_free_ms`.
4. **Analytics & Visualization** (`analysis.py`, `visualization.py`): Generates makespan/utilization KPIs, Gantt timelines, and parameter sensitivity curves.

---

## 5. Timing Model and Scheduling Algorithm

### 5.1 Timing Equations (in milliseconds; $1\text{ GB/s} = 1\text{ MB/ms}$)
- $T_{\text{cpu}} = \frac{W}{S_{\text{cpu}}} \times 1000$
- $T_{\text{tx}}(D) = L_{\text{link}} + \frac{D}{B}$ for $D > 0$ (and $0$ when $D = 0$)
- $T_{\text{acc\_compute}} = \left(\frac{(1-p)W}{S_{\text{cpu}}} + \frac{pW}{S_{\text{acc}}}\right) \times 1000$
- $T_{\text{offload}} = T_{\text{H2D}} + L_{\text{launch}} + T_{\text{acc\_compute}} + T_{\text{D2H}}$

### 5.2 Scheduling Flowchart

![Scheduler Flowchart](assets/scheduler_flowchart.png)

### 5.3 Policies
1. **`always_cpu`**: Baseline sequential execution on CPU.
2. **`always_accel`**: Offloads every task through H2D $\to$ Accel $\to$ D2H.
3. **`cost_based`**: Static threshold offloading iff $T_{\text{offload}} < T_{\text{cpu}}$ and $p > 0$.
4. **`greedy_eft`**: Queue-aware dynamic scheduler comparing predicted finish timestamps on CPU vs. the H2D $\to$ Accel $\to$ D2H pipeline, balancing load concurrently across both devices.

---

## 6. Implementation

Implemented in Python 3.14 (`simulator/` package + `main.py` CLI + `gui.py` Tkinter GUI + `notebooks/interactive_simulator.ipynb`). Full usage instructions and screenshots are documented in [04_Implementation_and_User_Guide.md](04_Implementation_and_User_Guide.md).

---

## 7. Test Cases and Expected vs. Actual Outputs

Hand-verified calculations on `workloads/tiny_hand_verified.csv` ($S_{\text{cpu}}=50$, $S_{\text{acc}}=500$, $B=10\text{ GB/s}$) matched simulator outputs to 6 decimal places:
- `always_cpu`: `35.000 ms` (`1.00x`)
- `always_accel`: `20.960 ms` (`1.67x`)
- `cost_based`: `9.000 ms` (`3.89x`)
- `greedy_eft`: `10.310 ms` (`3.39x`)

Edge cases (`zero data`, `huge data`, `zero ops`, `strictly sequential`, `input-only`) and all **12 automated `unittest` cases** passed (`OK`). See [05_Test_Cases_and_Verification_Outputs.md](05_Test_Cases_and_Verification_Outputs.md) for complete tables.

---

## 8. Results and Performance Analysis

On `workloads/mixed_realistic.json` (10 tasks):
- `always_cpu`: `357.600 ms` (`1.00x`, 100% CPU)
- `always_accel`: `103.089 ms` (`3.47x`, 0% CPU, 62.94% Accel, `37.06%` transfer share)
- `cost_based`: `59.654 ms` (`5.99x`, 43.58% CPU, 82.73% Accel, `17.27%` transfer share)
- `greedy_eft`: **`47.604 ms` (`7.51x`, 99.99% CPU, 83.61% Accel, `16.39%` transfer share)**

On `workloads/cpu_friendly.csv`, `always_accel` degraded performance to **`0.43x` (`54.851 ms` vs. `23.600 ms`)**, whereas `greedy_eft` achieved **`1.69x` (`14.000 ms`)** by co-scheduling across CPU and Accelerator. Bandwidth sweeps ($1\text{–}64\text{ GB/s}$) and accelerator speed sweeps ($100\text{–}2000\text{ GFLOP/s}$) confirm the break-even thresholds and diminishing compute returns as transfer overhead approaches `48.57%` at `2000 GFLOP/s`. Full charts and tables are in [06_Performance_and_Sensitivity_Analysis.md](06_Performance_and_Sensitivity_Analysis.md).

---

## 9. Limitations and Future Work

Key simplifications include absence of host DRAM contention, half-duplex interconnect queueing, no intra-task transfer–compute overlap, no persistent device memory residency, independent tasks (no DAGs), and no power/energy metrics. Planned extensions include DAG-based HEFT scheduling, full-duplex DMA streaming, VRAM caching, and Energy-Delay Product (EDP) modeling. See [07_Limitations_and_Future_Work.md](07_Limitations_and_Future_Work.md).

---

## 10. Conclusion

This project demonstrates quantitatively why heterogeneous scheduling must account for **data movement**, **parallel fraction**, and **queue contention**. Naive offloading can slow workloads down (`0.43x` on CPU-friendly workloads or `0.82x` at `1 GB/s` bandwidth), static cost-based scheduling avoids harmful offloads (`5.99x` on mixed workloads), and queue-aware dynamic scheduling (`greedy_eft`) maximizes concurrent CPU+Accelerator utilization to achieve **`7.51x` speedup**.

---

## 11. Appendix: Source Code, Sample Inputs, and Screenshots

- **Core Simulator Modules:** [models.py](../simulator/models.py), [timing.py](../simulator/timing.py), [engine.py](../simulator/engine.py), [scheduler.py](../simulator/scheduler.py), [workload.py](../simulator/workload.py), [analysis.py](../simulator/analysis.py), [visualization.py](../simulator/visualization.py)
- **Entry Points:** [main.py](../main.py), [gui.py](../gui.py), [interactive_simulator.ipynb](../notebooks/interactive_simulator.ipynb)
- **Sample Workloads:** [tiny_hand_verified.csv](../workloads/tiny_hand_verified.csv), [cpu_friendly.csv](../workloads/cpu_friendly.csv), [accel_friendly.csv](../workloads/accel_friendly.csv), [mixed_realistic.json](../workloads/mixed_realistic.json), [edge_cases.json](../workloads/edge_cases.json)
- **Verification Screenshots:** [screenshot_cli_verification.png](assets/screenshot_cli_verification.png), [screenshot_gui.png](assets/screenshot_gui.png)
