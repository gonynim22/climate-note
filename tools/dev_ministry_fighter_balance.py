"""「정부대전」 난이도·균형 재기(개발 도구): 컴퓨터 상대의 재현용 주사위.

- `SeededDice`는 시험과 개발 도구가 컴퓨터 상대에 넣는 재현용 주사위다. 같은 씨앗이면 같은 판이 나온다.
  배포 코드(`ministry_fighter/`)에는 이런 생성기를 두지 않는다. 게임은 `cpu.SecretDice`(secrets)를 쓴다.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""


class SeededDice:
    """씨앗으로 정해지는 주사위(선형 합동 생성기). randbelow(n)은 0 이상 n 미만."""

    def __init__(self, seed: int):
        self._state = seed & 0x7FFFFFFF

    def randbelow(self, n: int) -> int:
        self._state = (self._state * 1103515245 + 12345) & 0x7FFFFFFF
        return (self._state >> 8) % n
