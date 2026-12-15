import logging
import sys

import pytest

KITCHEN = "1girl, kitchen, apron"


def test_unanchored_categories_are_real_categories(engine, suggest_module):
    source, _ = engine.labels()
    assert set(suggest_module._UNANCHORED_CATEGORIES) == {"expressions", "framing"}
    assert set(suggest_module._UNANCHORED_CATEGORIES) <= set(source.names)


@pytest.mark.parametrize(
    "category,tags",
    # tags kitchen does not pull on the 2026 statistics (blush became a stored
    # neighbour of 1girl when every drawn category got its own floor of 24)
    [("expressions", ("smile", "open mouth")), ("framing", ("pov", "bokeh"))],
)
def test_unattracted_common_tags_become_candidates(greedy, trace, category, tags):
    # precondition: the prompt does not pull these tags at all
    rows = [trace(KITCHEN, [t])[0] for t in tags]
    assert [attracted for _, attracted, _ in rows] == [False] * len(tags)
    drawn = greedy(KITCHEN, category)
    logging.getLogger(__name__).warning("%s: %s", category, drawn)
    assert set(tags) <= set(drawn)


@pytest.mark.parametrize(
    "token,tag,weight",
    [
        (":3", ":3", 1.0),
        ("(:3:1.2)", ":3", 1.2),
        ("(blonde hair:1.2)", "blonde_hair", 1.2),
        ("(particles:-1.2)", "particles", -1.2),
    ],
)
def test_emoticon_is_not_read_as_a_weight(pack, token, tag, weight):
    veto = sys.modules["comfyui_generator_pack.nodes.lib.tag_veto"]
    assert (veto.normalize(token), veto.weight_of(token)) == (tag, weight)
