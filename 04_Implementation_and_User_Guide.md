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
![CLI and Test Suite Verification](assets/screenshot_cli_verification.png)

### 3.2 Interactive Tkinter GUI Screenshot
![Interactive Tkinter GUI](assets/screenshot_gui.png)
