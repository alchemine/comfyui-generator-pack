"""What every table of the statistics file must hold, whatever the build does inside."""

import numpy as np
import pytest

TIERS = "gsqe"


@pytest.fixture(scope="module")
def data(veto):
    return {k: veto._data[k] for k in veto._data.files}


@pytest.fixture(scope="module")
def n(data):
    return len(data["tags"])


def test_vocabulary_is_unique_and_named_once(data, n):
    assert len(set(data["tags"].tolist())) == n
    assert len(data["output_names"]) == n
    assert int((data["output_names"] != data["tags"]).sum()) == 80


def test_rating_tiers_accumulate(data):
    posts = [int(data["posts_" + t]) for t in TIERS]
    assert posts == sorted(posts)
    assert posts[-1] == int(data["lift_all_posts"])
    for a, b in zip(TIERS, TIERS[1:]):
        assert (data["counts_" + a] <= data["counts_" + b]).all()
    assert data["counts_e"].min() >= 100  # min_count


@pytest.mark.parametrize("tier", TIERS)
def test_neighbour_rows_are_real_entries_then_padding(data, n, tier):
    ids, lift = (
        data["nbr_ids_" + tier].astype(np.int64),
        data["nbr_lift_" + tier].astype(np.float32),
    )
    real = lift > 0
    assert not (real[:, 1:] & ~real[:, :-1]).any()  # no real entry after padding
    assert ((ids >= 0) & (ids < n)).all()
    assert (ids[~real] == 0).all()
    assert not (real & (ids == np.arange(n)[:, None])).any()  # never its own neighbour
    assert not (
        np.diff(np.where(real, lift, -1.0), axis=1) > 0
    ).any()  # strongest first


def test_repulsion_rows_are_real_entries_then_padding(data, n):
    ids, lift = data["neg_ids"].astype(np.int64), data["neg_lift"].astype(np.float32)
    real = ids >= 0
    assert not (real[:, 1:] & ~real[:, :-1]).any()
    assert (ids < n).all()
    assert not (real & (ids == np.arange(n)[:, None])).any()
    assert (
        (lift[real] > 0) & (lift[real] <= 1)
    ).all()  # under 1, float16 may round up to 1
    rows = [r[m].tolist() for r, m in zip(ids, real)]
    assert all(len(set(r)) == len(r) for r in rows)


@pytest.mark.parametrize("table", ["lift_solo", "lift_all"])
def test_lift_tables_are_ordered_upper_pairs(veto, data, n, table):
    a, b = data[table + "_a"].astype(np.int64), data[table + "_b"].astype(np.int64)
    assert (a < b).all() and (b < n).all()
    keys = a * n + b
    assert (np.diff(keys) > 0).all()  # strictly sorted: the reader binary-searches them
    assert len(data[table + "_bits"]) == -(-n * (n - 1) // 2 // 8)
    # a listed pair (seen together, lift < 1) is never also "never together"
    assert not veto._bit(data[table + "_bits"], a, b).any()


def test_subject_and_character_tables_index_their_own_arrays(data, n):
    s = len(data["subject_tags"])
    assert data["subject_pair_a"].max() < s and data["subject_pair_b"].max() < s
    assert data["subject_veto_pair"].max() < len(data["subject_pair_a"])
    assert data["subject_veto_tag"].max() < n
    posts = data["character_posts"]
    assert (np.diff(posts) <= 0).all() and posts.min() >= 100
    assert set(np.unique(data["character_sex"]).tolist()) <= {0, 1, 2}


def test_copyright_scores_are_shares(data):
    for k in ("copyright_char_score", "copyright_copy_score"):
        x = data[k].astype(np.float32)
        assert np.isfinite(x).all() and x.min() >= 0 and x.max() <= 1
