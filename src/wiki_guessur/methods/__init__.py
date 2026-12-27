"""Registry of the base scorers. Each method has fit / score.

- fit(train_queries, corpus, tfidf): used only by learning methods. The formula method ignores it.
- score(title, candidate_ids, corpus, tfidf) -> {doc_id: score}: a higher score means more likely to be the answer.
"""


def get(name: str):
    if name == "formula":
        from .formula import Formula
        return Formula()
    if name == "gbdt":
        from .gbdt import Gbdt
        return Gbdt()
    if name == "random":
        from .trivial import Random
        return Random()
    if name == "mention-min":
        from .trivial import MentionMin
        return MentionMin()
    if name == "mention-max":
        from .trivial import MentionMax
        return MentionMax()
    raise ValueError(f"unknown method: {name}")
