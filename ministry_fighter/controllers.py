"""연습 상대: 정해진 대로만 움직인다(컴퓨터 상대는 다음 단계). Qt를 쓰지 않는다.

frame(match, side)가 그 틱의 입력을 낸다. side는 match.fighters에서의 자리(0 왼쪽, 1 오른쪽)다.
"""
from ministry_fighter.inputs import InputFrame

KINDS = ("stand", "crouch", "block", "jump", "attack")
CYCLE = 90              # 번갈아 치기의 한 동작 간격(틱)
_BREEZE = (InputFrame(2), InputFrame(3), InputFrame(6, True, False, True, False))


class Dummy:
    def __init__(self, kind: str = "stand"):
        if kind not in KINDS:
            raise ValueError(f"모르는 연습 상대: {kind}")
        self.kind = kind

    def frame(self, match, side: int) -> InputFrame:
        if self.kind == "crouch":
            return InputFrame(2)
        if self.kind == "block":                 # 공중에서 오는 공격은 서서, 나머지는 앉아서 막는다
            other = match.fighters[1 - side]
            return InputFrame(4 if other.y > 0 else 1)
        if self.kind == "jump":
            return InputFrame(8)
        if self.kind == "attack":                # 가볍게 → 세게 → 산들바람을 차례로
            which, beat = match.clock // CYCLE % 3, match.clock % CYCLE
            if which == 2:
                return _BREEZE[beat] if beat < len(_BREEZE) else InputFrame()
            if beat == 0:
                return InputFrame(5, which == 0, which == 1, which == 0, which == 1)
        return InputFrame()
