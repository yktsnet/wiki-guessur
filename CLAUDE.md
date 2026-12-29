# CLAUDE.md

## Commands

```console
$ uv sync                                          # install dependencies
$ uv run wiki-guessur fetch                        # fetch the jawiki cirrussearch dump (about 8.2GB, idempotent)
$ uv run wiki-guessur generate --seed 0            # generate a corpus (deterministic by seed)
$ uv run wiki-guessur eval --method formula --seed 0
$ uv run wiki-guessur eval --method gbdt --seed 0 --llm   # needs GEMINI_API_KEY
$ uv run wiki-guessur compare --seeds 0..4         # generate + evaluate all methods + aggregate in one go
$ uv run wiki-guessur diagnose --seeds 0..4
$ uv run wiki-guessur sweep --seeds 0..4
$ uv run wiki-guessur report
```

LightGBM requires libomp. On macOS without homebrew, pass libomp's lib directory in `DYLD_LIBRARY_PATH` (with Nix, run `nix-shell -p llvmPackages.openmp`, then use `/lib` under the path printed by `nix-build '<nixpkgs>' -A llvmPackages.openmp --no-out-link`). If `uv` also comes from Nix, use `nix-shell -p uv --run "uv run ..."`.

## Architecture essentials

- The only source of configuration is `config.toml` (dump version, generation parameters, LLM settings). Do not change the dump version. The seed is the only source of variation in the robustness evaluation.
- Methods are implemented in `src/wiki_guessur/methods/`, one file per method, and expose only `fit` and `score` (details in "Conventions").

## Data flow

```
cirrussearch dump (cache/dump/{date}/)
        │  dump.iter_docs
        ▼
scan (cache/scan-{date}.jsonl)         ← generate.py: only (title, incoming_links), independent of the seed
        │  determines the population
        ▼
generate --seed N                      ← reads the dump once more, collecting answer texts and dummy candidates (reservoir sampling)
        ▼
corpora/seed-N/{queries,corpus}.jsonl
        │
        ▼
eval --method {formula,gbdt,...} [--llm] --seed N
        │  resolve the rank function with methods.get(method) → train/test split → measure MRR → (with --llm) re-judge close calls
        ▼
results/results.jsonl (1 line per configuration × seed)
        │
        ▼
report                                  → results/report.md (source of Results in the README)
```

`compare` runs generate → eval (all configurations × all seeds) → report in one go. `diagnose` and `sweep` only read corpora/ and do not go back to the dump.

## Conventions

### Implementing a method

- Place each method in its own file in `src/wiki_guessur/methods/`. `get(name)` in `methods/__init__.py` resolves it by name.
- A method exposes only two functions, `fit(train_queries, corpus, tfidf)` and `score(title, candidate_ids, corpus, tfidf) -> {doc_id: score}` (the higher the score, the more likely the answer). Methods that don't learn (formula, random, mention-*) implement `fit` as a no-op.
- The coefficients of the formula method (`W_*` in `formula.py`) are fixed at the values grid-fitted on the first generation, and are not tuned in the code afterwards. If you do adjust them, don't just edit the numbers: record the basis for the fit in the docstring, then change them.

### Determinism

- Don't share a global RNG. Derive a new one from `hash(seed, key)` each time, as `_query_rng(seed, key)` in `generate.py` does. Follow this pattern in new randomized processing too.
- The robustness evaluation assumes that the same seed gives exactly the same output. If you change how random numbers are used, run the determinism test (`tests/test_determinism.py`).

### Comments in code

- Explain why, not what: why this implementation, and what was tried and dropped. Use the comments on the fixed coefficients in `formula.py` and on reservoir sampling in `generate.py` as models.

### Features

- Put feature extraction shared between methods in `features.py`. Put weighting specific to a method in its `methods/*.py`.

## 検証手段

- `nix-shell -p uv --run "uv run pytest -q"`: regression tests for seed determinism and the coefficient fit
- After a change that affects the MRR numbers (`methods/*.py`, `generate.py`, `evaluate.py`), run `uv run wiki-guessur eval --method {target} --seed 0` and compare with the corresponding value in `results/report.md`
- After a change to the LLM layer (`methods/llm.py`), set `GEMINI_API_KEY`, run once with `--llm`, and check that rate limiting and response parsing still work

## Guarantees

Each behavior this tool promises is written as `# Guarantee: <one English sentence>` right before the test that enforces it. Only the contract surface is covered (the behavior of generation, evaluation and aggregation observable from the CLI, and the reproducibility promised by Reproduce in the README); do not attach guarantees to tests of the internal implementation (`strip_definition`, `_query_rng`, etc.). Behavior not listed here is not a promise and may change without notice. Guarantees have the same standing as `docs/design-decisions.md`; point out any mismatch with the implementation.

- Before adding, changing or removing a guarantee, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit it by hand
- Before committing, run `gh issue view <N> --json body --jq .body | python3 .claude/scripts/guarantees.py changed --approved` and ask the user about every guarantee it reports, because none of them was approved. If you touched a test without changing its promise, list the guarantee with the reason under `- 触れただけの保証:` in the issue's 保証 section. Without an issue, run `changed` alone
