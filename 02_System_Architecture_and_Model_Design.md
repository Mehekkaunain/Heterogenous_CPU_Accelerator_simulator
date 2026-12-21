# Deliverable 02: System Architecture and Model Design

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. System Block Diagram

The simulator is organized as a modular pipeline consisting of workload ingestion, configurable hardware parameters, a policy-driven scheduler and timing engine, three simulated hardware resource queues (CPU, PCIe Interconnect, Accelerator), and a timeline analytics & visualization backend.

![System Architecture Block Diagram](assets/architecture_block_diagram.png)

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
