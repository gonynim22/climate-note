"""겨루기 앞 연출(손질 다섯 설계 5~7절, 2026-11-25). Qt·시계·난수를 쓰지 않는다.

판(Match)이 등장(intro) 앞에 prelude 차례로 돌린다. 그동안 판 시계는 가지 않고 두 사람은 입력을 받지 않으며 맞지 않는다.
길이는 틱으로 정해져 있고 움직임 끄기(Windows '애니메이션 효과')와 무관하다. 꾸밈만 hud가 움직임 끄기에서 뺀다.

- rival(맞수, 6절): 두 부처가 그 겨루기에서 처음 마주 선 판. 15~79틱 먼저 말하는 쪽, 80~144틱 받아치는 쪽이 승리 자세로
  서서 머리 위 말풍선에 한마디(2틱에 한 글자). 연출뿐이라 유리·불리가 없다.
- evolve(무대 변신, 7.1절): 보스 회전 첫 판. 보스 자리에 원래 모습(바탕 캐릭터)이 서 있다가 105틱(빛이 가장 밝을 때)에
  보스로 바뀐다. 빛 모양은 엔딩 장면 ①(보스 → 원래 모습)과 같은 GLOW_SHAPE다.

look·pose는 그 틱에 대신 그릴 캐릭터와 장이다. Match가 틱마다 Fighter.look·pose에 매기고 그리기가 따른다.
"""
from dataclasses import dataclass

from ministry_fighter.content import STATE_FRAMES, Character

RIVAL_TICKS = 150                        # 맞수 연출(겨루는 화면 48틱/초라 약 3.1초)
FIRST_FROM, SECOND_FROM, BUBBLE_TO = 15, 80, 145      # 첫째·둘째가 말하기 시작하는 틱, 말풍선이 걷히는 틱
CHAR_TICKS = 2                           # 말풍선 글이 한 글자 나오는 틱
EVOLVE_TICKS = 150                       # 무대 변신(약 3.1초, 몸은 105틱 = 약 2.2초에 바뀐다)
EVOLVE_SWAP = 105                        # 원래 모습 → 보스(빛이 가장 밝은 틱)
AURA_TO = 90                             # 발밑에서 보스 대표색 기운이 차오르는 끝 틱
GLOW_FROM, GLOW_TO = 90, 150             # 흰 빛이 몸을 감쌌다 걷힘
GLOW_SHAPE = ((-10, -58, 20, 60), (-16, -52, 32, 50), (-20, -44, 40, 36))  # 겹친 세 상자: 가운데가 진한 둥근 빛(발 기준)
GLOW_PEAK = 110                          # 빛의 가장 진한 알파(세 상자 합)
POSE_TICKS = 5                           # 자세 장 바꾸기(Fighter._frame과 같다)


@dataclass(frozen=True)
class Prelude:
    kind: str                            # "rival"·"evolve"
    speakers: tuple = ()                 # rival: ((자리, 대사), (자리, 대사)) 말하는 순서대로
    side: int = 1                        # evolve: 보스 자리
    base: Character | None = None        # evolve: 보스의 바탕 캐릭터(원래 모습)

    @property
    def length(self) -> int:
        return RIVAL_TICKS if self.kind == "rival" else EVOLVE_TICKS


def rival(speakers: tuple) -> Prelude:
    """맞수 연출. speakers는 말하는 순서대로 (자리, 대사) 둘이고 자리는 0·1 하나씩."""
    speakers = tuple((side, line) for side, line in speakers)
    if len(speakers) != 2 or {side for side, _ in speakers} != {0, 1}:
        raise ValueError(f"맞수 연출은 두 자리가 한마디씩 합니다: {speakers}")
    return Prelude("rival", speakers)


def evolve(side: int, base: Character | None) -> Prelude:
    return Prelude("evolve", side=side, base=base)


def _speaking(prelude: Prelude, tick: int) -> tuple | None:
    """(말하는 자리, 대사, 말 시작 틱) 또는 None."""
    if prelude.kind != "rival":
        return None
    if FIRST_FROM <= tick < SECOND_FROM:
        return (*prelude.speakers[0], FIRST_FROM)
    if SECOND_FROM <= tick < BUBBLE_TO:
        return (*prelude.speakers[1], SECOND_FROM)
    return None


def look(prelude: Prelude, side: int, tick: int) -> Character | None:
    """그 틱에 그 자리에 대신 그릴 캐릭터(없으면 None = 제 모습)."""
    if prelude.kind == "evolve" and side == prelude.side and tick < EVOLVE_SWAP:
        return prelude.base
    return None


def pose(prelude: Prelude, side: int, tick: int) -> tuple:
    """그 틱에 그 자리에 그릴 (동작, 장): 말하는 쪽은 승리 자세, 나머지는 서 있기."""
    speaking = _speaking(prelude, tick)
    if speaking is not None and speaking[0] == side:
        return "win", (tick - speaking[2]) // POSE_TICKS % STATE_FRAMES["win"]
    return "idle", tick // POSE_TICKS % STATE_FRAMES["idle"]


def speech(prelude: Prelude, tick: int, motion: bool) -> tuple | None:
    """(말하는 자리, 지금 보일 글): 2틱에 한 글자씩, 움직임 끄기면 한 번에 다. 말풍선이 없으면 None."""
    speaking = _speaking(prelude, tick)
    if speaking is None:
        return None
    side, line, start = speaking
    return side, (line[:(tick - start) // CHAR_TICKS + 1] if motion else line)


def sounds(prelude: Prelude, tick: int) -> tuple:
    """그 틱의 효과음 이름(sfx): 맞수는 말풍선마다 taunt, 무대 변신은 몸이 바뀌는 틱에 transform."""
    if prelude.kind == "rival" and tick in (FIRST_FROM, SECOND_FROM):
        return ("taunt",)
    if prelude.kind == "evolve" and tick == EVOLVE_SWAP:
        return ("transform",)
    return ()
