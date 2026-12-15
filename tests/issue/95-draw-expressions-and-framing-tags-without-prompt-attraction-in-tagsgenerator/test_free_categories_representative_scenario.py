"""
### 이슈
1. 표정과 구도 태그는 프롬프트와 함께 자주 나오는 태그만 후보가 되어, seed 를 바꿔도 같은 표정과 구도가 되풀이된다.

### 원인 분석
1. 후보 조건이 모든 범주에 프롬프트 태그와의 lift 로그 합이 0보다 클 것을 요구한다.

### 솔루션
1. 표정과 구도 태그는 프롬프트에 끌리지 않아도 후보가 된다. 충돌 검사는 그대로다.

### 테스트
1. 시나리오: 사용자가 워크플로의 TagsGenerator 를 화면 설정(temperature 3.0, n 10, 범주 몫 화면값)으로 seed 를 바꿔 가며 돌린다.
2. 예제 5건 (2026-12-15/16 출력 jpg 메타데이터의 프롬프트, TagsGenerator 를 끈 실행이라 와일드카드만 풀린 입력): conftest.REPRESENTATIVE
    li sushang \\(jade knight\\), (bored:1.1), (jitome:1.1), real world location, tree, school, school swimsuit, ...
    ... (나머지 4건은 conftest.REPRESENTATIVE)
3. 통과 조건: seed 40개에서 프롬프트에 끌리지 않은 표정·구도 태그가 한 번 이상 뽑힌다. 뽑힌 표정·구도의 서로 다른 개수를 출력한다.
"""

import logging
from collections import Counter

import pytest

from .conftest import FREE, REPRESENTATIVE, SEEDS


@pytest.mark.parametrize("text", REPRESENTATIVE)
def test_unattracted_expressions_and_framing_are_drawn(draw, trace, text):
    free, unattracted = Counter(), 0
    for seed in SEEDS:
        for category, attracted, tag in trace(text, draw(text, seed, 3.0)):
            if category in FREE:
                free[tag] += 1
                unattracted += not attracted
    logging.getLogger(__name__).warning(
        "%s: expressions+framing %d picks, %d distinct, %d unattracted, top %s",
        text[:60],
        sum(free.values()),
        len(free),
        unattracted,
        free.most_common(5),
    )
    assert unattracted > 0
