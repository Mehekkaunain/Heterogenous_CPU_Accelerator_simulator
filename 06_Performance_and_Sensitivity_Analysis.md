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

![Mixed Realistic Gantt](assets/mixed_realistic_gantt.png)

![Mixed Realistic Policy Comparison](assets/mixed_realistic_comparison.png)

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

![CPU Friendly Gantt](assets/cpu_friendly_gantt.png)

![Accel Friendly Gantt](assets/accel_friendly_gantt.png)

---

## 2. Sensitivity Analysis (`mixed_realistic.json`)

### 2.1 Interconnect Bandwidth Sweep ($1\text{ GB/s} \to 64\text{ GB/s}$)

![Bandwidth Sensitivity](assets/mixed_realistic_sensitivity_bandwidth.png)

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

![Accel Speed Sensitivity](assets/mixed_realistic_sensitivity_accel_speed.png)

| Accel Speed (GFLOP/s) | `always_accel` (ms / Speedup) | `cost_based` (ms / Speedup) | `greedy_eft` (ms / Speedup) | Transfer Share (`always_accel`) |
|---:|---|---|---|---:|
| `100` ($2\times$ CPU) | 233.41 ms (`1.53x`) | 181.63 ms (`1.97x`) | 134.67 ms (`2.66x`) | 16.37% |
| `500` ($10\times$ CPU) | 103.09 ms (`3.47x`) | 59.65 ms (`5.99x`) | 47.60 ms (`7.51x`) | 37.06% |
| `1000` ($20\times$ CPU) | 86.80 ms (`4.12x`) | 43.96 ms (`8.14x`) | 43.96 ms (`8.14x`) | 44.01% |
| `2000` ($40\times$ CPU) | 78.65 ms (`4.55x`) | 36.11 ms (`9.90x`) | 38.35 ms (`9.32x`) | **48.57%** |

**Key Insight (Diminishing Returns & Interconnect Bottleneck):** Increasing accelerator speed by $20\times$ (from `100` to `2000` GFLOP/s) improves `always_accel` speedup from `1.53x` to only `4.55x` because fixed PCIe transfer time (`38.2 ms`) grows from `16.37%` to **`48.57%`** of total offload time—an exact manifestation of Amdahl's Law applied to communication overhead.
