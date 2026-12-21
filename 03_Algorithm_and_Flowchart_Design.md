# Deliverable 03: Algorithm and Flowchart Design

**Project:** Heterogeneous CPU–Accelerator Architecture Simulator  
**Student:** Mehek Kaunain Saba (`26MSDFR040`)  

---

## 1. Scheduler & Timeline Algorithm Flowchart

![Scheduler Flowchart](assets/scheduler_flowchart.png)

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
