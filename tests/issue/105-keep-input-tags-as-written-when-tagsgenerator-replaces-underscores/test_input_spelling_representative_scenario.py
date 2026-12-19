"""
### 이슈
1. TagsGenerator 의 text 출력에서 입력 태그의 밑줄이 공백으로 바뀌고, blacklist 에 걸린 입력 태그가 지워진다.

### 원인 분석
1. 후처리가 입력 태그의 밑줄까지 바꾼 뒤, 밑줄이 남은 입력과 견줘 입력 태그인지 판정한다. 글자가 달라진 입력 태그는 보호를 잃고 blacklist 검사를 받는다.

### 솔루션
1. 입력 태그는 밑줄을 바꾼 모양으로 견주되, 출력에는 적힌 모양 그대로 돌려놓는다.

### 테스트
1. 사용자가 하는 일: 밑줄이 든 태그(LoRA 트리거, 작가 이름)를 넣고 TagsGenerator 를 돌린다.
2. 예제 6건 (conftest): 사용자의 2026-12-19 실행 입력(SILENT_COMIC), 같은 와일드카드 줄의 다른 갈래(SPEECH_BUBBLE), artists 와일드카드의 작가 트리거 4개
3. 위젯은 그 실행의 설정(USER_SETTINGS), blacklist 는 사용자 blacklist 에서 이 입력에 걸리는 항목(BLACKLIST)
4. 통과 조건: text 출력의 앞부분이 입력 태그와 글자까지 같고, 생성된 태그에 입력 태그의 밑줄만 바꾼 모양이 없다.
"""

import pytest

from .conftest import (
    ARTIST_TRIGGERS,
    BLACKLIST,
    SILENT_COMIC,
    SPEECH_BUBBLE,
    USER_SETTINGS,
    split,
)

INPUTS = [SILENT_COMIC, SPEECH_BUBBLE, *ARTIST_TRIGGERS]


@pytest.mark.parametrize("text", INPUTS)
def test_the_input_comes_back_as_written(pack, text):
    out, generated = pack.NODE_CLASS_MAPPINGS["TagsGenerator"].execute(
        text=text, blacklist=BLACKLIST, **USER_SETTINGS
    )
    written = split(text)
    assert split(out)[: len(written)] == written
    respelled = {t.replace("_", " ") for t in written if "_" in t}
    assert not respelled & set(split(generated))
