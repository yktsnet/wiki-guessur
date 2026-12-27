"""Formula method. A person decides the coefficients, and they are fixed from then on (no retuning for regenerations).

The original design had an exact-match penalty and a length correction, but the grid fit on the
first generation (the train split of seed 0) showed that both corrections lower MRR, so they were
fixed at coefficient 0. As the diagnostic statistics show, in this corpus the answer text is the one
that says its own title more, and the character n-gram similarity of the title already contains that
information, so a correction term is only noise from double counting. As a result, this method is
the "character n-gram TF-IDF cosine similarity of the title" alone.
"""
from .. import features

W_SIM = 1.0
W_MENTION = 0.0      # 0 as a result of the fit (both a penalty and a bonus do harm)
W_LEN = 0.0          # same as above
LEN_PIVOT = 7.6


class Formula:
    def fit(self, train_queries, corpus, tfidf):
        pass  # the coefficients are fixed; no learning

    def score(self, title, candidate_ids, corpus, tfidf):
        out = {}
        for cid in candidate_ids:
            f = features.extract(title, corpus[cid], tfidf)
            out[cid] = (W_SIM * f["sim"]
                        - W_MENTION * min(f["mentions"], 3.0)
                        - W_LEN * abs(f["doc_len"] - LEN_PIVOT))
        return out
