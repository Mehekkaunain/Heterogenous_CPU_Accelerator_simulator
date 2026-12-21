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
