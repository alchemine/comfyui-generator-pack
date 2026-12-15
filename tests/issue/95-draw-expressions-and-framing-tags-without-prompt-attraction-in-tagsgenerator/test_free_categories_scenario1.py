"""
### 이슈
1. 표정과 구도 태그는 프롬프트와 함께 자주 나오는 태그만 후보가 된다.
2. 장소, 소품, 옷, 자세 태그와 충돌 검사는 지금처럼 동작해야 한다.

### 원인 분석
1. 후보 조건이 모든 범주에 프롬프트 태그와의 lift 로그 합이 0보다 클 것을 요구한다.

### 솔루션
1. 표정과 구도 태그만 이 조건을 빼고, 나머지 범주와 충돌 검사는 그대로 둔다.

### 테스트
1. 시나리오: 사용자 설정으로 프롬프트마다 temperature 1.3 과 3.0, seed 40개를 돌린다.
2. 예제 10건 (이슈 #88 의 2026-10-29 워크플로 프롬프트 7건과 이 이슈를 잰 프롬프트 3건): conftest.PROMPTS
    1girl, kitchen, apron
    ... (나머지 9건은 conftest.PROMPTS)
3. 통과 조건:
    - 표정·구도: 프롬프트에 끌리지 않은 태그가 한 번 이상 뽑힌다.
    - 장소·소품·옷·자세: 프롬프트에 끌리지 않은 태그가 뽑히지 않는다.
    - 뽑은 태그를 프롬프트와 함께 TagsConflictFilter(같은 lift_threshold)에 넣으면 지워지는 태그가 없다.
"""

import logging

import pytest

from .conftest import FREE, PROMPTS, SCENE, SEEDS, TEMPERATURES, USER_SETTINGS

CASES = [(text, t) for text in PROMPTS for t in TEMPERATURES]


def _picks(draw, trace, text, temperature):
    return [
        (seed, row)
        for seed in SEEDS
        for row in trace(text, draw(text, seed, temperature))
    ]


@pytest.mark.parametrize("text,temperature", CASES)
def test_expressions_and_framing_reach_unattracted_tags(draw, trace, text, temperature):
    rows = [r for _, r in _picks(draw, trace, text, temperature) if r[0] in FREE]
    logging.getLogger(__name__).warning(
        "%s T%s: %d picks, %d distinct, %d unattracted",
        text[:40],
        temperature,
        len(rows),
        len({r[2] for r in rows}),
        sum(not r[1] for r in rows),
    )
    assert any(not attracted for _, attracted, _ in rows)


@pytest.mark.parametrize("text,temperature", CASES)
def test_scene_categories_stay_attracted(draw, trace, text, temperature):
    stray = [
        r
        for _, r in _picks(draw, trace, text, temperature)
        if r[0] in SCENE and not r[1]
    ]
    assert stray == []


@pytest.mark.parametrize("text,temperature", CASES)
def test_conflict_filter_removes_nothing(pack, tags_module, draw, text, temperature):
    node = pack.NODE_CLASS_MAPPINGS["TagsConflictFilter"]
    removed = []
    for seed in SEEDS:
        picks = [tags_module._escape_brackets(t) for t in draw(text, seed, temperature)]
        full = f"{text}, " + ", ".join(picks)
        kept = node.execute(
            text=full,
            lift_threshold=USER_SETTINGS["lift_threshold"],
            fixed_tags=text,
        )[0]
        kept = set(tags_module._split_tags(kept))
        removed += [(seed, p) for p in picks if p not in kept]
    assert removed == []
