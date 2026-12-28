# Design decisions

The full version of Design decisions in the [README](../README.md), including how each decision was reached.

## Source material: parsing the cirrussearch dump directly

wiki-guessur reads Wikimedia's cirrus_search_index dump (jawiki, 14 shards of bz2, about 8.2GB) directly.

We considered three alternatives. The preprocessed jawiki datasets on Hugging Face save you from extracting the body text, but have no link information. wikipedia-utils provides the "number" of incoming links, but the link graph itself cannot be built from it. Fetching only what is needed through the Wikipedia API is lightweight, but the live Wikipedia changes daily, so even with the same seed the content depends on when you fetch it.

This task takes dummy candidates from "articles that link to the query article". Each seed redraws the queries from all articles, so we don't know which articles' mentioners we need until the queries are drawn. Only the cirrussearch dump met the requirements with a single set of files: it contains the outgoing links and body text of every article and needs no wikitext parser.

The old `other/cirrussearch/` was discontinued in January 2026, so we use its successor, `other/cirrus_search_index/` (weekly, split into shards).

## Fixing the version: the seed is the only source of variation

Once chosen, the dump version is pinned by date in `config.toml` (20260712). The core of the robustness evaluation is the distribution of MRR when the corpus is redrawn with different seeds. If the source material changed too, you couldn't tell whether a fluctuation came from the sampling or from the material.

## Three-layer distribution: users don't need the 9GB dump

The repo holds only the code and the results. The generated corpora (tens of MB per seed) are attached to Releases, and anyone who needs the 9GB dump fetches it from Wikimedia.

Most users want either to read the results or to add their own method and evaluate it on the existing corpora, and for that the corpora are enough. Only people who want to redo the generation step themselves need the dump, and `fetch` / `generate` remain for them. CC BY-SA allows redistributing the Wikipedia text with attribution and under the same license.

The dump may be deleted once generation is finished, so it is treated as a cache (gitignore).

## TF-IDF inside the evaluator: limit the dimensions to the n-grams of the query titles

For character n-gram TF-IDF cosine similarity, an n-gram dictionary of the whole corpus would have tens of millions of dimensions, too heavy for a formula method restricted to the standard library. Only the n-grams that appear in the titles contribute to the similarity, so we count DF only for that vocabulary (tens of thousands of n-grams for 5,000 titles). The result is equivalent, and the dictionary fits in memory.

## Rejecting the exact-match penalty (the hypothesis was refuted)

The original design assumed a twist: dummies link to and mention the answer article, so they tend to contain its title, while the answer, having lost its definition sentence, can't name itself. It therefore penalized exact matches. The diagnostic statistics refuted this. We measured it: 65% of the answer texts contain their own title (4 times on average; a Wikipedia article repeats its own name in the body), against 35% of the dummies (0.5 times on average; the anchor text of a link often does not match the title because of pipes and inflection). The twist ran the other way: in this corpus, the document that says the name most is the answer.

The grid fit of the coefficients on the first generation (the train split of seed 0) agreed: MRR fell with both a penalty and a bonus, and no correction was best. The character n-gram similarity of the title already captures the mention count, so a correction term only adds noise by counting it twice. The formula method became the character n-gram TF-IDF cosine similarity of the title alone, with coefficients fixed from then on (a constraint that lets us observe its weakness to distribution shift as it is).

We keep the story of the failed hypothesis because it shows why diagnostic statistics come first. Measure the premise of a benchmark before asserting it.

## Determinism of generation: a seed-derived RNG per query and reservoir sampling

Dummy candidates are chosen by reservoir sampling per query during a single pass over the dump. Instead of sharing a global RNG, generation derives one each time from `hash(seed, query title, ...)`. This (1) makes the output fully deterministic as long as the dump is read in the same order, and (2) avoids the memory explosion of storing every candidate before choosing (at worst, the text of hundreds of thousands of documents).

## Learning method: LightGBM's lambdarank

The task is to rank candidates, so it uses learning to rank (lambdarank) rather than binary classification. Among GBDT libraries, we chose LightGBM because it has lambdarank and retrains in a few seconds at each regeneration. The GBDT of scikit-learn has light dependencies but no ranking objective. Our own implementation would need no dependencies, but this project is about comparing methods, not reinventing GBDT.

## Fairness of evaluation: measure all methods on the same test split

The formula method doesn't learn, so it could be measured on all queries. To make its numbers comparable with the learning method's, though, every method is measured only on the test side of a seed-deterministic train/test split. That way, differences in data don't mix into differences between methods.

## Implement the difficulty knob by subsampling at evaluation time

The candidate count knob (maximum k) thins the candidate lists of the existing corpus at evaluation time instead of rebuilding the corpus. You can sweep it without another pass over the dump (35 minutes each), and because only k changes on the same set of documents, the comparison is also cleaner. Thinning keeps the stored order of the candidates. An implementation that moves the answer to the front inflates MRR, because a stable sort favors the front when scores are tied (we measured a bias of +0.005). To check this, use the identity that k=10 is effectively unlimited and so should match the main table. The tests check that thinning keeps the stored order. A knob for the amount of removed text (changing how much is removed beyond the opening) is on hold because it needs regeneration.

## Choose the LLM layer's threshold and sampling after measuring

We didn't set the close-call threshold in advance. We chose it from measurements on seed 0 (the distribution of score differences and the accuracy in each band). A normalized score difference below 0.1 isolates only the band with almost no difference: 9–12% of test, with 42% accuracy in that band. Because of the free tier's limits (15 RPM / 500 RPD), 1/10 of the targets are sampled deterministically by seed, and the measurement on the sample is recorded separately from the estimate extrapolated to all targets. The A/B presentation order is also flipped deterministically by seed to even out the LLM's position bias. The API key lives only in an environment variable and is not written in the repo.

The threshold and sampling design also held up in measurements on the five seeds 0–4. The LLM layer raised the score on every seed, by +0.0145 on average on the formula side and +0.0155 on average on the gbdt side. The rate at which the LLM picked the answer was 80–91% on formula close calls and 63–75% on gbdt close calls, consistently falling as the base gets stronger. This is likely because the more clues the base scorer uses up, the more the remaining close calls are inherently confusing.

## The LLM is a layer, not a method

The LLM is not an independent fourth method. It is a re-judgment layer that changes the order only when the base scorer's top 2 candidates are a close call. The scorer below decides which cases are close calls, so the effect of the LLM layer depends on the performance of its base. Comparing formula+LLM with learning+LLM lets us observe that dependency itself. There is no configuration that sends every case to the LLM, because its cost is on a different scale and it would not make a meaningful comparison.

## Distribution: clone the repo

wiki-guessur is not published to registries such as PyPI. It is not a reusable library: the repo is about the experiment and its results, and to run it you only need to clone it and use `uv run`.
