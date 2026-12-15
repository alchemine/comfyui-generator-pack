"""Sampler bugs found while checking the rebuilt statistics."""

import numpy as np
import pytest


@pytest.fixture(scope="module")
def suggest(lib):
    return lib("tag_suggest").TagSuggest()


def test_each_rating_tier_has_its_own_anchor_pool(suggest):
    # the pool was built from whichever tier asked first and served to all
    g = suggest.anchors(suggest._tiers["g"])[0]
    e = suggest.anchors(suggest._tiers["e"])[0]
    assert not np.array_equal(g, e)
    assert suggest.anchors(suggest._tiers["g"])[0] is g


@pytest.mark.parametrize(
    "a,b",
    [("short_side_ponytail", "short_sidetail"), ("doubledriver", "double_driver")],
)
def test_rows_written_the_same_way_rule_each_other_out(suggest, a, b):
    i, j = suggest.vocab.index(a), suggest.vocab.index(b)
    assert suggest.output_names[i] == suggest.output_names[j]
    assert sorted(suggest._same_output[i]) == sorted((i, j))


# rows where a category floor put a lift < 1 neighbour that the repulsion
# row also holds (e tier: 5, 8, 1 and 1 such pairs)
@pytest.mark.parametrize(
    "tag", ["tachi-e", "dakimakura_(medium)", "cow_print", "cheerleader"]
)
def test_a_pair_in_both_tables_counts_once(suggest, tag):
    tier = suggest._tiers["e"]
    i = suggest.index[tag]
    _, repel = suggest._log_lift_sum([i], tier)
    row = tier["ids"][i][tier["lift"][i] > 0]
    assert not repel[row].any()


# found by the review of this change


def test_asking_for_less_of_a_tag_does_not_veto_by_it(lib):
    # "(smile:-1.5)" lowers smile; the sampler never made it a reference,
    # but the filter -- and the generator's last check -- vetoed by it
    kept = lib("tag_veto").filter_by_veto("saliva", "1girl, (smile:-1.5)")[0]
    assert "saliva" in kept.split(", ")


@pytest.mark.parametrize("text", ["no_human, 1girl", "1girl, no_human"])
def test_an_alias_is_judged_on_its_rows_side_whatever_the_order(lib, text):
    # no_human is an alias of no_humans, a subject tag: judged with 1girl
    # either way, not only when it comes second
    kept = lib("tag_veto").filter_by_veto(text)[0].split(", ")
    assert len(kept) == 1


def test_a_cold_start_anchor_is_a_reference(lib, suggest, monkeypatch):
    veto = lib("tag_veto").load_veto()
    built = []
    orig = veto._conflict_mask_all

    def spy(ref, lift_th, multi):
        built.append(ref)
        return orig(ref, lift_th, multi)

    monkeypatch.setattr(veto, "_masks", type(veto._masks)())
    monkeypatch.setattr(veto, "_conflict_mask_all", spy)
    chosen = suggest.suggest([], m=5, seed=0)
    assert chosen and built[0] == chosen[0]


def test_judging_one_person_does_not_load_the_all_post_pairs(lib):
    veto = lib("tag_veto").TagVeto()
    veto.conflict_mask(veto.vocab_ids(["smile"]), "kitchen", 0.5, False, True)
    assert True not in veto._tables
