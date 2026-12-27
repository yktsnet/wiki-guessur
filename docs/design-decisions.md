# Design Decisions

The full text behind Design Decisions in the [README](../README.md). It keeps the process of each decision as well.

## Source material: parsing the cirrussearch dump directly

The method adopted is to read Wikimedia's cirrus_search_index dump (jawiki, 14 shards of bz2, about 8.2GB) directly.

Three alternatives were considered. The preprocessed jawiki datasets on Hugging Face save the work of extracting the body text, but have no link information. wikipedia-utils provides the "number" of incoming links, but the link graph itself cannot be built from it. Fetching only what is needed through the Wikipedia API is light, but the live Wikipedia changes daily, so even with the same seed the content shifts with the time of fetching.

This task takes dummy candidates from "articles that link to the query article". Queries are redrawn for each seed from the population of all articles, so which articles' mentioners will be needed is unknown until they are chosen. The cirrussearch dump, which contains the outgoing links and body text of all articles at once and needs no wikitext parser, was the only choice that met the requirements with a single set of files.

The old `other/cirrussearch/` was discontinued in January 2026, so its successor `other/cirrus_search_index/` (weekly, split into shards) is used.

## Fixing the version: the seed is the only source of variation

Once chosen, the version of the dump is fixed by date in `config.toml` (20260712). The core of the robustness evaluation is "the distribution of MRR when the corpus is redrawn with different seeds". If the source material moved too, it would be impossible to tell whether an observed fluctuation comes from the sampling or from the material.

## Three layers of distribution: do not require 9GB of users

Only the code and the results are in the repo. The generated corpora (tens of MB per seed) are attached to Releases, and the 9GB dump is to be fetched by each person from Wikimedia.

Most users want either to read the results or to add their own method and evaluate it on the existing corpora, and for that the corpora are enough. Only people who want to redo the generation step themselves need the dump, and that path is kept as `fetch` / `generate`. Redistributing the Wikipedia text is possible under CC BY-SA with attribution and the same license.

The dump is temporary material that may be deleted once generation is finished, and is treated as a cache (gitignore).

## TF-IDF inside the evaluator: limit the dimensions to the n-grams of the query titles

For the cosine similarity of character n-gram TF-IDF, building an n-gram dictionary of the whole corpus gives tens of millions of dimensions, too heavy for a formula method restricted to the standard library. Only the n-grams that appear on the title side contribute to the similarity, so the DF count was limited to that vocabulary (tens of thousands of n-grams for 5,000 titles). The result of the calculation stays equivalent, and the dictionary fits in memory.

## Rejecting the exact-match penalty (the hypothesis was refuted)

The original design assumed a twist, "dummies are on the side that links to and mentions the answer article, so they tend to contain the title, while the answer, having lost its definition sentence, cannot name itself", and made an exact match a penalty. The diagnostic statistics refuted this. By measurement, 65% of the answer texts contain their own title (4 times on average; a Wikipedia article repeats its own name in the body), against 35% of the dummies (0.5 times on average; the anchor text of a link often does not match the title because of pipes and inflection). The twist ran the other way, and the reality of this corpus was that "the document that says the name most is the answer".

In the grid fit of the coefficients on the first generation (the train split of seed 0) too, MRR fell in both directions, penalty and bonus, and the best was no correction. The information in the number of mentions is already contained in the character n-gram similarity of the title, and a correction term becomes noise from double counting. The formula method was settled as "character n-gram TF-IDF cosine similarity of the title" alone, and the coefficients are fixed from then on (a constraint for observing its weakness to distribution shift as is).

The process of the hypothesis failing is kept because it is a real example of the value of taking diagnostic statistics first. Measure the premise of a benchmark before asserting it.

## Determinism of generation: a seed-derived RNG per query and reservoir sampling

Dummy candidates are chosen by reservoir sampling per query while going through the dump once. Random numbers do not share a global RNG but are derived each time from `hash(seed, query title, ...)`. This achieves both (1) fully deterministic output as long as the reading order of the dump is fixed, and (2) avoiding the memory explosion that occurs when all candidates are stored before choosing (at worst, the text of hundreds of thousands of documents).

## Learning method: lambdarank of LightGBM

The task is to rank candidates, so it uses learning to rank (lambdarank) rather than binary classification. LightGBM was chosen because, among the GBDT family, it has lambdarank and the retraining at each regeneration finishes in a few seconds. The GBDT of scikit-learn has light dependencies but no ranking objective. A custom implementation could have zero dependencies, but the subject is the comparison of methods, not reinventing GBDT.

## Fairness of evaluation: measure all methods on the same test split

The formula method does not learn, so it could be measured on all queries, but to line its numbers up with those of the learning method, all methods are measured only on the test side of a seed-deterministic train/test split. No difference in data gets mixed into the difference between methods.

## Implement the difficulty knob by subsampling at evaluation time

The candidate count knob (upper limit of k) takes the form of thinning the candidate list of the existing corpus at evaluation time, instead of rebuilding the corpus. It can be swept without another pass over the dump (35 minutes each), and since only k changes on the same set of documents, the comparison is also purer. The thinning keeps the stored order of the candidates. An implementation that moves the answer to the front inflates MRR, because a stable sort favors the front when scores are tied (a bias of +0.005 was measured). The identity "k=10 is effectively unlimited, so it should match the main table" can be used to check this, and it was kept in the tests as well. The knob for the amount of removed text (changing the range removed beyond the opening) is on hold because it needs regeneration.

## Decide the threshold and sampling of the LLM layer after measuring

The close-call threshold was not decided in advance but from measurement on seed 0 (the distribution of score differences and the accuracy by band). A normalized score difference below 0.1 cuts out only "the band with almost no difference": 9–12% of test, with an accuracy of 42% in that band. Because of the limits of the free tier (15 RPM / 500 RPD), 1/10 of the targets are sampled deterministically by seed, and the measurement on the sample and the estimate extrapolated to the whole are recorded separately. The presentation order of A/B is also flipped deterministically by seed to even out the position bias of the LLM. The API key is only in an environment variable and is not written in the repo.

This design of threshold and sampling was also reproduced in measurements on the 5 seeds 0–4. The LLM layer raised every seed, by +0.0145 on average on the formula side and +0.0155 on average on the gbdt side. The rate at which the LLM picked the answer was 80–91% on formula close calls and 63–75% on gbdt close calls, consistently showing a tendency to fall as the base gets stronger. This is thought to be because the more clues the base scorer uses up, the more the remaining close calls are inherently confusing problems.

## The LLM is a layer, not a method

The LLM was made not an independent fourth method but a re-judgment layer that replaces the order only when the top 2 candidates of the base scorer are a close call. The scorer below decides which cases are close calls, so the effect of the LLM layer depends on the performance of its base. This dependence itself is made a target of observation through the comparison of "formula+LLM / learning+LLM". A configuration that sends all cases to the LLM is not included, because its cost is of another order and it would not be a comparison.

## Form of distribution: clone and refer

It is not published to registries such as PyPI. This is not a library to be reused but a repo whose substance is the experiment and its results, and anyone who wants to run it only needs to clone it and use `uv run`.
