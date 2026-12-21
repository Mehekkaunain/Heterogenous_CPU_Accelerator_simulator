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

![Tiny Hand Verified Gantt](assets/tiny_hand_verified_gantt.png)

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
