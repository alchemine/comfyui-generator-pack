import re

import numpy as np

from .conftest import PACK_DIR, STATS

OLD_FILES = (
    "suggest_v1",
    "tag_lift_v1",
    "tag_lift_all_v1",
    "tag_veto.npz",
    "copyright_v1",
    "subject_joint_v1",
    "characters_v1",
    "tag_cooc",
    "avoidance_v1",
)


def test_one_file_holds_every_table():
    keys = set(np.load(STATS).files)
    for key in (
        "tags",
        "output_names",
        "nbr_ids_e",
        "neg_ids",
        "lift_solo_bits",
        "lift_all_bits",
        "subject_veto_tag",
        "character_names",
        "copyright_char_score",
    ):
        assert key in keys


def test_every_table_shares_one_vocabulary(lib):
    suggest = lib("tag_suggest").load_suggest()
    veto = lib("tag_veto").load_veto()
    assert len(suggest.vocab) == 20811
    assert veto.vocab == suggest.vocab


def test_output_names_follow_the_cutoff_rule():
    data = np.load(STATS)
    names = dict(zip(data["tags"].astype(str), data["output_names"].astype(str)))
    assert sum(a != b for a, b in names.items()) == 80
    assert names["alternate_breast_size_(larger)"] == "larger_breasts_than_canon"
    assert names["china_dress"] == "china_dress"


def test_all_post_lift_agrees_with_repulsion():
    """Both come from the same all-post counts: a pair the repulsion table holds is a stored
    0 < lift < 1 pair, its count recovered from the smoothed lift."""
    d = np.load(STATS)
    V = len(d["tags"])
    c = d["counts_e"].astype(np.float64)
    n = float(d["posts_e"])
    key = d["lift_all_a"].astype(np.int64) * V + d["lift_all_b"]
    order = np.argsort(key)
    key, stored = key[order], (d["lift_all_lift"][order] + 0.5) / 256
    rows = np.repeat(np.arange(V), d["neg_ids"].shape[1]).reshape(d["neg_ids"].shape)[
        :, :8
    ]
    ids, smooth = (
        d["neg_ids"][:, :8].astype(np.int64),
        d["neg_lift"][:, :8].astype(np.float64),
    )
    ok = ids >= 0
    i, j, s = rows[ok], ids[ok], smooth[ok]
    E = c[i] * c[j] / n
    AB = np.round(s * (E + 5) - 5)
    seen = AB > 0
    k = np.minimum(i, j)[seen] * V + np.maximum(i, j)[seen]
    p = np.searchsorted(key, k)
    assert (key[p] == k).all()
    assert np.abs(stored[p] - AB[seen] / E[seen]).max() < 0.01


def test_code_reads_no_old_statistics_file():
    code = "\n".join(p.read_text() for p in (PACK_DIR / "nodes").rglob("*.py"))
    assert [f for f in OLD_FILES if re.search(re.escape(f), code)] == []
