# Method

The full text behind the summary in the [README](../README.md). Details of the task definition and the scale of corpus generation.

## Task definition

- **Source material**: generated in-house from a Wikipedia dump (CC BY-SA). Pairs of title and body text are taken, and the clue to self-identification (the definition sentence at the opening) is removed from the body.
- **What to guess**: given one title and k candidate texts, rank the text that corresponds to it. The dummy candidates mixed in are other articles that mention the title (taken from the incoming links in the link graph). This was expected to give rise naturally to a twist between mention and identity, "the more a document mentions the name, the less likely it is the answer", but by measurement the twist ran the other way (for details, see "Rejecting the exact-match penalty" in [design-decisions.md](design-decisions.md)).
- **Evaluation**: MRR for a single generation. The main evaluation axis is the distribution (mean and variance) of MRR over a group of corpora regenerated with different seeds. It measures not "whether it can guess once" but "whether it keeps guessing right when the distribution changes, and what readaptation needs".

## Scale of corpus generation

The scale per seed.

- **Queries (titles)**: 5,000.
- **Number of candidates k**: 2–10 (varies naturally with the number of incoming links, about 8 on average).
- **Whole corpus**: about 25,000–30,000 articles (the union of the answer texts of the queries and the dummy texts).

There are three grounds. The IDF statistics are stable (with tens of thousands of articles, the document frequency of character n-grams is smooth enough); it is enough as training data for the learning method (splitting the queries into train/test still leaves thousands on each side); and regeneration is light (generating one seed and evaluating all methods fits in a few minutes locally). The generation procedure takes as the population the articles in the Japanese dump that have at least a certain number of incoming links, and samples queries with seeded random numbers. The incoming link condition is imposed to exclude from the start articles for which no dummy candidates can be taken.

## Structure of the comparison (2 stages)

The comparison is made on 2 axes, "2 kinds of base scorer × with or without the LLM re-judgment layer". LLM re-judgment is not an independent method but a layer on top of a base scorer (the scorer below decides which cases are close calls).

**Stage 1: base scorers (rank all cases)**

1. **Formula method (a person decides the coefficients)**: character n-gram TF-IDF cosine similarity. Standard library only. The coefficients are fitted by hand on the first generation and fixed from then on (under the constraint of no retuning, its weakness to distribution shift is observed as is).
2. **Learning method (a machine decides the coefficients)**: turns the presence of an exact match, similarity, position of appearance, density, document length and so on into features, and retrains a GBDT (LightGBM lambdarank) on the train split at every regeneration. The representative of automatic adaptation.

**Stage 2: LLM re-judgment layer (replaces only close calls)**

The cases to judge are those where the score difference between the top 2 candidates of each scorer is below the threshold. However, because of the limits of the API's free tier, it is not run on all of them: about 1/10 are sampled by seed and judged by the LLM, and from the improvement in accuracy on that sample, the gain in MRR if it were applied to all targets is reported as an estimate (the sample size is stated, and measurement and estimate are distinguished).

This makes the comparison 4-way, "formula only / formula+LLM / learning only / learning+LLM", and it can also be observed how the added effect of the LLM layer depends on the strength of the scorer below.

## Form of implementation (CLI)

A CLI tool made in Python. It is not distributed; it is of the refer-by-clone type, run with `uv run wiki-guessur <subcommand>` after cloning. Each stage of the pipeline corresponds to a subcommand, and everything between the stages is passed through files. As long as the output files of a subcommand exist, only the later stages can be run without rerunning the earlier ones.

- `fetch` — fetches the Wikipedia dump. Saves it in the cache directory, and does nothing if it has already been fetched.
- `generate --seed N` — corpus generation. Outputs deterministically to `corpora/seed-N/`.
- `eval --method {formula,gbdt} [--llm] --seed N` — measures MRR for 1 configuration × 1 seed.
- `compare --seeds 0..N` — aggregates the MRR matrix of configuration × seed. The main deliverable.
- `diagnose --seeds 0..N` — diagnostic statistics (mention rate, distribution of the number of candidates, random baseline).
- `sweep --seeds 0..N` — sweeps the difficulty knob (upper limit of the number of candidates).
- `report` — writes the aggregated distribution (mean, variance, breakdown by seed) to Markdown / CSV.

The corpus is split into 2 files per seed.

- `queries.jsonl` — 1 query per line. Title, candidate document IDs, answer document ID.
- `corpus.jsonl` — 1 document per line. Document ID and the body text with the definition sentence removed.

Methods are placed under `src/wiki_guessur/methods/`, one method per file, and `eval` resolves them by the `--method` name. Each method exposes only "a rank function that takes a query and its candidates and returns the ranking".

As for dependencies, the formula method uses only the standard library (a constraint of the task definition), the learning method uses LightGBM (for the lambdarank objective; outside the constraint), and the LLM layer uses a Gemini API client.

## Constraints

- The source material and the generation process are all self-contained, derived from the Wikipedia dump. No external problem setting or data is brought in.
- The parts that use an LLM are designed on the premise of an API, with a structure that works by partial application even under rate limits (chunk splitting, fallback).
