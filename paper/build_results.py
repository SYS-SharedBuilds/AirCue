"""Build paper results macros and LaTeX snippets from latest benchmark results and snapshot manifest."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from aircue.benchmark.metrics import compute_metrics, compute_v2_metrics
from aircue.data.store import load_latest_manifest, load_latest_snapshot


def build_paper_results(
    *,
    allow_synthetic: bool = False,
    raw_path: str | Path = "results/raw/latest_v2_run.jsonl",
    legacy_raw_path: str | Path = "results/raw/latest_run.jsonl",
    macro_out: str | Path = "paper/results_macros.tex",
) -> None:
    """Read manifest + benchmark results and emit LaTeX macros.

    Refuses mock/synthetic benchmark results unless `allow_synthetic=True`.
    """
    macro_path = Path(macro_out)
    macro_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        manifest = load_latest_manifest()
        total_rows = int(manifest["row_count"])
        num_locations = len(manifest["locations"])
        start_date = str(manifest["min_timestamp"])[:10]
        end_date = str(manifest["max_timestamp"])[:10]
        kind_summary = manifest.get("dataset_kind_summary", {})
        station_rows = int(kind_summary.get("measured_station", {}).get("row_count", 0))
        cams_rows = int(kind_summary.get("model_cams", {}).get("row_count", 0))
    except FileNotFoundError:
        snapshot = load_latest_snapshot()
        total_rows = len(snapshot)
        num_locations = snapshot["location"].nunique()
        start_date = str(snapshot["timestamp"].min())[:10]
        end_date = str(snapshot["timestamp"].max())[:10]
        station_rows = 0
        cams_rows = total_rows

    chosen_raw = Path(raw_path) if Path(raw_path).exists() else Path(legacy_raw_path)
    raw_results: list[dict] = []
    if chosen_raw.exists():
        with open(chosen_raw, "r", encoding="utf-8") as rf:
            for line in rf:
                if line.strip():
                    raw_results.append(json.loads(line))

    is_mock = any("mock" in str(r.get("model", "")).lower() or r.get("is_synthetic") for r in raw_results)
    if raw_results and is_mock and not allow_synthetic:
        raise ValueError(
            "Refusing to generate paper results from mock/synthetic outputs. "
            "Pass --allow-synthetic to override for dry-run testing."
        )

    with open(macro_path, "w", encoding="utf-8") as f:
        f.write(f"\\newcommand{{\\datasetRows}}{{{total_rows:,}}}\n")
        f.write(f"\\newcommand{{\\datasetStationRows}}{{{station_rows:,}}}\n")
        f.write(f"\\newcommand{{\\datasetCamsRows}}{{{cams_rows:,}}}\n")
        f.write(f"\\newcommand{{\\datasetLocations}}{{{num_locations}}}\n")
        f.write(f"\\newcommand{{\\datasetStartDate}}{{{start_date}}}\n")
        f.write(f"\\newcommand{{\\datasetEndDate}}{{{end_date}}}\n")

        if not raw_results:
            f.write("\\newcommand{\\benchmarkStatus}{RESULTS PENDING}\n")
            f.write("\\newcommand{\\isMockResults}{true}\n")
            f.write("\\newcommand{\\totalEvaluatedModels}{0}\n")
            return

        if any(r.get("task", "").startswith("v2_") for r in raw_results):
            metrics = compute_v2_metrics(raw_results)
        else:
            metrics = compute_metrics(raw_results)

        status_label = "PROCESSED (SYNTHETIC)" if is_mock else "PROCESSED (LIVE)"
        f.write(f"\\newcommand{{\\benchmarkStatus}}{{{status_label}}}\n")
        f.write(f"\\newcommand{{\\isMockResults}}{{{'true' if is_mock else 'false'}}}\n")
        f.write(f"\\newcommand{{\\totalEvaluatedModels}}{{{len(metrics)}}}\n")

    print(f"Paper macros written to {macro_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build paper results macros.")
    parser.add_argument("--allow-synthetic", action="store_true", help="Allow mock/synthetic benchmark results.")
    args = parser.parse_args()
    build_paper_results(allow_synthetic=args.allow_synthetic)
