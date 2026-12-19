"""
### 이슈
1. 후처리(ProcessTags)가 고정 태그(TagsGenerator 의 입력)의 밑줄을 공백으로 바꾸고, 그렇게 바뀐 고정 태그를 blacklist 로 지운다.

### 원인 분석
1. 밑줄을 텍스트에서만 바꾸고 고정 태그 목록에서는 바꾸지 않아, 바뀐 고정 태그가 목록과 글자가 달라져 보호를 잃는다.

### 솔루션
1. 고정 태그 목록도 같은 모양으로 바꿔 견주고, 출력에서는 고정 태그를 적힌 모양으로 돌려놓는다.

### 테스트
1. 사용자가 하는 일: TagsGenerator 가 입력을 고정 태그로 두고 후처리를 돌린다.
2. 예제 14건: 사용자의 입력(SILENT_COMIC)을 기준으로 한 축씩 바꾼다.
    - 고정 태그가 적힌 대로 남는다: 기준, 맨 앞에 둔 경우, 가중치, 괄호, BREAK 옆, 작가 트리거 2개
    - 생성된 태그가 고정 태그의 밑줄만 바꾼 모양이면 하나로 합쳐 적힌 모양으로 남는다
    - 고칠 대상이 아니라 그대로여야 하는 것: 고정 태그에 묻히는 생성 태그는 지워진다, 고정이 아닌 태그는 밑줄이 바뀐다, 고정이 아닌 태그는 blacklist 로 지워진다, replace_underscores 를 끄면 아무것도 바뀌지 않는다, filter_tags 를 꺼도 고정 태그는 적힌 대로다, 고정 태그가 없으면 이전과 같다
3. 통과 조건: 예제마다 적은 출력과 같다.
"""

import pytest

from .conftest import BLACKLIST, SILENT_COMIC, split

BASE = SILENT_COMIC
HEAD = "multiple views, dynamic pose, frame, silent comic, focus line, comic expression, sound effects"


KEPT = [
    ("base", BASE, BASE, {}, BASE),
    (
        "first",
        "hcr_generator, " + HEAD + ", fcomic_1to1000_pony",
        "hcr_generator, " + HEAD + ", fcomic_1to1000_pony",
        {},
        "hcr_generator, " + HEAD + ", fcomic_1to1000_pony",
    ),
    (
        "weighted",
        HEAD + ", (hcr_generator:1.2), fcomic_1to1000_pony",
        HEAD + ", (hcr_generator:1.2), fcomic_1to1000_pony",
        {},
        HEAD + ", (hcr_generator:1.2), fcomic_1to1000_pony",
    ),
    (
        "parenthesized",
        HEAD + ", hcr_generator, (fcomic_1to1000_pony)",
        HEAD + ", hcr_generator, (fcomic_1to1000_pony)",
        {},
        HEAD + ", hcr_generator, (fcomic_1to1000_pony:1.1)",
    ),
    (
        "next to BREAK",
        HEAD + ", hcr_generator BREAK fcomic_1to1000_pony",
        HEAD + ", hcr_generator BREAK fcomic_1to1000_pony",
        {},
        HEAD + ", hcr_generator BREAK fcomic_1to1000_pony",
    ),
    ("artist alone", "nyalia_2025", "nyalia_2025", {}, "nyalia_2025"),
    (
        "artist with tags",
        "xi410_type1, 1girl",
        "xi410_type1, 1girl",
        {},
        "xi410_type1, 1girl",
    ),
    (
        "respelled duplicate",
        BASE + ", hcr generator, 1boy",
        BASE,
        {},
        BASE + ", 1boy",
    ),
    (
        "filter_tags off",
        BASE,
        BASE,
        {"filter_tags": False},
        BASE,
    ),
]

UNCHANGED = [
    ("subtag of a fixed tag", BASE + ", generator", BASE, {}, BASE),
    (
        "unfixed underscore tag",
        BASE + ", speech_bubble",
        BASE,
        {},
        BASE + ", speech bubble",
    ),
    ("unfixed blacklisted tag", BASE + ", 4koma", BASE, {}, BASE),
    (
        "replace_underscores off",
        BASE,
        BASE,
        {"replace_underscores": False},
        BASE,
    ),
    (
        "no fixed tags",
        BASE,
        "",
        {},
        "multiple views, dynamic pose, focus line, sound effects, hcr generator",
    ),
]

CASES = KEPT + UNCHANGED


@pytest.mark.parametrize(
    "text, fixed, switches, expected",
    [c[1:] for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_fixed_tags_come_back_as_written(process, text, fixed, switches, expected):
    assert split(process(text, fixed, BLACKLIST, **switches)) == split(expected)
