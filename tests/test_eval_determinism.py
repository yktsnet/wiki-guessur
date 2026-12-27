"""Determinism of evaluation: the evaluation side of "same steps, same seed, same numbers" in Reproduce.

test_determinism.py covers the determinism of the generation side.
"""
from wiki_guessur import config, evaluate, generate

from test_determinism import CFG, _write_synthetic_dump


# Guarantee: eval returns the same MRR for the same corpus and the same method, no matter how many times it runs.
# Guarantee: eval returns the same train/test split counts for the same corpus and the same method, no matter how many times it runs.
def test_eval_same_corpus_same_mrr(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(config, "CORPORA_DIR", tmp_path / "corpora")
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "results")
    _write_synthetic_dump(tmp_path / "cache" / "dump" / "synthetic")
    generate.run(CFG, seed=42)

    cfg = {**CFG, "eval": {"train_ratio": 0.5}}
    r1 = evaluate.run(cfg, seed=42, method_name="formula")
    r2 = evaluate.run(cfg, seed=42, method_name="formula")
    assert r1["mrr"] == r2["mrr"]
    assert r1["n_test"] == r2["n_test"] and r1["n_train"] == r2["n_train"]
