import numpy as np
import pytest

# never-together pairs over the 20,811 tags of the 2026 dump: solo posts
# (5,483,049) and all posts (9,228,854)
NEVER = {"lift_solo": 187_575_600, "lift_all": 169_839_120}


@pytest.mark.parametrize("table", NEVER)
def test_never_bits_hold_every_pair_never_seen_together(veto, table):
    bits = veto._data[table + "_bits"]
    assert int(np.unpackbits(bits).sum()) == NEVER[table]


def test_solo_counts_give_the_expected_count(veto):
    counts = veto._data["lift_solo_counts"]
    assert len(counts) == len(veto.vocab)
    assert (counts <= veto._data["counts_e"]).all()
    assert counts[veto.index["solo"]] == veto._data["lift_solo_posts"]


def test_statistics_file_is_renamed_so_old_copies_are_not_reused(lib):
    assert lib("artifact").STATS == "danbooru2026_v2.npz"


@pytest.mark.parametrize("tier", "gsqe")
def test_no_neighbour_row_holds_a_tag_twice(veto, tier):
    ids = veto._data["nbr_ids_" + tier]
    real = veto._data["nbr_lift_" + tier] > 0
    repeated = [
        i for i in range(len(ids)) if len(set(ids[i][real[i]].tolist())) < real[i].sum()
    ]
    assert repeated == []
