import importlib.util
import sys
from pathlib import Path

import pytest

PACK_DIR = Path(__file__).resolve().parents[3]
STATS = PACK_DIR / "resources" / "danbooru2026_v2.npz"

# Tag names the generator added to prompts of the user's workflow although Danbooru renamed
# them after 2025-01-01, with the name of that date (cutoff_name in the 2026 tag CSV): found in the prompts embedded in
# output/2026-12-07 .. 2026-12-13 (22 of 105,650 images), e.g. 2026-12-07_00019.jpg
RENAMED = {
    "short side ponytail": "short sidetail",
    "mdd threesome": "ttm threesome",
    "on tree stump": "sitting on tree stump",
    "holding polearm behind back": "polearm behind back",
    "four-finger heart hands": "4-finger heart hands",
    "breast milk in container": "human milk in container",
    "ffd threesome": "fft threesome",
    "sex with insects": "mushikan",
    "fdd threesome": "ttf threesome",
    "egosearching": "googling yourself",
    "holding unworn helmet": "holding helmet",
}

# the base prompts of issue #95 (2026-10-29 workflow prompts and three measured prompts)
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
    temperature=1.3,
    top_k=0,
    top_p=1.0,
    min_p=0.0,
    min_count=100,
)
SEEDS = range(20)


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
def generate(pack):
    node = pack.NODE_CLASS_MAPPINGS["TagsGenerator"]
    return lambda text, seed: node.execute(text=text, seed=seed, **USER_SETTINGS)[1]
