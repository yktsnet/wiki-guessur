"""Consistency of the method x seed aggregation of report with the individual evaluation results."""
import json

from wiki_guessur import config, report


# Guarantee: The report aggregation by method and seed (mean and stdev) is consistent with the individual evaluation results.
# Guarantee: report uses the estimated mrr_est instead of the measured mrr for rows with the LLM layer and without k_cap.
# Guarantee: report aggregates results with k_cap separately into the sweep table.
def test_report_aggregates_results(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    rows = [
        {"seed": 0, "method": "formula", "mrr": 0.8},
        {"seed": 1, "method": "formula", "mrr": 0.9},
        {"seed": 0, "method": "formula+llm", "mrr": 0.8, "mrr_est": 0.85},
        {"seed": 0, "method": "formula", "k_cap": 2, "mrr": 0.95},
    ]
    (tmp_path / "results.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    report.run()
    body = (tmp_path / "report.md").read_text(encoding="utf-8")

    # mean = (0.8+0.9)/2, stdev = stdev([0.8, 0.9])
    assert "| formula | 0.8000 | 0.9000 | 0.8500 | 0.0707 |" in body
    # With the LLM layer, mrr_est is used instead of mrr. Only 1 seed, so stdev is 0
    assert "| formula+llm | 0.8500 | - | 0.8500 | 0.0000 |" in body
    # Results with k_cap are aggregated separately into the sweep table
    assert "k=2" in body and "| formula | 0.9500 |" in body
