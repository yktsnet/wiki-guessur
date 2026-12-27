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

LightGBM requires libomp. In an environment that does not use homebrew on macOS, pass the lib directory of libomp in `DYLD_LIBRARY_PATH` (with Nix, `nix-shell -p llvmPackages.openmp` and then `/lib` of `nix-build '<nixpkgs>' -A llvmPackages.openmp --no-out-link`). If `uv` itself also comes through Nix, use `nix-shell -p uv --run "uv run ..."`.

## Architecture essentials

- The only source of configuration is `config.toml` (dump version, generation parameters, LLM settings). Do not change the dump version. The seed is the only source of variation in the robustness evaluation.
- Methods are implemented in `src/wiki_guessur/methods/`, one file per method, and expose only the 2 methods `fit` / `score` (details in "Conventions").

## Data flow

```
cirrussearch dump (cache/dump/{date}/)
        │  dump.iter_docs
        ▼
scan (cache/scan-{date}.jsonl)         ← generate.py: only (title, incoming_links), independent of the seed
        │  settles the population
        ▼
generate --seed N                      ← goes through the dump once more, collecting answer texts and dummy candidates (reservoir sampling)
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
report                                  → results/report.md (source data of Results in the README)
```

`compare` runs generate → eval (all configurations × all seeds) → report in one go. `diagnose` and `sweep` only read corpora/ and do not go back to the dump.

## Conventions

### Implementing a method

- Place each method in `src/wiki_guessur/methods/`, one method per file, and resolve its name with `get(name)` in `methods/__init__.py`.
- A method exposes only the 2 methods `fit(train_queries, corpus, tfidf)` and `score(title, candidate_ids, corpus, tfidf) -> {doc_id: score}` (the higher the score, the more likely the answer). Methods that do not learn (formula, random, mention-*) pass through `fit` doing nothing.
- The coefficients of the formula method (`W_*` in `formula.py`) are fixed at the values grid-fitted on the first generation, and are not tuned in the code afterwards. To adjust them, do not just change the coefficients; leave the grounds of the fit in the docstring and then change them.

### Determinism

- Random numbers do not share a global RNG. Derive them each time from `hash(seed, key)`, like `_query_rng(seed, key)` in `generate.py`. Follow this pattern when adding new randomized processing too.
- Fully deterministic output for the same seed is the premise of the robustness evaluation. Check changes to how random numbers are used with the determinism test (`tests/test_determinism.py`).

### Comments in code

- Write not "what it does" but the reason for the decision (why this implementation, what was tried and dropped). The background of the fixed coefficients in `formula.py` and the reason for reservoir sampling in `generate.py` are the model.

### Features

- Put feature extraction shared between methods in `features.py`. Put weighting specific to a method in its `methods/*.py`.

## 検証手段

- `nix-shell -p uv --run "uv run pytest -q"` — regression tests for seed determinism and the coefficient fit
- For changes that affect the MRR numbers (`methods/*.py`, `generate.py`, `evaluate.py`), run `uv run wiki-guessur eval --method {target} --seed 0` after the change and compare with the corresponding value in `results/report.md`
- For changes that touch the LLM layer (`methods/llm.py`), set `GEMINI_API_KEY`, run once with `--llm`, and check that rate limiting and response parsing are not broken

## Guarantees

The behavior this tool promises is written as `# Guarantee: <one English sentence>` right before the test that holds it. Only the contract surface is covered (the behavior of generation, evaluation and aggregation observable from the CLI, and the reproducibility promised by Reproduce in the README); do not attach guarantees to tests of the internal implementation (`strip_definition`, `_query_rng`, etc.). Behavior not listed here is not a promise and may change without notice. Guarantees rank equal to `docs/design-decisions.md`, and a mismatch with the implementation is something to point out.

- Before adding, changing or removing a guarantee, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit it by hand
- Before committing, run `python3 .claude/scripts/guarantees.py changed` and ask the user about any existing guarantee it reports that was not approved
