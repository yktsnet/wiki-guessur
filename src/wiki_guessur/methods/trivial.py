"""Trivial baselines.

- Random: uniform random order (deterministic by seed). Anchors the low end of the numbers.
- MentionMin: chooses the candidate with the fewest exact matches of the title. A direct test of the
  twist hypothesis "the more a document mentions the name, the less likely it is the answer"; if this
  beats random, the twist is real and formula's exact-match penalty is justified.
"""
import hashlib


class Random:
    def fit(self, train_queries, corpus, tfidf):
        pass

    def score(self, title, candidate_ids, corpus, tfidf):
        return {cid: int.from_bytes(
            hashlib.sha256(f"{title}:{cid}".encode()).digest()[:8], "big")
            for cid in candidate_ids}


class MentionMin:
    def fit(self, train_queries, corpus, tfidf):
        pass

    def score(self, title, candidate_ids, corpus, tfidf):
        return {cid: -corpus[cid].count(title) for cid in candidate_ids}


class MentionMax:
    """The opposite of MentionMin. Directly tests the diagnostic finding that the answer says its own name more."""

    def fit(self, train_queries, corpus, tfidf):
        pass

    def score(self, title, candidate_ids, corpus, tfidf):
        return {cid: corpus[cid].count(title) for cid in candidate_ids}
