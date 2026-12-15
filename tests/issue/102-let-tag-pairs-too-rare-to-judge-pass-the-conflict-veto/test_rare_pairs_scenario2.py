"""
### 이슈
1. 드문 태그를 뽑으면 그 뒤 후보가 크게 줄어, 같은 프롬프트에서 비슷한 태그만 나온다.

### 원인 분석
1. 뽑은 태그는 곧 충돌 판정의 참조가 되고, 드문 참조는 기대 3 미만인 never 쌍으로 어휘 대부분을 막는다.

### 솔루션
1. 뽑은 태그와는 기대 3 미만인 never 쌍을 막지 않아, 드문 태그를 뽑아도 후보가 남는다.

### 테스트
1. 사용자가 하는 일: 사용자의 워크플로 설정(lift_threshold 0.2, momentum 0.1, temperature 3.0)으로 seed 20개를 돌린다.
2. 예제 10건: 이슈 #95 기준 프롬프트 (conftest.PROMPTS)
    1girl, kitchen, apron
    ... (나머지 9건은 conftest.PROMPTS)
3. 통과 조건: 10개 프롬프트에서 생성기가 더한 서로 다른 태그 수의 합이 변경 전(conftest.DISTINCT_BEFORE, 합 1,429)보다 많다.
   한 프롬프트의 수는 seed 20개의 우연에 따라 오르내리므로 프롬프트마다 비교하지 않는다.
"""

from .conftest import DISTINCT_BEFORE, PROMPTS, SEEDS, USER_SETTINGS


def test_more_distinct_tags_on_the_users_settings(pack):
    node = pack.NODE_CLASS_MAPPINGS["TagsGenerator"]
    after = []
    for text in PROMPTS:
        tags = {
            t.strip()
            for seed in SEEDS
            for t in node.execute(text=text, seed=seed, **USER_SETTINGS)[1].split(",")
            if t.strip()
        }
        after.append(len(tags))
    assert sum(after) > sum(DISTINCT_BEFORE)
