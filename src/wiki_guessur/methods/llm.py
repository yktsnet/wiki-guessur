"""LLM re-judgment layer. Asks the LLM only about cases where the top 2 candidates of the base scorer are a close call.

Because of the limits of the free tier (15 RPM / 500 RPD), it judges not all close calls but 1/10 of
them, sampled deterministically by seed, and reports the gain in MRR if applied to all targets as an
estimate (measurement and estimate are distinguished; see "Structure of the comparison" in docs/method.md).

The API key is read from the environment variable GEMINI_API_KEY. It is not written in the repo.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

PROMPT = """以下はWikipedia記事の記事名と、冒頭の定義文を除去した2つの本文A・Bです。
記事名「{title}」の本文はどちらですか。AかBの1文字だけで答えてください。

## A
{a}

## B
{b}"""


def _call(model: str, api_key: str, prompt: str, retries: int = 3) -> str:
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 1000},
    }).encode()
    req = urllib.request.Request(
        API_URL.format(model=model), data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.load(resp)
            candidates = data.get("candidates") or []
            if not candidates or "content" not in candidates[0]:
                print(f"  skip: no usable candidate ({data})", file=sys.stderr)
                return None
            return candidates[0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                print("  429: waiting 30s", file=sys.stderr)
                time.sleep(30)
                continue
            raise
    raise RuntimeError("unreachable")


def rerank_sample(base_name: str, test, scores_fn, corpus, cfg_llm, seed: int):
    """Extract close calls, sample them and judge with the LLM. Returns the measured delta and the overall estimate.

    scores_fn(query) -> {cid: score}
    """
    from ..generate import _query_rng

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set")
    model = cfg_llm["model"]
    th = cfg_llm["gap_threshold"]
    chars = cfg_llm["text_chars"]

    close = []
    for q in test:
        s = scores_fn(q)
        ranked = sorted(q["candidates"], key=lambda c: s[c], reverse=True)
        vals = sorted(s.values(), reverse=True)
        span = max(vals[0] - vals[-1], 1e-9)
        if (vals[0] - vals[1]) / span < th:
            close.append((q, ranked))

    sampled = [c for c in close
               if _query_rng(seed, f"llm:{base_name}:{c[0]['title']}").random()
               < cfg_llm["sample_rate"]]
    print(f"close {len(close)}/{len(test)}, sampled {len(sampled)}", file=sys.stderr)

    delta = 0.0
    picked_answer = 0
    skipped = 0
    for i, (q, ranked) in enumerate(sampled):
        top1, top2 = ranked[0], ranked[1]
        # Flip the A/B assignment deterministically by seed too, to even out position bias
        flip = _query_rng(seed, f"ab:{q['title']}").random() < 0.5
        a, b = (top2, top1) if flip else (top1, top2)
        ans = _call(model, api_key, PROMPT.format(
            title=q["title"], a=corpus[a][:chars], b=corpus[b][:chars]))
        if ans is None:
            skipped += 1
            print(f"  [{i+1}/{len(sampled)}] {q['title']}: skipped (no response)",
                  file=sys.stderr)
            time.sleep(60 / cfg_llm["rpm"])
            continue
        choice = a if ans.upper().startswith("A") else b
        new_ranked = ranked if choice == top1 else \
            [top2, top1] + ranked[2:]
        old_rank = ranked.index(q["answer"]) + 1
        new_rank = new_ranked.index(q["answer"]) + 1
        delta += 1.0 / new_rank - 1.0 / old_rank
        picked_answer += (choice == q["answer"])
        print(f"  [{i+1}/{len(sampled)}] {q['title']}: "
              f"{'kept' if choice == top1 else 'swapped'} "
              f"rank {old_rank}->{new_rank}", file=sys.stderr)
        time.sleep(60 / cfg_llm["rpm"])

    n = len(sampled) - skipped
    return {
        "n_close": len(close),
        "n_sampled": len(sampled),
        "n_skipped": skipped,
        "llm_picked_answer_rate": round(picked_answer / n, 4) if n else None,
        "mrr_delta_sampled": round(delta / n, 4) if n else None,
        # Extrapolate the mean delta of the sample to all close calls and convert it to MRR over the whole test set
        "mrr_gain_est": round((delta / n) * len(close) / len(test), 4) if n else None,
    }
