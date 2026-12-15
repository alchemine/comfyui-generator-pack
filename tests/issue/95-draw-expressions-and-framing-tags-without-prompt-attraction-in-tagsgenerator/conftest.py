import importlib.util
import sys
from pathlib import Path

import pytest

PACK_DIR = Path(__file__).resolve().parents[3]

# prompts the user's workflow fed into the image model on 2026-12-15/16
# (output jpg metadata, node "easy showAnything"), runs where TagsGenerator
# was bypassed, so they are wildcard output alone -- exactly what the
# generator receives as its input
REPRESENTATIVE = [
    "li sushang \\(jade knight\\), (bored:1.1), (jitome:1.1), real world location, tree, school, school swimsuit, stairs, cherry blossoms, window, petals, wind, alternate costume, knees out of frame, dutch angle",
    "li sushang \\(jade knight\\), :d, heart, real world location, onsen, (steam:1.1), (wet:1.1), bamboo fence, dark background, nipples, pussy, alternate costume, school swimsuit, cowboy shot, from above, looking up, facing to the side",
    "li sushang \\(jade knight\\), expressionless, real world location, day, lens flare, bird, butterfly, suspension bridge, river, tree, alternate costume, school swimsuit, cowboy shot, from below",
    "li sushang \\(jade knight\\), smug, raised eyebrow, real world location, lamppost, from inside, plant, alternate costume, school uniform, winter, knees out of frame, dutch angle, profile",
    "li sushang \\(jade knight\\), happy, blush, standing, autumn leaves, holding broom, alternate costume, miko, wide shot, three quarter view",
]

# ten base prompts: the 2026-10-29 workflow prompts of issue #88 (first
# tags of produced images) plus three this issue was measured on
PROMPTS = [
    "1girl, kitchen, apron",
    "1girl, solo, school swimsuit, strap slip, outdoors",
    "multiple girls, li sushang \\(jade knight\\), (seductive smile:1.21), real world location, camping, campfire, tent, carpet, forest, lantern, dark background, alternate costume, friend, school swimsuit, strap slip",
    "dutch angle, curtains, ocean, day",
    "from side, (looking to the side:1.1), sunset, outdoors, rock",
    "profile, cigarette, backlighting, from side, cropped head",
    "teddy bear, balloon, bedroom, indoors",
    "motor vehicle, military vehicle, tank, car, vehicle focus",
    "from below, day, cloud, outdoors, sky, contrail",
    "dutch angle, pillar, indoors, window, wooden floor, reflection",
]

# the TagsGenerator widgets of the user's workflow (2026-12-16 screenshot)
USER_SETTINGS = dict(
    n=10,
    auto=False,
    subject=True,
    subject_share=0.1,
    pose=True,
    pose_share=0.5,
    expressions=True,
    expressions_share=0.2,
    body=True,
    body_share=0.05,
    clothes=True,
    clothes_share=0.3,
    background=True,
    background_share=0.1,
    bg_details=True,
    bg_details_share=0.1,
    framing=True,
    framing_share=0.1,
    lift_threshold=0.2,
    momentum=0.1,
    repetition_penalty=2.0,
    rating="all",
    top_k=0,
    top_p=1.0,
    min_p=0.0,
    min_count=100,
)

SEEDS = range(40)
TEMPERATURES = (1.3, 3.0)
FREE = ("expressions", "framing")
SCENE = ("background", "objects", "clothes", "pose")


@pytest.fixture(scope="session")
def pack():
    spec = importlib.util.spec_from_file_location(
        "comfyui_generator_pack",
        PACK_DIR / "__init__.py",
        submodule_search_locations=[str(PACK_DIR)],
    )
    pack = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = pack
    spec.loader.exec_module(pack)
    return pack


@pytest.fixture(scope="session")
def tags_module(pack):
    return sys.modules["comfyui_generator_pack.nodes.tags"]


@pytest.fixture(scope="session")
def suggest_module(pack):
    return sys.modules["comfyui_generator_pack.nodes.lib.tag_suggest"]


@pytest.fixture(scope="session")
def engine(suggest_module):
    return suggest_module.load_suggest()


@pytest.fixture(scope="session")
def draw(tags_module, suggest_module):
    """The sampler under the node's settings, in draw order and before
    post-processing, so every pick can be traced back to the context it
    was drawn from."""
    spec = tags_module._categories_spec(USER_SETTINGS)

    def run(text, seed, temperature):
        return suggest_module.suggest_tags(
            text,
            n=USER_SETTINGS["n"],
            min_count=USER_SETTINGS["min_count"],
            temperature=temperature,
            top_k=USER_SETTINGS["top_k"],
            top_p=USER_SETTINGS["top_p"],
            min_p=USER_SETTINGS["min_p"],
            seed=seed,
            rating=USER_SETTINGS["rating"],
            categories=spec,
            lift_th=USER_SETTINGS["lift_threshold"],
            momentum=USER_SETTINGS["momentum"],
            repetition_penalty=USER_SETTINGS["repetition_penalty"],
        )

    return run


@pytest.fixture(scope="session")
def trace(engine, suggest_module):
    """(category, attracted) for every pick of a draw.

    attracted replays the candidate rule the sampler applied before this
    issue: the pick's lift-log sum over the prompt, plus momentum times
    the picks before it, is above 0. The girl tag the sampler may imply
    is drawn from the seed, so a pick counts as attracted when any of
    those choices would have attracted it.
    """
    np = engine._np
    veto = sys.modules["comfyui_generator_pack.nodes.lib.tag_veto"]
    tier = engine._tier(USER_SETTINGS["rating"])
    source, (cat_of, _) = engine.labels()
    momentum = USER_SETTINGS["momentum"]

    def run(text, picks):
        tags = [veto.normalize(t) for t in veto.split_prompt_tags(text)]
        ids = [engine.index[t] for t in tags if t in engine.index]
        base, _ = engine._log_lift_sum(ids, tier)
        if any(suggest_module._GIRL_COUNT_RE.match(t) for t in tags):
            options = [np.zeros(len(engine.vocab))]
        else:
            options = [
                engine._log_lift_sum([engine.index[g]], tier)[0]
                for g in suggest_module._IMPLIED_FEMALE
                if g in engine.index
            ]
        out, gained = [], np.zeros(len(engine.vocab))
        for tag in picks:
            # sampler output is the vocab spelling with spaces; normalize()
            # would read an emoticon such as ":3" as a weight
            j = engine.index[tag.replace(" ", "_")]
            attracted = any((base + o + gained)[j] > 0 for o in options)
            out.append((source.names[int(cat_of[j])], attracted, tag))
            gained += momentum * engine._log_lift_sum([j], tier)[0]
        return out

    return run


@pytest.fixture(scope="session")
def greedy(suggest_module):
    """Greedy draw of one category: the candidates in prior order."""

    def run(text, category, n=30):
        return suggest_module.suggest_tags(
            text,
            n=n,
            min_count=100,
            temperature=0.0,
            rating="all",
            categories=category,
            lift_th=USER_SETTINGS["lift_threshold"],
            momentum=USER_SETTINGS["momentum"],
            repetition_penalty=USER_SETTINGS["repetition_penalty"],
        )

    return run
