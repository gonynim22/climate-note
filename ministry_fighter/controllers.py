"""상대 조종기: 연습 상대(Dummy, 정해진 대로만 움직인다)와 컴퓨터 상대(cpu.Cpu). Qt를 쓰지 않는다.

frame(match, side)가 그 틱의 입력을 낸다. side는 match.fighters에서의 자리(0 왼쪽, 1 오른쪽)다.
"""
from ministry_fighter.cpu import Cpu
from ministry_fighter.inputs import InputFrame, tap

KINDS = ("stand", "crouch", "block", "jump", "attack")
OPPONENTS = KINDS + ("cpu",)
CYCLE = 90              # 번갈아 치기의 한 동작 간격(틱)
_BREEZE = (InputFrame(2), InputFrame(3), tap(6, "main_light"))
_BUTTONS = ("main_light", "main_heavy", "sub_light", "sub_heavy")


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
        if self.kind == "attack":                # 네 단추를 차례로 치고 ↓↘→ 특수기
            which, beat = match.clock // CYCLE % (len(_BUTTONS) + 1), match.clock % CYCLE
            if which == len(_BUTTONS):
                return _BREEZE[beat] if beat < len(_BREEZE) else InputFrame()
            if beat == 0:
                return tap(5, _BUTTONS[which])
        return InputFrame()


def make_opponent(kind: str, level: str = "normal", dice=None):
    """kind가 cpu면 컴퓨터 상대(level 난이도), 아니면 그 종류의 연습 상대."""
    if kind == "cpu":
        return Cpu(level, dice)
    return Dummy(kind)
