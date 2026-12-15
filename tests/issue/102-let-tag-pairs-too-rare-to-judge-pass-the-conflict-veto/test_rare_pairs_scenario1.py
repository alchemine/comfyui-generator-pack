"""
### 이슈
1. 같이 나온 적 없는 쌍을 근거가 있든 없든 모두 막는다.

### 원인 분석
1. 같이 나온 적 없는 쌍은 lift 0 으로 보아, 같이 나올 기대 횟수와 상관없이 막는다.

### 솔루션
1. 생성기가 뽑은 태그와는, 기대 횟수가 3 이상인데 같이 나온 적 없는 쌍만 막는다(solo 로 판정할 때는 전체 글에서 그런 쌍도). 프롬프트에 적은 태그와는 지금처럼 모두 막는다.

### 테스트
1. 사용자가 하는 일: TagsConflictFilter 에 두 태그를 넣는다. 한쪽은 생성 태그, 다른 쪽은 생성 태그(drawn) 또는 fixed_tags.
2. 예제: 충돌 벤치마크에서 라벨을 단 쌍 (conftest)
    - 기대 3 이상인 충돌 12쌍: 어느 쪽이든 막는다 (예: crossed arms / steepled fingers, 기대 43.0)
    - 기대 3 미만인 문제없는 쌍 8쌍 (dataset-fpr 의 그런 쌍 전부): 생성 태그끼리는 막지 않는다 (예: nervous smile / thinking, 기대 1.11)
    - solo 글에서 기대 3 미만인 충돌 2쌍: fixed_tags 와는 막는다
      - desert / kitchen: 전체 글에서 기대 3.22번인데 같이 나온 적 없어, 생성 태그끼리도 막는다
      - hime cut / mohawk: 생성 태그끼리는 막지 않게 된다 (xfail, 이 변경이 내주는 것)
    - 사용자가 적은 드문 태그가 막아 주던 쌍 3쌍 (#83 예제 `affectionate`, `motherly`): fixed_tags 와는 막는다
3. 통과 조건: 막을 쌍은 lift 0, 막지 않을 쌍은 pair_lift 가 None.
"""

import pytest

from .conftest import (
    COMPATIBLE_TOO_RARE,
    CONFLICTS_TOO_RARE,
    CONFLICTS_WITH_ALL_POST_EVIDENCE,
    CONFLICTS_WITH_EVIDENCE,
    GUARDED_BY_PROMPT,
)


def lift(lib, veto, a, b, drawn):
    norm = lib("tag_veto").normalize
    return veto.pair_lift(norm(a), norm(b), drawn=drawn)


@pytest.mark.parametrize("drawn", [False, True])
@pytest.mark.parametrize("a,b", CONFLICTS_WITH_EVIDENCE)
def test_a_conflict_with_evidence_is_vetoed(lib, veto, a, b, drawn):
    assert lift(lib, veto, a, b, drawn) == 0.0


@pytest.mark.parametrize("a,b", COMPATIBLE_TOO_RARE)
def test_a_compatible_pair_too_rare_to_judge_passes_between_drawn_tags(lib, veto, a, b):
    assert lift(lib, veto, a, b, drawn=True) is None


@pytest.mark.parametrize(
    "a,b", CONFLICTS_WITH_ALL_POST_EVIDENCE + CONFLICTS_TOO_RARE + GUARDED_BY_PROMPT
)
def test_a_prompt_tag_still_vetoes_what_never_met_it(lib, veto, a, b):
    assert lift(lib, veto, a, b, drawn=False) == 0.0


@pytest.mark.parametrize("a,b", CONFLICTS_WITH_ALL_POST_EVIDENCE)
def test_never_seen_across_all_posts_is_vetoed_between_drawn_tags(lib, veto, a, b):
    assert lift(lib, veto, a, b, drawn=True) == 0.0


@pytest.mark.xfail(
    strict=True, reason="expected together under 3 times: no evidence either way"
)
@pytest.mark.parametrize("a,b", CONFLICTS_TOO_RARE)
def test_a_conflict_too_rare_to_judge_is_no_longer_vetoed_between_drawn_tags(
    lib, veto, a, b
):
    assert lift(lib, veto, a, b, drawn=True) == 0.0
