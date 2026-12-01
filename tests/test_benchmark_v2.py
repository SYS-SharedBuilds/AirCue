"""End-to-end tests for Benchmark V2 (T1, T2, metrics, winner, rating sheets, paper guard)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from aircue.benchmark.metrics import select_winner
from aircue.benchmark.rating_sheets import generate_t1_rating_sheets
from aircue.benchmark.runner import run_benchmark_v2

_BUILD_RES_SPEC = importlib.util.spec_from_file_location(
    "build_results", Path(__file__).resolve().parents[1] / "paper" / "build_results.py"
)
assert _BUILD_RES_SPEC and _BUILD_RES_SPEC.loader
_BUILD_RES_MOD = importlib.util.module_from_spec(_BUILD_RES_SPEC)
_BUILD_RES_SPEC.loader.exec_module(_BUILD_RES_MOD)
build_paper_results = _BUILD_RES_MOD.build_paper_results


@pytest.mark.asyncio
async def test_benchmark_v2_t1_t2_and_rating_sheets(tmp_path: Path) -> None:
    """Benchmark V2 runs T1 + T2 end-to-end with MockClient, computes winner, and builds rating sheets."""
    raw_log = tmp_path / "v2_run.jsonl"
    summary_json = tmp_path / "v2_summary.json"
    raw_rows, v2_metrics = await run_benchmark_v2(
        use_mock=True,
        limit=6,
        raw_log_path=raw_log,
        summary_path=summary_json,
    )

    # 2 mock models * (6 T1 + 6 T2) = 24 records
    assert len(raw_rows) == 24
    assert raw_log.exists()
    assert summary_json.exists()
    assert len(v2_metrics) == 2

    for _model, m_data in v2_metrics.items():
        assert m_data["t1_advisory"]["total"] == 6
        assert m_data["t2_reasoning"]["total"] == 6
        assert "t3_reliability" in m_data
        assert "t1_by_dataset_kind" in m_data

    winner = select_winner(v2_metrics, latency_budget_s=2.0)
    assert winner is not None
    assert winner["within_latency_budget"] is True

    sheets = generate_t1_rating_sheets(raw_log_path=raw_log, out_dir=tmp_path / "human_eval")
    assert len(sheets) == 2
    assert all(p.exists() for p in sheets)

    # Paper results generation must refuse mock outputs unless allow_synthetic=True
    macro_out = tmp_path / "results_macros.tex"
    with pytest.raises(ValueError, match="Refusing to generate paper results"):
        build_paper_results(allow_synthetic=False, raw_path=raw_log, macro_out=macro_out)

    build_paper_results(allow_synthetic=True, raw_path=raw_log, macro_out=macro_out)
    assert macro_out.exists()
    content = macro_out.read_text(encoding="utf-8")
    assert "SYNTHETIC" in content
