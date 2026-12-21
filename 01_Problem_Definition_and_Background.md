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
