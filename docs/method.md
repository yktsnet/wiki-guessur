# Method

The full version of the summary in the [README](../README.md), with details of the task definition and the scale of corpus generation.

## Task definition

- **Source material**: we generate it ourselves from a Wikipedia dump (CC BY-SA). We take pairs of title and body text and remove the self-identification clue (the opening definition sentence) from the body.
- **What to guess**: given one title and k candidate texts, rank the text that corresponds to it. The dummy candidates mixed in are other articles that mention the title (taken from the incoming links in the link graph). We expected this to create a natural twist between mention and identity ("the more a document mentions the name, the less likely it is the answer"), but measurement showed the twist runs the other way (for details, see "Rejecting the exact-match penalty" in [design-decisions.md](design-decisions.md)).
- **Evaluation**: MRR for each generated corpus. The main evaluation axis is the distribution (mean and variance) of MRR over a group of corpora regenerated with different seeds. It measures whether a method keeps guessing right when the distribution changes, and what readapting takes, rather than whether it can guess right once.

## Scale of corpus generation

Each seed has this scale:

- **Queries (titles)**: 5,000.
- **Number of candidates k**: 2–10 (varies naturally with the number of incoming links, about 8 on average).
- **Whole corpus**: about 25,000–30,000 articles (the union of the answer texts of the queries and the dummy texts).

We chose this scale for three reasons. The IDF statistics are stable (with tens of thousands of articles, the document frequency of character n-grams is smooth enough). It is enough training data for the learning method (splitting the queries into train/test still leaves thousands on each side). Regeneration is cheap (generating one seed and evaluating all methods takes a few minutes locally). The population is the articles in the Japanese dump with at least a certain number of incoming links, and queries are sampled from it with a seeded RNG. The incoming link condition excludes up front the articles that can't get any dummy candidates.

## Structure of the comparison (2 stages)

The comparison has two axes: 2 kinds of base scorer × with or without the LLM re-judgment layer. LLM re-judgment is not an independent method but a layer on top of a base scorer (the scorer below decides which cases are close calls).

**Stage 1: base scorers (rank all cases)**

1. **Formula method (a person decides the coefficients)**: character n-gram TF-IDF cosine similarity. Standard library only. The coefficients are fitted by hand on the first generation and fixed from then on (with no retuning allowed, its weakness to distribution shift shows as it is).
2. **Learning method (a machine decides the coefficients)**: uses features such as exact-match presence, similarity, position of appearance, density, and document length, and retrains a GBDT (LightGBM lambdarank) on the train split at every regeneration. It represents automatic adaptation.

**Stage 2: LLM re-judgment layer (replaces only close calls)**

The layer targets cases where a scorer's top 2 candidates differ in score by less than the threshold. Because of the limits of the API's free tier, the LLM doesn't judge all of them. About 1/10 are sampled by seed, and the accuracy improvement on that sample is used to estimate the MRR gain from applying the layer to all targets (the report states the sample size and keeps measurement and estimate apart).

This gives a four-way comparison (formula only / formula+LLM / learning only / learning+LLM) and also shows how the LLM layer's gain depends on the strength of the scorer below.

## Implementation (CLI)

wiki-guessur is a CLI tool written in Python. It is not distributed as a package: you clone it and run `uv run wiki-guessur <subcommand>`. Each pipeline stage is a subcommand, and stages pass data only through files. Once a stage's output files exist, you can run the later stages without rerunning the earlier ones.

- `fetch`: fetches the Wikipedia dump into the cache directory. Does nothing if it has already been fetched.
- `generate --seed N`: generates a corpus. Writes deterministic output to `corpora/seed-N/`.
- `eval --method {formula,gbdt} [--llm] --seed N`: measures MRR for 1 configuration × 1 seed.
- `compare --seeds 0..N`: aggregates the configuration × seed MRR matrix. This is the main deliverable.
- `diagnose --seeds 0..N`: computes diagnostic statistics (mention rate, candidate count distribution, random baseline).
- `sweep --seeds 0..N`: sweeps the difficulty knob (maximum number of candidates).
- `report`: writes the aggregated distribution (mean, variance, breakdown by seed) to Markdown / CSV.

Each seed's corpus is split into two files:

- `queries.jsonl`: 1 query per line. Title, candidate document IDs, answer document ID.
- `corpus.jsonl`: 1 document per line. Document ID and body text with the definition sentence removed.

Methods live in `src/wiki_guessur/methods/`, one per file, and `eval` resolves them by the `--method` name. Each method exposes only a rank function that takes a query and its candidates and returns a ranking.

The formula method depends only on the standard library (a constraint of the task definition). The learning method uses LightGBM for its lambdarank objective and is exempt from that constraint, and the LLM layer uses a Gemini API client.

## Constraints

- All source material and generation derive from the Wikipedia dump. No external problem definitions or data are brought in.
- LLM use is designed around an API and still works under rate limits by applying the LLM to only part of the data (chunk splitting, fallback).
