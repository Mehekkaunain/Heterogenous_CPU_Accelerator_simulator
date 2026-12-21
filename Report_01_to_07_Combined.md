# Deliverable 01: Problem Definition and Theoretical Background

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  
**Domain:** E – Multicore, GPU & Performance Architecture  

---

## 1. Problem Statement

Modern computing platforms—from edge SoCs to cloud servers—rarely rely on a single homogeneous processor. Instead, they combine a general-purpose **Host CPU** (optimized for low-latency control flow, branching, and sequential execution) with one or more specialized **Accelerators** such as GPUs, TPUs, or FPGAs (optimized for high-throughput data-parallel computation).

However, offloading every computational task to an accelerator does **not** automatically improve total execution time (makespan). Before an accelerator can begin execution, input operands must traverse a host–device interconnect (typically **PCIe**), the host must pay a **kernel launch overhead**, and output results must be copied back to host memory. For tasks with small compute volume, heavy data footprints, or low parallelizability, this communication and launch overhead can easily exceed the accelerator's compute speedup, making offloading slower than running directly on the CPU.

The objective of this project is to design and implement a configurable **Python-based Heterogeneous CPU–Accelerator Architecture Simulator** that:
1. Models task workloads with computation volume, bidirectional data sizes, arrival times, and parallelizable fractions.
2. Models execution time on the CPU, transfer latency across the host–device interconnect, and parallel acceleration subject to Amdahl's Law and launch overhead.
3. Implements and compares multiple scheduling policies—from naive baselines to cost-based and queue-aware dynamic schedulers—over a discrete-event timeline.
4. Identifies **offload break-even points** and quantifies system-level makespan, speedup, device utilization, and transfer overhead share across diverse workloads and hardware configurations.

---

## 2. Architectural Background

### 2.1 Why Heterogeneous Computing Exists
- **Host CPU:** Features deep out-of-order pipelines, large multi-level caches, branch predictors, and high single-thread clock speeds. Ideal for OS tasks, I/O parsing, irregular pointer chasing, and control-heavy logic.
- **Accelerator (GPU / Vector Engine):** Dedicates most of its silicon area to thousands of lightweight ALUs/SIMD lanes and high-bandwidth device memory (HBM/GDDR), trading single-thread latency for massive parallel throughput.

### 2.2 Why Data Transfer Overhead Matters
In discrete heterogeneous systems (e.g., CPU + PCIe GPU), host DRAM and accelerator memory occupy separate physical address spaces. Executing a kernel remotely incurs three non-compute penalties:
1. **Host-to-Device (H2D) Transfer:** $T_{\text{H2D}} = L_{\text{link}} + \frac{D_{\text{in}}}{B}$
2. **Kernel Launch Overhead ($L_{\text{launch}}$):** Driver scheduling, command-buffer submission, and synchronization latency.
3. **Device-to-Host (D2H) Transfer:** $T_{\text{D2H}} = L_{\text{link}} + \frac{D_{\text{out}}}{B}$

### 2.3 Amdahl's Law in Heterogeneous Offloading
Not every operation in a task can run in parallel across accelerator cores. If a fraction $p \in [0, 1]$ is parallelizable and $(1 - p)$ is inherently sequential, and the accelerator offers a peak compute ratio $R = S_{\text{acc}} / S_{\text{cpu}}$, Amdahl's Law bounds the effective compute speedup (before transfers) to:
$$S_{\text{compute}}(p) = \frac{1}{(1 - p) + \frac{p}{R}}$$
For example, if $R = 10\times$ ($500$ vs $50$ GFLOP/s) and $p = 0.20$, then $S_{\text{compute}} = \frac{1}{0.80 + 0.02} = 1.22\times$—far below $10\times$, and almost always wiped out by PCIe transfer latency.

### 2.4 Offload Break-Even Point and Arithmetic Intensity
Offloading a standalone task is beneficial only when:
$$T_{\text{H2D}} + L_{\text{launch}} + T_{\text{accel\_compute}} + T_{\text{D2H}} < T_{\text{cpu}}$$
Rearranging for a fully parallel task ($p = 1$) with total data movement $D = D_{\text{in}} + D_{\text{out}}$ gives the minimum **computational work break-even point**:
$$W_{\text{break-even}} = \frac{2 L_{\text{link}} + L_{\text{launch}} + D / B}{\frac{1}{S_{\text{cpu}}} - \frac{1}{S_{\text{acc}}}}$$
Dividing by $D$ connects directly to **Arithmetic Intensity** ($\text{AI} = W / D$, in GFLOP/MB): tasks with high arithmetic intensity (e.g., dense matrix multiply, convolutions, transformers) cross the break-even threshold easily, whereas memory/I/O-bound tasks (e.g., log scanning, compression, hash joins) belong on the CPU.

---

# Deliverable 02: System Architecture and Model Design

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. System Block Diagram

The simulator is organized as a modular pipeline consisting of workload ingestion, configurable hardware parameters, a policy-driven scheduler and timing engine, three simulated hardware resource queues (CPU, PCIe Interconnect, Accelerator), and a timeline analytics & visualization backend.

![System Architecture Block Diagram](deliverables/assets/architecture_block_diagram.png)

### Component Responsibilities

| Component | Module | Responsibility |
|---|---|---|
| **Workload Input** | `simulator/workload.py` | Parses CSV/JSON task descriptions or generates reproducible synthetic workloads (`mixed`, `cpu_heavy`, `accel_heavy`). |
| **Hardware Config** | `simulator/models.py` | Stores validated hardware parameters: `cpu_speed_gflops`, `accel_speed_gflops`, `bandwidth_gbps`, `link_latency_ms`, `launch_overhead_ms`, and `use_amdahl`. |
| **Timing Model** | `simulator/timing.py` | Evaluates analytical CPU execution time, Amdahl-aware accelerator execution time, H2D/D2H transfer times, arithmetic intensity, and analytical break-even points. |
| **Scheduler** | `simulator/scheduler.py` | Implements four allocation policies: `always_cpu`, `always_accel`, `cost_based`, and `greedy_eft`. |
| **Timeline Engine** | `simulator/engine.py` | Simulates concurrent execution across `cpu_free_ms`, `link_free_ms`, and `accel_free_ms` clocks and accumulates per-task traces and KPIs. |
| **Analytics & Plots** | `simulator/analysis.py`, `visualization.py` | Computes policy comparisons, bandwidth/speed sweeps, break-even bandwidths, Gantt timelines, and sensitivity curves. |

---

## 2. Task and Hardware Models

### 2.1 Task Representation (`Task`)
Each task $i$ is defined by the tuple:
- `task_id`: Unique string identifier (e.g., `T1`)
- `operations_gflop` ($W_i \ge 0$): Total computational work in GFLOPs
- `data_in_mb` ($D_{\text{in}, i} \ge 0$): Host-to-device input payload in MB
- `data_out_mb` ($D_{\text{out}, i} \ge 0$): Device-to-host output payload in MB
- `parallel_fraction` ($p_i \in [0, 1]$): Parallelizable fraction for Amdahl scaling
- `arrival_ms` ($a_i \ge 0$): Task arrival timestamp in milliseconds

### 2.2 Default Baseline Hardware Configuration (`HardwareConfig`)

| Parameter | Symbol | Default Value | Physical Basis |
|---|---|---:|---|
| CPU Peak Speed | $S_{\text{cpu}}$ | `50.0` GFLOP/s | Typical multi-core host CPU effective FP32 throughput |
| Accelerator Peak Speed | $S_{\text{acc}}$ | `500.0` GFLOP/s | $10\times$ compute advantage over CPU |
| Interconnect Bandwidth | $B$ | `10.0` GB/s | Realistic sustained PCIe Gen3 x16 DMA throughput |
| Link Latency | $L_{\text{link}}$ | `0.05` ms | DMA setup / PCIe round-trip initiation latency |
| Kernel Launch Overhead | $L_{\text{launch}}$ | `0.05` ms | GPU driver / command queue launch delay |
| Amdahl Modeling | `use_amdahl` | `True` | Applies $p_i$ split on accelerator |

---

## 3. Mathematical Timing Equations

All simulator durations are expressed in **milliseconds (ms)**. Note the unit identity for decimal gigabytes/megabytes ($1\text{ GB/s} = 1000\text{ MB/s} = 1\text{ MB/ms}$):
$$\frac{D\text{ (MB)}}{B\text{ (GB/s)}} = \frac{D \times 10^{-3}\text{ GB}}{B\text{ GB/s}} = \frac{D}{B}\times 10^{-3}\text{ s} = \frac{D}{B}\text{ ms}$$

1. **CPU Execution Time:**
   $$T_{\text{cpu}}(i) = \begin{cases} 0 & \text{if } W_i = 0 \\ \frac{W_i}{S_{\text{cpu}}} \times 1000 & \text{otherwise} \end{cases}$$

2. **Transfer Time (H2D and D2H):**
   $$T_{\text{tx}}(D) = \begin{cases} 0 & \text{if } D = 0 \\ L_{\text{link}} + \frac{D}{B} & \text{if } D > 0 \end{cases}$$
   Thus $T_{\text{H2D}}(i) = T_{\text{tx}}(D_{\text{in},i})$ and $T_{\text{D2H}}(i) = T_{\text{tx}}(D_{\text{out},i})$.

3. **Accelerator Compute Time (Amdahl-Aware):**
   $$T_{\text{acc\_compute}}(i) = \left(\frac{(1 - p_i) W_i}{S_{\text{cpu}}} + \frac{p_i W_i}{S_{\text{acc}}}\right) \times 1000$$
   When $p_i = 1.0$ (or `use_amdahl=False`), this reduces to $\frac{W_i}{S_{\text{acc}}} \times 1000$.

4. **Standalone Offload Total:**
   $$T_{\text{offload}}(i) = T_{\text{H2D}}(i) + L_{\text{launch}} + T_{\text{acc\_compute}}(i) + T_{\text{D2H}}(i)$$
   (where $L_{\text{launch}} = 0$ if $W_i = 0$).

5. **System Performance Metrics:**
   - **Makespan:** $M = \max_i (\text{finish}_i)$
   - **Speedup vs. CPU:** $\text{Speedup} = \frac{M_{\text{always\_cpu}}}{M_{\text{policy}}}$
   - **Device Utilization:** $U_{\text{dev}} = \frac{\text{Busy}_{\text{dev}}}{M} \times 100\%$ for $\text{dev} \in \{\text{CPU}, \text{ACCEL}, \text{Link}\}$
   - **Transfer Overhead Share:** $\frac{\sum (T_{\text{H2D}} + T_{\text{D2H}})}{\sum (T_{\text{H2D}} + L_{\text{launch}} + T_{\text{acc\_compute}} + T_{\text{D2H}})} \times 100\%$

---

# Deliverable 03: Algorithm and Flowchart Design

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. Scheduler & Timeline Algorithm Flowchart

![Scheduler Flowchart](deliverables/assets/scheduler_flowchart.png)

---

## 2. Scheduling Policies Implemented

| Policy Name | Strategy Type | Decision Rule | Architectural Purpose |
|---|---|---|---|
| `always_cpu` | Homogeneous Baseline | Always assign `CPU` | Reference baseline ($1.0\times$ speedup); measures unaccelerated runtime. |
| `always_accel` | Naive Offloading | Always assign `ACCEL` | Demonstrates when PCIe transfer and launch overheads degrade performance. |
| `cost_based` | Static Break-Even | Assign `ACCEL` iff $T_{\text{offload}}(i) < T_{\text{cpu}}(i)$ and $p_i > 0$ | Filters out data-heavy or sequential tasks that lose to CPU even in isolation. |
| `greedy_eft` | Dynamic Queue-Aware | Predict finish time on CPU vs. Accel (including `cpu_free`, `accel_free`, `link_free`) and choose minimum | Balances load dynamically across both processors, maximizing concurrent utilization. |

---

## 3. Discrete-Event Timeline Pseudocode

Unlike static summation models, `SimulatorEngine` tracks three independent resource clocks (`cpu_free_ms`, `accel_free_ms`, `link_free_ms`), allowing the Host CPU and Accelerator to execute concurrently and allowing PCIe DMA transfers to pipeline with compute on other tasks.

```text
ALGORITHM SimulateWorkload(tasks, config, policy_fn):
  1. Sort tasks stably by (arrival_ms, original_index)
  2. Initialize cpu_free ← 0, accel_free ← 0, link_free ← 0
  3. FOR each task t in tasks:
       timing ← ComputeTimingBreakdown(t, config)
       device ← policy_fn(t, timing, cpu_free, accel_free, link_free)

       IF device == "CPU":
           start  ← max(t.arrival_ms, cpu_free)
           finish ← start + timing.cpu_ms
           cpu_free ← finish
           cpu_busy += timing.cpu_ms
       ELSE:  // device == "ACCEL"
           // Stage 1: H2D DMA Transfer on PCIe Link
           IF timing.h2d_ms > 0:
               h2d_start ← max(t.arrival_ms, link_free)
               h2d_end   ← h2d_start + timing.h2d_ms
               link_tmp  ← h2d_end
           ELSE:
               h2d_start ← h2d_end ← t.arrival_ms
               link_tmp  ← link_free

           // Stage 2: Kernel Launch + Parallel Compute on Accelerator
           exec_start ← max(h2d_end, accel_free)
           exec_end   ← exec_start + timing.launch_ms + timing.accel_compute_ms

           // Stage 3: D2H DMA Transfer on PCIe Link
           IF timing.d2h_ms > 0:
               d2h_start ← max(exec_end, link_tmp)
               d2h_end   ← d2h_start + timing.d2h_ms
               link_free ← d2h_end
           ELSE:
               d2h_start ← d2h_end ← exec_end
               link_free ← link_tmp

           accel_free ← exec_end
           accel_busy += (timing.launch_ms + timing.accel_compute_ms)
           link_busy  += (timing.h2d_ms + timing.d2h_ms)

       Record ScheduledTask trace
  4. makespan ← max(trace.finish_ms for trace in schedule)
  5. Return SimulationResult(makespan, utilizations, transfer_share, schedule)
```

### Key Behavioral Insight: `cost_based` vs. `greedy_eft`
- **`cost_based`** makes an **isolated per-task decision**: if $T_{\text{offload}} < T_{\text{cpu}}$, it offloads regardless of how crowded the Accelerator queue is. When interconnect bandwidth becomes very high (e.g., 48–64 GB/s), `cost_based` offloads almost everything and leaves the CPU idle, creating a queue bottleneck on the Accelerator.
- **`greedy_eft`** checks the actual **predicted completion timestamp** on both devices (`preview_cpu_finish` vs. `preview_accel_timeline`). When the Accelerator queue is busy and the CPU is idle, `greedy_eft` keeps borderline tasks on the CPU so both processors finish together.
- *Trade-off:* Because `greedy_eft` makes irrevocable online choices without lookahead, an early borderline task placed on an idle resource can occasionally delay a massive subsequent task (demonstrated explicitly in our hand-verified `tiny_hand_verified.csv` test case).

---

# Deliverable 04: Implementation, User Guide, and Simulation Screenshots

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. Implementation Stack & Directory Layout

- **Language:** Python 3.14.7
- **Dependencies:** `matplotlib`, `pandas`, `numpy`, `tabulate`, `pillow`, `tkinter` (standard library), `unittest` (standard library)

```text
heterogeneous_cpu_accelerator_simulator/
├── main.py                      # CLI & interactive terminal runner
├── gui.py                       # Interactive Tkinter GUI with live sliders & Gantt canvas
├── simulator/
│   ├── __init__.py              # Public package exports
│   ├── models.py                # Task, HardwareConfig, ScheduledTask, SimulationResult
│   ├── timing.py                # Timing equations, Amdahl scaling, break-even solver
│   ├── engine.py                # Discrete-event timeline simulation engine
│   ├── scheduler.py             # always_cpu, always_accel, cost_based, greedy_eft
│   ├── workload.py              # CSV/JSON loader & synthetic workload generator
│   ├── analysis.py              # Sweeps (bandwidth, speed) & break-even bandwidth finder
│   └── visualization.py         # Gantt charts, bar comparisons, sensitivity & diagrams
├── workloads/                   # 5 sample CSV/JSON workloads
├── tests/                       # 12 automated unit tests
├── notebooks/
│   └── interactive_simulator.ipynb
└── deliverables/                # Ordered deliverable documents & generated assets
```

---

## 2. How to Run the Simulator

### 2.1 Run Automated Unit & Verification Tests
```powershell
python -m unittest discover -s tests -v
```

### 2.2 Run CLI Simulation & Sensitivity Sweeps
```powershell
# Default realistic mixed workload with sensitivity sweeps and diagrams
python main.py --workload workloads/mixed_realistic.json --sweep --diagrams

# Custom hardware parameters (e.g., slow PCIe Gen2 2 GB/s link, faster 1000 GFLOP/s GPU)
python main.py --workload workloads/mixed_realistic.json --cpu-speed 50 --accel-speed 1000 --bandwidth 2.0

# Synthetic workload mode
python main.py --synthetic mixed --num-tasks 16 --seed 42 --sweep

# Interactive CLI prompt wizard
python main.py --interactive
```

### 2.3 Launch Interactive Desktop GUI
```powershell
python gui.py
```
The GUI provides real-time sliders for **CPU Speed**, **Accelerator Speed**, **Bandwidth**, **Link Latency**, and **Launch Overhead**, an **Amdahl toggle**, workload file/synthetic selectors, a live KPI summary table, and a 4-policy **Gantt Timeline Canvas**.

### 2.4 Open Interactive Jupyter Notebook
Open [interactive_simulator.ipynb](../notebooks/interactive_simulator.ipynb) in VS Code or JupyterLab.

---

## 3. Verified Simulation Screenshots

### 3.1 CLI Execution & Unit Test Verification Screenshot
![CLI and Test Suite Verification](deliverables/assets/screenshot_cli_verification.png)

### 3.2 Interactive Tkinter GUI Screenshot
![Interactive Tkinter GUI](deliverables/assets/screenshot_gui.png)

---

# Deliverable 05: Test Cases, Hand Verification, and Expected vs. Actual Outputs

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. Baseline Hardware Parameters for Verification

- $S_{\text{cpu}} = 50.0\text{ GFLOP/s}$
- $S_{\text{acc}} = 500.0\text{ GFLOP/s}$
- $B = 10.0\text{ GB/s}$ ($10\text{ MB/ms}$)
- $L_{\text{link}} = 0.05\text{ ms}$, $L_{\text{launch}} = 0.05\text{ ms}$, `use_amdahl = True`

---

## 2. Test Case 1: Hand-Verified Tiny Workload (`workloads/tiny_hand_verified.csv`)

### 2.1 Hand Calculations (Per Task)

| Task | Ops (GF) | In / Out (MB) | $p$ | Expected $T_{\text{cpu}}$ | Expected $T_{\text{H2D}} + T_{\text{D2H}}$ | Expected $T_{\text{acc\_compute}} + L_{\text{launch}}$ | Expected $T_{\text{offload}}$ | Expected Choice |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **T1** (`Dense_MatMul`) | 0.50 | 5.0 / 5.0 | 1.00 | $\frac{0.5}{50}\times 1000 = 10.00\text{ ms}$ | $(0.05 + 0.5) \times 2 = 1.10\text{ ms}$ | $\frac{0.5}{500}\times 1000 + 0.05 = 1.05\text{ ms}$ | `2.150 ms` | **ACCEL** |
| **T2** (`Data_Heavy_Scan`) | 0.25 | 50.0 / 50.0 | 1.00 | $\frac{0.25}{50}\times 1000 = 5.00\text{ ms}$ | $(0.05 + 5.0) \times 2 = 10.10\text{ ms}$ | $\frac{0.25}{500}\times 1000 + 0.05 = 0.55\text{ ms}$ | `10.650 ms` | **CPU** |
| **T3** (`Sequential_Parser`) | 0.20 | 2.0 / 2.0 | 0.10 | $\frac{0.2}{50}\times 1000 = 4.00\text{ ms}$ | $(0.05 + 0.2) \times 2 = 0.50\text{ ms}$ | $(0.9\cdot 4.0 + 0.1\cdot 0.4) + 0.05 = 3.69\text{ ms}$ | `4.190 ms` | **CPU** |
| **T4** (`Conv2D_Layer`) | 0.80 | 10.0 / 5.0 | 0.95 | $\frac{0.8}{50}\times 1000 = 16.00\text{ ms}$ | $1.05 + 0.55 = 1.60\text{ ms}$ | $(0.05\cdot 16 + 0.95\cdot 1.6) + 0.05 = 2.37\text{ ms}$ | `3.970 ms` | **ACCEL** |

### 2.2 Expected vs. Actual Timeline Makespans

| Policy | Hand-Worked Schedule Trace | Expected Makespan | Actual Simulator Makespan | Match? |
|---|---|---:|---:|---|
| `always_cpu` | CPU runs T1(10) + T2(5) + T3(4) + T4(16) | `35.000 ms` | `35.000 ms` | Exact |
| `always_accel` | Link+Accel chain: 2.15 + 10.65 + 4.19 + 3.97 | `20.960 ms` | `20.960 ms` | Exact |
| `cost_based` | CPU: T2(5) + T3(4) = 9.00 ms; Accel: T1(2.15) + T4(3.97) = 6.12 ms | `9.000 ms` | `9.000 ms` | Exact |
| `greedy_eft` | T1→Accel(2.15), T2→CPU(5.00), T3→Accel(2.15+4.19=6.34 < 9.00), T4→Accel(6.34+3.97=10.31) | `10.310 ms` | `10.310 ms` | Exact |

![Tiny Hand Verified Gantt](deliverables/assets/tiny_hand_verified_gantt.png)

---

## 3. Test Case 2: Edge Cases (`workloads/edge_cases.json`)

| ID | Scenario | Ops (GF) | In / Out (MB) | $p$ | Expected CPU (ms) | Actual Offload (ms) | Static Choice | Verification Note |
|---|---|---:|---:|---:|---:|---:|---|---|
| **E1** | `Zero_Data_Compute` | 1.0 | 0.0 / 0.0 | 1.00 | 20.00 | 2.05 | `ACCEL` | Zero H2D/D2H latency incurred (`Tx = 0.0`) |
| **E2** | `Huge_Data_Tiny_Ops` | 0.1 | 500.0 / 500.0 | 1.00 | 2.00 | 100.35 | `CPU` | Massive transfer (`100.1 ms`) forces CPU |
| **E3** | `Zero_Ops_Noop` | 0.0 | 0.0 / 0.0 | 1.00 | 0.00 | 0.00 | `CPU` | No launch overhead for zero-op no-op |
| **E4** | `Strictly_Sequential` | 1.0 | 5.0 / 5.0 | 0.00 | 20.00 | 21.15 | `CPU` | $p=0 \implies$ zero accelerator compute gain |
| **E5** | `Input_Only_Zero_Out` | 2.0 | 10.0 / 0.0 | 0.95 | 40.00 | 6.90 | `ACCEL` | Only H2D (`1.05 ms`) incurred; D2H = `0.0 ms` |

**Edge Case Policy Summary:**
- `always_cpu`: `82.000 ms` (`1.00x`)
- `always_accel`: `128.400 ms` (`0.64x` — **slowdown!** Transfer share = `78.38%`)
- `cost_based` & `greedy_eft`: `22.000 ms` (**`3.73x` speedup**)

---

## 4. Automated Unit Test Suite Results (`python -m unittest discover -s tests -v`)

All **12 unit tests** across 3 test modules executed in `0.031s–0.055s` with **12/12 passing (`OK`)**:
- `test_timing_and_models.py` (5 tests): Parallel timing, Amdahl sequential scaling, zero-data/zero-ops edge cases, analytical break-even verification, invalid input validation.
- `test_schedulers.py` (4 tests): Hand-verified makespans for all 4 policies, CPU-friendly offload avoidance, Accel-friendly speedup, and edge cases.
- `test_analysis.py` (3 tests): CSV/JSON round-trip serialization, monotonic bandwidth/speed sweeps, and binary-search break-even bandwidth convergence.

---

# Deliverable 06: Performance and Sensitivity Analysis

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. Cross-Workload Performance Comparison

All experiments below use the baseline hardware config ($S_{\text{cpu}} = 50\text{ GFLOP/s}$, $S_{\text{acc}} = 500\text{ GFLOP/s}$, $B = 10\text{ GB/s}$, $L_{\text{link}} = 0.05\text{ ms}$, $L_{\text{launch}} = 0.05\text{ ms}$).

### 1.1 Realistic Mixed Workload (`workloads/mixed_realistic.json`, 10 Tasks)

| Policy | Makespan (ms) | Speedup vs. CPU | CPU Tasks | Accel Tasks | CPU Util (%) | Accel Util (%) | Link Util (%) | Transfer Share (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `always_cpu` | 357.600 | 1.00x | 10 | 0 | 100.00% | 0.00% | 0.00% | 0.00% |
| `always_accel` | 103.089 | 3.47x | 0 | 10 | 0.00% | 62.94% | 37.06% | 37.06% |
| `cost_based` | 59.654 | 5.99x | 4 | 6 | 43.58% | 82.73% | 17.27% | 17.27% |
| `greedy_eft` | **47.604** | **7.51x** | 6 | 4 | **99.99%** | **83.61%** | 16.39% | 16.39% |

![Mixed Realistic Gantt](deliverables/assets/mixed_realistic_gantt.png)

![Mixed Realistic Policy Comparison](deliverables/assets/mixed_realistic_comparison.png)

**Interpretation:**
- Naive offloading (`always_accel`) spends `38.20 ms` moving data over PCIe (**`37.06%`** of total offload work) and leaves the CPU idle.
- Static `cost_based` keeps 4 data-heavy/sequential tasks (`T1`, `T3`, `T5`, `T9`) on the CPU, slashing transfer overhead to `10.30 ms` and boosting speedup to `5.99x`.
- Dynamic `greedy_eft` additionally keeps `T6` and `T10` on the CPU while the Accelerator executes `T2`, `T4`, `T7`, `T8`, achieving **99.99% CPU utilization + 83.61% Accelerator utilization concurrently** for a **`7.51x` speedup**.

---

### 1.2 Workload Extremes: CPU-Friendly vs. Accelerator-Friendly

| Workload | Policy | Makespan (ms) | Speedup | Transfer (ms) | Key Takeaway |
|---|---|---:|---:|---:|---|
| `cpu_friendly.csv` | `always_cpu` | 23.600 | 1.00x | 0.00 | Baseline |
| `cpu_friendly.csv` | `always_accel` | 54.851 | **0.43x** | 36.00 | **2.3x slower!** Transfer share = `65.63%`; break-even BW = `85.32 GB/s` |
| `cpu_friendly.csv` | `cost_based` | 23.600 | 1.00x | 0.00 | Correctly avoids all offloads (`0/6` offloaded) |
| `cpu_friendly.csv` | `greedy_eft` | **14.000** | **1.69x** | 4.60 | Concurrent execution across CPU (4) & Accel (2) cuts makespan by 40.7% |
| `accel_friendly.csv` | `always_cpu` | 684.000 | 1.00x | 0.00 | CPU heavily bottlenecked on parallel compute |
| `accel_friendly.csv` | `always_accel` / `cost_based` / `greedy_eft` | **93.100** | **7.35x** | 10.00 | High arithmetic intensity; transfer is only `10.74%`; break-even BW = `0.25 GB/s` |

![CPU Friendly Gantt](deliverables/assets/cpu_friendly_gantt.png)

![Accel Friendly Gantt](deliverables/assets/accel_friendly_gantt.png)

---

## 2. Sensitivity Analysis (`mixed_realistic.json`)

### 2.1 Interconnect Bandwidth Sweep ($1\text{ GB/s} \to 64\text{ GB/s}$)

![Bandwidth Sensitivity](deliverables/assets/mixed_realistic_sensitivity_bandwidth.png)

| Bandwidth (GB/s) | `always_accel` (ms / Speedup) | `cost_based` (ms / Speedup) | `greedy_eft` (ms / Speedup) | Architectural Observation |
|---:|---|---|---|---|
| `1.0` | 437.89 ms (`0.82x`) | 114.20 ms (`3.13x`) | 101.74 ms (`3.52x`) | Below `1.2752 GB/s` break-even: `always_accel` is **slower than CPU** |
| `2.0` | 251.89 ms (`1.42x`) | 94.01 ms (`3.80x`) | 77.20 ms (`4.63x`) | Above break-even; transfer still dominates `always_accel` (`74.24%`) |
| `8.0` | 112.39 ms (`3.18x`) | 62.08 ms (`5.76x`) | 49.45 ms (`7.23x`) | Rapid gains as PCIe link saturation eases |
| `16.0` | 89.14 ms (`4.01x`) | 56.02 ms (`6.38x`) | 47.60 ms (`7.51x`) | Sweet spot for static `cost_based` |
| `32.0` | 77.51 ms (`4.61x`) | 71.05 ms (`5.03x`) | 49.61 ms (`7.21x`) | **Queue-congestion anomaly:** high BW makes `cost_based` offload `9/10` tasks, starving the CPU (`8.44%` util) and hurting makespan! |
| `64.0` | 71.70 ms (`4.99x`) | 71.70 ms (`4.99x`) | **47.36 ms (`7.55x`)** | `greedy_eft` stays fast by utilizing both devices (`83.6%` CPU, `94.2%` Accel) |

**Workload Break-Even Bandwidth (`always_accel` < `always_cpu`):** `1.2752 GB/s` for `mixed_realistic.json`, `4.7884 GB/s` for `tiny_hand_verified.csv`, `85.3218 GB/s` for `cpu_friendly.csv`, and `0.25 GB/s` for `accel_friendly.csv`.

---

### 2.2 Accelerator Speed Sweep ($100\text{ GFLOP/s} \to 2000\text{ GFLOP/s}$)

![Accel Speed Sensitivity](deliverables/assets/mixed_realistic_sensitivity_accel_speed.png)

| Accel Speed (GFLOP/s) | `always_accel` (ms / Speedup) | `cost_based` (ms / Speedup) | `greedy_eft` (ms / Speedup) | Transfer Share (`always_accel`) |
|---:|---|---|---|---:|
| `100` ($2\times$ CPU) | 233.41 ms (`1.53x`) | 181.63 ms (`1.97x`) | 134.67 ms (`2.66x`) | 16.37% |
| `500` ($10\times$ CPU) | 103.09 ms (`3.47x`) | 59.65 ms (`5.99x`) | 47.60 ms (`7.51x`) | 37.06% |
| `1000` ($20\times$ CPU) | 86.80 ms (`4.12x`) | 43.96 ms (`8.14x`) | 43.96 ms (`8.14x`) | 44.01% |
| `2000` ($40\times$ CPU) | 78.65 ms (`4.55x`) | 36.11 ms (`9.90x`) | 38.35 ms (`9.32x`) | **48.57%** |

**Key Insight (Diminishing Returns & Interconnect Bottleneck):** Increasing accelerator speed by $20\times$ (from `100` to `2000` GFLOP/s) improves `always_accel` speedup from `1.53x` to only `4.55x` because fixed PCIe transfer time (`38.2 ms`) grows from `16.37%` to **`48.57%`** of total offload time—an exact manifestation of Amdahl's Law applied to communication overhead.

---

# Deliverable 07: Limitations and Future Work

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. Current Model Limitations

While the simulator accurately captures analytical compute times, Amdahl scaling, PCIe transfer latencies, and multi-resource timeline queueing, several real-world hardware effects are abstracted for clarity and tractability:

1. **No Host Memory / Cache Contention:** The CPU and PCIe DMA engine share host DRAM channels in real systems. Concurrent CPU memory-intensive tasks and heavy DMA transfers can reduce effective memory and PCIe bandwidth.
2. **Half-Duplex Shared Interconnect Queue:** The current interconnect model treats H2D and D2H DMA as a single shared link clock (`link_free_ms`). Real PCIe is full-duplex (separate TX/RX lanes), although shared root-complex arbitration can still cause contention.
3. **No Per-Task Transfer–Compute Overlap (Double Buffering):** Within a single task, execution begins strictly after full H2D transfer completes (`exec_start >= h2d_end`). Modern CUDA streams / asynchronous DMA overlap tiled H2D transfers with kernel execution (pipelining across different tasks *is* modeled, however, since Task $i+1$'s H2D can overlap with Task $i$'s compute).
4. **No Persistent Device Data Caching:** Each offloaded task transfers its inputs and outputs independently (`data_in_mb` and `data_out_mb`). Multi-kernel pipelines (e.g., neural network layers) often keep intermediate tensors resident in accelerator HBM/VRAM across consecutive kernels.
5. **Independent Tasks (No DAG Dependencies):** Tasks are modeled as independent arrivals without explicit producer–consumer Directed Acyclic Graph (DAG) edges.
6. **No Power, Thermal, or Energy Modelling:** Performance is evaluated purely via makespan, speedup, and utilization without tracking Joules/task, Thermal Design Power (TDP), or Energy-Delay Product (EDP).
7. **Single CPU Queue & Single Accelerator:** Models one logical host CPU stream and one accelerator device rather than multi-core CPU thread pools or multi-GPU clusters.

---

## 2. Proposed Future Extensions

1. **DAG-Aware HEFT Scheduler:** Add task dependency graphs (`parent_ids`) and rank tasks by upward rank ($\text{rank}_u$) to implement full Heterogeneous Earliest Finish Time (HEFT) scheduling with lookahead—eliminating the greedy local-optimum penalty seen in `tiny_hand_verified.csv`.
2. **Full-Duplex PCIe & Streamed Transfer Overlap:** Separate `h2d_link_free_ms` and `d2h_link_free_ms` clocks and add a chunking/streaming overlap factor $\alpha \in [0, 1]$.
3. **Device Memory Residency Cache:** Track active tensor IDs in simulated GPU VRAM to skip redundant H2D transfers when consecutive kernels share outputs/inputs.
4. **Energy & EDP Modelling:** Add idle/active power parameters ($P_{\text{cpu,idle}}$, $P_{\text{cpu,active}}$, $P_{\text{acc,active}}$, $P_{\text{link}}$) to optimize **Energy-Delay Product** alongside makespan.
5. **Unified Memory / CXL Mode:** Model coherent shared memory (e.g., Apple Silicon / Grace Hopper NVLink-C2C / CXL 3.0) where zero-copy access replaces explicit H2D/D2H copies.
