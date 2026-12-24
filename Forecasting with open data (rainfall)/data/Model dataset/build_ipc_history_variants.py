"""Build leakage-safe IPC-history versions of the existing model-ready CSVs.

Run from any directory: python build_ipc_history_variants.py
Uses only Python's standard library. The source of IPC history is the team's
harmonized, labelled zone IPC table, which ends in October 2024.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent
IPC = ROOT.parent / "processed" / "zones" / "zone_ipc_phases.csv"
NAMES = ("train", "validation", "all_labelled", "tasks")
BASE_FEATURES = ("ipc_last_phase", "ipc_age_months", "ipc_mean_last_3", "ipc_delta_last_two")
FLAGS = ("ipc_history_missing", "ipc_two_reports_missing")
EXTRA_COLUMNS = tuple("numeric__" + x for x in BASE_FEATURES + FLAGS)


def month_number(ym: str) -> int:
    year, month = map(int, ym[:7].split("-"))
    if not 1 <= month <= 12:
        raise ValueError(f"Invalid month: {ym}")
    return year * 12 + month - 1


def read_history() -> dict[str, tuple[list[int], list[int]]]:
    rows = defaultdict(list)
    with IPC.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            rows[row["fnid"]].append((month_number(row["year_month"]), int(row["ipc_phase"])))
    history = {}
    for fnid, values in rows.items():
        values.sort()
        months = [m for m, _ in values]
        if len(months) != len(set(months)):
            raise ValueError(f"Duplicate IPC round for {fnid}")
        history[fnid] = (months, [p for _, p in values])
    return history


def features(fnid: str, forecast_month: int, history: dict) -> dict[str, float | None]:
    months, phases = history.get(fnid, ([], []))
    # Strictly earlier reporting month; an IPC phase for the forecast month is unavailable.
    index = bisect_left(months, forecast_month)
    if not index:
        return dict.fromkeys(BASE_FEATURES, None) | {
            "ipc_history_missing": 1.0, "ipc_two_reports_missing": 1.0
        }
    last = phases[index - 1]
    recent = phases[max(0, index - 3):index]
    return {
        "ipc_last_phase": float(last),
        "ipc_age_months": float(forecast_month - months[index - 1]),
        "ipc_mean_last_3": float(sum(recent) / len(recent)),
        "ipc_delta_last_two": float(last - phases[index - 2]) if index >= 2 else None,
        "ipc_history_missing": 0.0,
        "ipc_two_reports_missing": 0.0 if index >= 2 else 1.0,
    }


def source_rows(kind: str, name: str):
    with gzip.open(ROOT / kind / f"{name}.csv.gz", "rt", newline="", encoding="utf-8") as stream:
        yield from csv.DictReader(stream)


def fit_stats(history: dict) -> dict:
    values = {name: [] for name in BASE_FEATURES}
    train_count = 0
    for row in source_rows("tree", "train"):
        train_count += 1
        current = features(row["fnid"], month_number(row["forecast_date"]), history)
        for name in BASE_FEATURES:
            if current[name] is not None:
                values[name].append(current[name])
    stats = {}
    for name, observed in values.items():
        median = statistics.median(observed)
        # Match StandardScaler's population standard deviation after median imputation.
        full = observed + [median] * (train_count - len(observed))
        mean = statistics.fmean(full)
        variance = statistics.fmean((v - mean) ** 2 for v in full)
        stats[name] = {"median": median, "mean": mean, "scale": variance ** 0.5 or 1.0,
                       "observed_train_rows": len(observed)}
    return stats


def make_files(kind: str, history: dict, stats: dict) -> dict:
    folder = ROOT / kind / "ipc_history"
    folder.mkdir(exist_ok=True)
    counts = {}
    for name in NAMES:
        source = ROOT / kind / f"{name}.csv.gz"
        dest = folder / f"{name}.csv.gz"
        count = 0
        with gzip.open(source, "rt", newline="", encoding="utf-8") as input_stream:
            reader = csv.DictReader(input_stream)
            if any(col in reader.fieldnames for col in EXTRA_COLUMNS):
                raise ValueError(f"Columns already exist in {source}")
            with dest.open("wb") as output_stream:
                with gzip.GzipFile(filename="", mode="wb", fileobj=output_stream, compresslevel=6, mtime=0) as zipped:
                    import io
                    with io.TextIOWrapper(zipped, encoding="utf-8", newline="") as text_stream:
                        writer = csv.DictWriter(text_stream, fieldnames=reader.fieldnames + list(EXTRA_COLUMNS))
                        writer.writeheader()
                        for row in reader:
                            month = month_number(row["forecast_date"])
                            current = features(row["fnid"], month, history)
                            for feature in BASE_FEATURES:
                                raw = current[feature]
                                fitted = stats[feature]
                                value = raw if raw is not None else fitted["median"]
                                if kind == "linear_neural":
                                    value = (value - fitted["mean"]) / fitted["scale"]
                                row["numeric__" + feature] = format(value, ".12g")
                            for flag in FLAGS:
                                row["numeric__" + flag] = str(int(current[flag]))
                            writer.writerow(row)
                            count += 1
        counts[name] = count
        print(kind, name, count, dest.stat().st_size, flush=True)
    return counts


def main():
    history = read_history()
    # A same-month label must be excluded, even when present in history.
    assert features("demo", month_number("2024-10"), {"demo": ([month_number("2024-10")], [4])})["ipc_last_phase"] is None
    stats = fit_stats(history)
    counts = {kind: make_files(kind, history, stats) for kind in ("linear_neural", "tree")}
    manifest = {
        "source": "data/processed/zones/zone_ipc_phases.csv",
        "rule": "Only IPC rounds strictly before each forecast_date month; no post-2024 labels",
        "extra_model_columns": list(EXTRA_COLUMNS),
        "linear_neural": "Training-period median imputation and standard scaling for four numeric history features; flags stay 0/1",
        "tree": "Training-period median imputation for four numeric history features; no scaling",
        "train_fitted_statistics": stats,
        "rows": counts,
    }
    (ROOT / "ipc_history_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()