"""Workload loaders (CSV/JSON), exporters, and synthetic workload generators."""

if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "simulator"

import csv
import json
import random
from pathlib import Path
from typing import List, Literal, Sequence

from .models import Task


def load_workload(path: str | Path) -> List[Task]:
    """Load tasks from a .csv or .json workload file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Workload file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return _load_csv(file_path)
    if suffix == ".json":
        return _load_json(file_path)
    raise ValueError(f"Unsupported workload file format '{suffix}'. Use .csv or .json.")


def _load_csv(file_path: Path) -> List[Task]:
    tasks: List[Task] = []
    with file_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for idx, row in enumerate(reader, start=1):
            data_in = float(row.get("data_in_mb", row.get("data_mb", 0.0)))
            data_out = float(row.get("data_out_mb", row.get("data_mb", 0.0)))
            tasks.append(
                Task(
                    task_id=str(row.get("task_id") or f"T{idx}"),
                    name=str(row.get("name", "")),
                    operations_gflop=float(row["operations_gflop"]),
                    data_in_mb=data_in,
                    data_out_mb=data_out,
                    parallel_fraction=float(row.get("parallel_fraction", 1.0)),
                    arrival_ms=float(row.get("arrival_ms", 0.0)),
                )
            )
    return tasks


def _load_json(file_path: Path) -> List[Task]:
    with file_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    items = payload["tasks"] if isinstance(payload, dict) else payload
    tasks: List[Task] = []
    for idx, item in enumerate(items, start=1):
        data_in = float(item.get("data_in_mb", item.get("data_mb", 0.0)))
        data_out = float(item.get("data_out_mb", item.get("data_mb", 0.0)))
        tasks.append(
            Task(
                task_id=str(item.get("task_id") or f"T{idx}"),
                name=str(item.get("name", "")),
                operations_gflop=float(item["operations_gflop"]),
                data_in_mb=data_in,
                data_out_mb=data_out,
                parallel_fraction=float(item.get("parallel_fraction", 1.0)),
                arrival_ms=float(item.get("arrival_ms", 0.0)),
            )
        )
    return tasks


def save_workload(tasks: Sequence[Task], path: str | Path) -> None:
    """Save tasks to a .csv or .json file."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = file_path.suffix.lower()

    if suffix == ".csv":
        fieldnames = [
            "task_id",
            "name",
            "operations_gflop",
            "data_in_mb",
            "data_out_mb",
            "parallel_fraction",
            "arrival_ms",
        ]
        with file_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for task in tasks:
                writer.writerow(
                    {
                        "task_id": task.task_id,
                        "name": task.name,
                        "operations_gflop": task.operations_gflop,
                        "data_in_mb": task.data_in_mb,
                        "data_out_mb": task.data_out_mb,
                        "parallel_fraction": task.parallel_fraction,
                        "arrival_ms": task.arrival_ms,
                    }
                )
    elif suffix == ".json":
        data = {
            "tasks": [
                {
                    "task_id": t.task_id,
                    "name": t.name,
                    "operations_gflop": t.operations_gflop,
                    "data_in_mb": t.data_in_mb,
                    "data_out_mb": t.data_out_mb,
                    "parallel_fraction": t.parallel_fraction,
                    "arrival_ms": t.arrival_ms,
                }
                for t in tasks
            ]
        }
        with file_path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
    else:
        raise ValueError(f"Unsupported workload file format '{suffix}'. Use .csv or .json.")


def generate_synthetic_workload(
    num_tasks: int = 12,
    profile: Literal["mixed", "cpu_heavy", "accel_heavy"] = "mixed",
    seed: int = 42,
) -> List[Task]:
    """Generate a reproducible synthetic workload with realistic compute/data distributions."""
    rng = random.Random(seed)
    tasks: List[Task] = []

    for i in range(1, num_tasks + 1):
        if profile == "cpu_heavy":
            ops = round(rng.uniform(0.5, 8.0), 2)
            data_in = round(rng.uniform(20.0, 150.0), 2)
            data_out = round(rng.uniform(10.0, 80.0), 2)
            p_frac = round(rng.uniform(0.1, 0.55), 2)
        elif profile == "accel_heavy":
            ops = round(rng.uniform(40.0, 250.0), 2)
            data_in = round(rng.uniform(2.0, 30.0), 2)
            data_out = round(rng.uniform(1.0, 15.0), 2)
            p_frac = round(rng.uniform(0.88, 0.99), 2)
        else:  # mixed
            is_parallel = (i % 2 == 0)
            if is_parallel:
                ops = round(rng.uniform(30.0, 200.0), 2)
                data_in = round(rng.uniform(4.0, 40.0), 2)
                data_out = round(rng.uniform(2.0, 20.0), 2)
                p_frac = round(rng.uniform(0.85, 0.99), 2)
            else:
                ops = round(rng.uniform(1.0, 12.0), 2)
                data_in = round(rng.uniform(25.0, 140.0), 2)
                data_out = round(rng.uniform(15.0, 90.0), 2)
                p_frac = round(rng.uniform(0.15, 0.6), 2)

        tasks.append(
            Task(
                task_id=f"T{i}",
                name=f"Synthetic_{profile}_{i}",
                operations_gflop=ops,
                data_in_mb=data_in,
                data_out_mb=data_out,
                parallel_fraction=p_frac,
                arrival_ms=0.0,
            )
        )
    return tasks
