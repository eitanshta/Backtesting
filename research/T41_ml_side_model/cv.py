"""T41 purged, embargoed K-fold by session night (PLAN §2.3, §5.2).

Nights (CME session days) are the exchangeable unit. The ordered list of nights is cut into
`n_chunks` contiguous chunks; chunks are dealt to K folds by a seeded shuffle (so seeds give
different, still contiguous-chunk, partitions). For each test fold, training drops every night
inside the test chunks AND the `embargo` sessions that follow each test chunk (feature
autocorrelation: daily context, 20-day drift). Labels resolve inside the night, so no further
purge is needed.

`walk_forward_years` gives the anchored in-IS walk-forward: train on all years < y, test on y.
Run this file to execute the unit test.
"""
from __future__ import annotations

import numpy as np


def purged_kfold(nights: np.ndarray, k: int = 5, n_chunks: int = 20, embargo: int = 5, seed: int = 0):
    """nights: per-row session-day ordinal (int). Yields (train_idx, test_idx)."""
    uniq = np.unique(nights)
    chunks = np.array_split(np.arange(len(uniq)), n_chunks)
    rng = np.random.default_rng(seed)
    order = rng.permutation(n_chunks)
    fold_of_chunk = np.empty(n_chunks, dtype=int)
    for j, c in enumerate(order):
        fold_of_chunk[c] = j % k
    pos = np.searchsorted(uniq, nights)                    # row -> night position
    for f in range(k):
        test_n = np.zeros(len(uniq), bool); banned = np.zeros(len(uniq), bool)
        for c in np.flatnonzero(fold_of_chunk == f):
            idx = chunks[c]
            test_n[idx] = True
            banned[idx[0]:min(len(uniq), idx[-1] + 1 + embargo)] = True
        test = np.flatnonzero(test_n[pos]); train = np.flatnonzero(~banned[pos])
        yield train, test


def walk_forward_years(years: np.ndarray):
    ys = sorted(set(years.tolist()))
    for y in ys[1:]:
        yield np.flatnonzero(years < y), np.flatnonzero(years == y), y


def _test():
    rng = np.random.default_rng(3)
    nights = np.sort(rng.integers(0, 900, 2500))
    uniq = np.unique(nights)
    for seed in range(3):
        covered = np.zeros(len(nights), int)
        for tr, te in purged_kfold(nights, seed=seed):
            assert not set(tr) & set(te)
            covered[te] += 1
            tn = np.unique(nights[te]); trn = set(np.unique(nights[tr]).tolist())
            # no training night inside a test night or within 5 sessions after any test night
            pos = np.searchsorted(uniq, tn)
            for p in pos:
                for e in range(0, 6):
                    if p + e < len(uniq) and uniq[p + e] not in set(tn.tolist()):
                        assert uniq[p + e] not in trn, "embargo violated"
                    elif p + e < len(uniq):
                        assert uniq[p + e] not in trn
        assert (covered == 1).all(), "every row tested exactly once"
    print("cv.py unit test: OK")


if __name__ == "__main__":
    _test()
