"""
### 이슈
1. 생성 결과에 기준일(2025-01-01) 뒤에 바뀐 태그 이름이 나온다.

### 원인 분석
1. 출력 이름을 기준일 이름으로 바꾸는 단계가 없다.

### 솔루션
1. 생성기가 더하는 태그를 기준일 이름으로 바꾼다. 그림 데이터 이름을 쓰되, 2026 태그 자료에 같은 이름이 있고 cutoff_name 이 다르면 그 이름으로 낸다.

### 테스트
1. 시나리오: 사용자가 워크플로에서 TagsGenerator 로 프롬프트를 늘린다.
2. 예제 11건 (2026-12-07~13 출력 이미지 22장의 프롬프트에서 찾은, 생성기가 더한 기준일 뒤 이름): conftest.RENAMED
    short side ponytail -> short sidetail
    ... (나머지 10건은 conftest.RENAMED)
3. 통과 조건: 생성기가 그 태그를 뽑으면 기준일 이름으로 낸다.
"""

import pytest

from .conftest import RENAMED


@pytest.mark.parametrize("tag,cutoff", sorted(RENAMED.items()))
def test_generator_writes_the_cutoff_name(lib, tag, cutoff):
    engine = lib("tag_suggest").load_suggest()
    i = engine.index[tag.replace(" ", "_")]
    assert engine.output_names[i] == cutoff.replace(" ", "_")
