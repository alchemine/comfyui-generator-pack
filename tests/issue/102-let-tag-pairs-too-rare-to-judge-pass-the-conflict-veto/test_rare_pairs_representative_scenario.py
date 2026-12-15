"""
### 이슈
1. 생성기가 드문 태그를 뽑으면 그 태그가 뒤 후보 대부분을 충돌로 막는다.

### 원인 분석
1. 같이 나온 적 없는 쌍은 lift 0 으로 어떤 lift_threshold 에서도 막는데, 그중 99.2%는 같이 나올 기대 횟수가 3 미만이라 충돌인지 글이 적어서인지 구별할 수 없다.

### 솔루션
1. 생성기가 뽑은 태그와는, 같이 나온 적 없는 쌍이라도 기대 횟수가 3 미만이면 충돌로 보지 않는다. 프롬프트에 적은 태그는 지금처럼 판정한다.

### 테스트
1. 사용자가 하는 일: TagsGenerator 를 lift_threshold 0.2 로 돌린다.
2. 예제 6건: 이슈 #95 기준 프롬프트에서 solo 글이 가장 적은 태그 (conftest.RARE_PROMPT_TAGS)
    camping, campfire, tent, cropped head, real world location, tank
3. 통과 조건:
    - 생성기가 그 태그를 뽑았으면, 사람 수가 아닌 어휘의 절반 미만만 막는다.
    - 프롬프트에 적었으면, 지금처럼 절반 넘게 막는다.
"""

import numpy as np
import pytest

from .conftest import RARE_PROMPT_TAGS


def blocked_share(lib, veto, tag, drawn):
    ref = lib("tag_veto").normalize(tag)
    others = np.nonzero(~veto._is_subject_row)[0]
    others = others[others != veto.index[ref]]
    return veto.conflict_mask(others, ref, lift_th=0.2, drawn=drawn).mean()


@pytest.mark.parametrize("tag", RARE_PROMPT_TAGS)
def test_a_rare_drawn_tag_leaves_most_of_the_vocabulary(lib, veto, tag):
    assert blocked_share(lib, veto, tag, drawn=True) < 0.5


@pytest.mark.parametrize("tag", RARE_PROMPT_TAGS)
def test_a_rare_prompt_tag_still_rules_out_what_never_met_it(lib, veto, tag):
    assert blocked_share(lib, veto, tag, drawn=False) > 0.5
