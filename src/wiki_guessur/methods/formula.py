"""Formula method. A person sets the coefficients, which then stay fixed (no retuning for regenerated corpora).

The original design had an exact-match penalty and a length correction, but the grid fit on the
first generation (the train split of seed 0) showed that both lower MRR, so their coefficients were
fixed at 0. As the diagnostic statistics show, answer texts in this corpus mention their own title
more often, and the character n-gram similarity of the title already captures that, so a correction
term only adds noise by counting it twice. The method is therefore just the character n-gram
TF-IDF cosine similarity of the title.
"""
from .. import features

W_SIM = 1.0
W_MENTION = 0.0      # fitted to 0: both a penalty and a bonus hurt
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
