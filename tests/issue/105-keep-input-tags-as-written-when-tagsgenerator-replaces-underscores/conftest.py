import importlib.util
import sys
from pathlib import Path

import pytest

PACK_DIR = Path(__file__).resolve().parents[3]

# TagsGenerator input of the user's run on 2026-12-19 (image 04915, node 148):
# one line of the composition wildcard, whose last two tags are LoRA trigger
# words. The same line's other branch writes "comic, speech bubble".
SILENT_COMIC = (
    "multiple views, dynamic pose, frame, silent comic, focus line, "
    "comic expression, sound effects, hcr_generator, fcomic_1to1000_pony"
)
SPEECH_BUBBLE = (
    "multiple views, dynamic pose, frame, comic, speech bubble, focus line, "
    "comic expression, sound effects, hcr_generator, fcomic_1to1000_pony"
)
# Artist trigger words of the artists wildcard that carry an underscore.
ARTIST_TRIGGERS = ["nyalia_2025", "xi410_type1", "yukihotaru_type1", "lucifel99_type1"]

# The entries of the user's blacklist (__blacklist/common__) that these
# inputs run into: "comic" inside "fcomic", "20" inside "nyalia 2025".
BLACKLIST = "comic, koma, frame, 20"

# TagsGenerator widgets of that run (node 79)
USER_SETTINGS = dict(
    n=20,
    auto=True,
    subject=True,
    subject_share=0.1,
    pose=True,
    pose_share=0.5,
    expressions=True,
    expressions_share=0.2,
    body=True,
    body_share=0.05,
    clothes=True,
    clothes_share=0.5,
    background=True,
    background_share=0.1,
    bg_details=True,
    bg_details_share=0.1,
    framing=True,
    framing_share=0.1,
    lift_threshold=0.5,
    momentum=0.1,
    repetition_penalty=1.0,
    rating="all",
    temperature=1.0,
    top_k=0,
    top_p=1.0,
    min_p=0.0,
    min_count=100,
    seed=982397814376146,
)


def split(text):
    return [t.strip() for t in text.split(",") if t.strip()]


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
def process(tags_module):
    def run(text, fixed_tags, blacklist=BLACKLIST, **switches):
        switches = {
            "replace_underscores": True,
            "filter_tags": True,
            "filter_subtags": True,
            **switches,
        }
        return tags_module.ProcessTags.execute(
            text=text, blacklist_tags=blacklist, fixed_tags=fixed_tags, **switches
        )[0]

    return run
