import importlib.util
import sys
from pathlib import Path

import pytest

PACK_DIR = Path(__file__).resolve().parents[3]

# Prompt tags of the issue #95 base prompts (2026-10-29 workflow prompts and
# three measured prompts) with the fewest solo posts in the 2026 dump. At
# lift_threshold 0.2 each ruled out 80-93% of the non-subject vocabulary on
# its own, almost all of it pairs never seen together and expected together
# fewer than 3 times.
RARE_PROMPT_TAGS = {
    "camping": 184,
    "campfire": 400,
    "tent": 610,
    "cropped head": 659,
    "real world location": 1116,
    "tank": 2734,
}

# Labeled pairs of the conflict benchmark (playground/tag-conflict-filter/
# benchmark), never seen together in solo posts. E is the expected count.
# Conflicts with E >= 3: the data does say they do not meet (dataset-metric).
CONFLICTS_WITH_EVIDENCE = [
    ("hands in pockets", "holding broom"),  # E 11.7
    ("cropped shoulders", "hip focus"),  # E 7.0
    ("black sclera", "solid oval eyes"),  # E 5.2
    (":<", ";q"),  # E 12.1
    ("blazer", "naked sheet"),  # E 9.5
    ("own hands clasped", "waving"),  # E 20.4
    ("muscular female", "toned male"),  # E 22.8
    ("crossed arms", "steepled fingers"),  # E 43.0
    ("naked kimono", "tank top"),  # E 13.1
    ("albino", "black skin"),  # E 3.5
    ("scowl", "seductive smile"),  # E 3.7
    ("no nose", "snout"),  # E 9.3
]
# Compatible pairs with E < 3, drawn as often as generated (dataset-fpr: all 8 such pairs).
COMPATIBLE_TOO_RARE = [
    ("groping", "ripples"),  # E 2.25
    ("nervous smile", "thinking"),  # E 1.11
    ("groping", "puff of air"),  # E 0.98
    ("eye trail", "fireworks"),  # E 2.32
    ("open pants", "soap bubbles"),  # E 0.84
    ("crotchless panties", "facing to the side"),  # E 0.79
    ("raised eyebrow", "tankini"),  # E 1.05
    ("caustics", "groping"),  # E 0.63
]
# Conflicts with E < 3 in solo posts (dataset-metric). desert / kitchen was
# expected 3.22 times across all posts and never seen there, so it stays
# vetoed between drawn tags; hime cut / mohawk (all posts: seen, lift >= 1)
# is what the change gives up.
CONFLICTS_WITH_ALL_POST_EVIDENCE = [("desert", "kitchen")]  # E solo 1.14, all 3.22
CONFLICTS_TOO_RARE = [("hime cut", "mohawk")]  # E solo 2.35
# What the rare prompt tags of the #83 example (__fm__ wildcard) keep out:
# all posts, E 1.2-2.3. Freed, they took over its expressions.
GUARDED_BY_PROMPT = [
    ("moaning", "affectionate"),
    ("torogao", "motherly"),
    ("rolling eyes", "affectionate"),
]

# the base prompts of issue #95 and the TagsGenerator widgets of the user's
# workflow (latest.json, node 79) at the temperature the user draws with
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
    temperature=3.0,
    top_k=0,
    top_p=1.0,
    min_p=0.0,
    min_count=100,
)
SEEDS = range(20)
# distinct tags the generator added over SEEDS before this change, per prompt
DISTINCT_BEFORE = [144, 166, 126, 158, 160, 131, 155, 108, 134, 147]  # sum 1,429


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
def lib(pack):
    return lambda name: sys.modules["comfyui_generator_pack.nodes.lib." + name]


@pytest.fixture(scope="session")
def veto(lib):
    return lib("tag_veto").load_veto()
