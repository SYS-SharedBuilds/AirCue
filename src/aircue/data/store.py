"""Dataset storage, snapshot management, and SHA-256 provenance manifests."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


def compute_sha256(file_path: str | Path) -> str:
    """Compute SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def filter_future_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Drop any rows whose timestamp is strictly after fetched_at (or current UTC time if fetched_at is missing)."""
    if df.empty or "timestamp" not in df.columns:
        return df

    ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    now_utc = pd.Timestamp.now(tz="UTC")

    if "fetched_at" in df.columns:
        ft = pd.to_datetime(df["fetched_at"], utc=True, errors="coerce").fillna(now_utc)
    else:
        ft = pd.Series(now_utc, index=df.index)

    keep_mask = ts.notna() & (ts <= ft)
    return df.loc[keep_mask].reset_index(drop=True)


def save_snapshot(
    df: pd.DataFrame,
    snapshots_dir: str | Path = "data/snapshots",
    date_str: str | None = None,
) -> tuple[Path, Path]:
    """Save cleaned dataframe as a committed snapshot CSV and corresponding JSON manifest."""
    out_dir = Path(snapshots_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    df = filter_future_rows(df)

    csv_path = out_dir / f"aqi_snapshot_{date_str}.csv"
    manifest_path = out_dir / f"aqi_snapshot_{date_str}.json"

    df.to_csv(csv_path, index=False)
    sha = compute_sha256(csv_path)

    dataset_kind_summary: dict[str, Any] = {}
    if not df.empty and "dataset_kind" in df.columns:
        for kind, grp in df.groupby("dataset_kind"):
            dataset_kind_summary[str(kind)] = {
                "row_count": int(len(grp)),
                "locations": int(grp["location"].nunique()),
                "min_timestamp": str(grp["timestamp"].min()),
                "max_timestamp": str(grp["timestamp"].max()),
            }

    weather_source_counts = (
        df["weather_source"].fillna("none").value_counts().to_dict()
        if not df.empty and "weather_source" in df.columns
        else {}
    )

    manifest: dict[str, Any] = {
        "snapshot_date": date_str,
        "csv_filename": csv_path.name,
        "sha256": sha,
        "row_count": len(df),
        "locations": sorted(df["location"].unique().tolist()) if not df.empty else [],
        "min_timestamp": str(df["timestamp"].min()) if not df.empty else None,
        "max_timestamp": str(df["timestamp"].max()) if not df.empty else None,
        "providers": sorted(df["provider"].unique().tolist()) if not df.empty else [],
        "provider_counts": df["provider"].value_counts().to_dict() if not df.empty else {},
        "dataset_kind": sorted(df["dataset_kind"].unique().tolist()) if not df.empty else [],
        "dataset_kind_summary": dataset_kind_summary,
        "weather_source_counts": weather_source_counts,
        "category_distribution": df["cpcb_category"].value_counts().to_dict() if not df.empty else {},
        "created_at": datetime.now().astimezone().isoformat(),
    }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return csv_path, manifest_path


def load_latest_manifest(snapshots_dir: str | Path = "data/snapshots") -> dict[str, Any]:
    """Load the latest snapshot JSON manifest found in snapshots_dir."""
    p = Path(snapshots_dir)
    json_files = sorted(p.glob("aqi_snapshot_*.json"))
    if not json_files:
        raise FileNotFoundError(f"No snapshot manifest files found in {snapshots_dir}")
    with open(json_files[-1], "r", encoding="utf-8") as f:
        return json.load(f)


def load_latest_snapshot(snapshots_dir: str | Path = "data/snapshots") -> pd.DataFrame:
    """Load the latest snapshot CSV found in snapshots_dir."""
    p = Path(snapshots_dir)
    csv_files = sorted(p.glob("aqi_snapshot_*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No snapshot CSV files found in {snapshots_dir}")
    return pd.read_csv(csv_files[-1])
