"""On a response without candidates (such as a safety block), the LLM re-judgment layer
does not crash: it skips the judgment and keeps the base scorer's ranking."""
import io
import json

from wiki_guessur.methods import llm


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


# Guarantee: When the API response contains no candidates (such as a safety block), _call returns None without raising an exception.
def test_call_returns_none_without_candidates(monkeypatch):
    blocked = json.dumps({"promptFeedback": {"blockReason": "SAFETY"}}).encode()
    monkeypatch.setattr(llm.urllib.request, "urlopen",
                        lambda req, timeout: _FakeResp(blocked))
    assert llm._call("m", "key", "prompt") is None


# Guarantee: rerank_sample counts a case whose judgment is None as skipped.
# Guarantee: rerank_sample runs to completion on cases whose judgment is None while keeping the ranking of the base scorer.
# Guarantee: When there are only skipped cases, each estimate of rerank_sample is None.
def test_rerank_sample_skips_when_call_returns_none(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setattr(llm, "_call", lambda *a, **k: None)

    queries = [{"title": f"q{i}", "answer": "a", "candidates": ["a", "b", "c"]}
               for i in range(3)]
    corpus = {"a": "本文a", "b": "本文b", "c": "本文c"}
    scores_fn = lambda q: {"a": 1.0, "b": 0.99, "c": 0.0}  # the top 2 are close, so every case is a close call
    cfg_llm = {"model": "m", "gap_threshold": 0.5, "text_chars": 100,
               "sample_rate": 1.0, "rpm": 60000}

    result = llm.rerank_sample("formula", queries, scores_fn, corpus, cfg_llm, seed=0)

    assert result["n_skipped"] == result["n_sampled"] == 3
    assert result["llm_picked_answer_rate"] is None
    assert result["mrr_delta_sampled"] is None
    assert result["mrr_gain_est"] is None
