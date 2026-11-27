"""겨루기 앞 연출(손질 다섯 설계 5~7절, 2026-11-25). Qt·시계·난수를 쓰지 않는다.

판(Match)이 등장(intro) 앞에 prelude 차례로 돌린다. 그동안 판 시계는 가지 않고 두 사람은 입력을 받지 않으며 맞지 않는다.
길이는 틱으로 정해져 있고 움직임 끄기(Windows '애니메이션 효과')와 무관하다. 꾸밈만 hud가 움직임 끄기에서 뺀다.

- rival(맞수, 6절): 두 부처가 그 겨루기에서 처음 마주 선 판. 15~79틱 먼저 말하는 쪽, 80~144틱 받아치는 쪽이 승리 자세로
  서서 머리 위 말풍선에 한마디(2틱에 한 글자). 연출뿐이라 유리·불리가 없다.
- evolve(무대 변신, 7.1절): 보스 회전 첫 판. 보스 자리에 원래 모습(바탕 캐릭터)이 서 있다가 105틱(빛이 가장 밝을 때)에
  보스로 바뀐다. 빛 모양은 엔딩 장면 ①(보스 → 원래 모습)과 같은 GLOW_SHAPE다. 말풍선(speakers)이 붙으면(보스 말풍선
  설계 5절, 2026-11-27) 120틱부터 보스가 진화 장면의 대사를, 215틱부터 우리 편이 받아치기를 말하고 285틱에 끝난다.
- talk(보스 말풍선): 변신 없이 보스 회전 첫 판(다시 겨루기·저장 이어 하기). 15틱 보스, 110틱 받아치기, 180틱에 끝.
  보스 대사는 RIVAL_LINE_MAX자를 넘으면 두 줄(split_line)로 보인다. 번개는 없다(hud).

look·pose는 그 틱에 대신 그릴 캐릭터와 장이다. Match가 틱마다 Fighter.look·pose에 매기고 그리기가 따른다.
"""
from dataclasses import dataclass

from ministry_fighter.content import RIVAL_LINE_MAX, STATE_FRAMES, Character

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
TALK_TICKS = 180                         # 보스 말풍선만(변신 없음, 약 3.75초)
TALK_FIRST, TALK_SECOND, TALK_END = 15, 110, 175          # 보스·받아치기가 말하기 시작하는 틱, 말풍선이 걷히는 틱
EVOLVE_TALK_TICKS = 285                  # 무대 변신 + 보스 말풍선(약 5.9초)
EVOLVE_TALK_FIRST, EVOLVE_TALK_SECOND, EVOLVE_TALK_END = 120, 215, 280   # 빛이 걷히는 동안(120~150) 말이 시작된다


@dataclass(frozen=True)
class Prelude:
    kind: str                            # "rival"·"evolve"·"talk"
    speakers: tuple = ()                 # ((자리, 대사), …) 말하는 순서대로(rival 둘, evolve 0~2, talk 1~2)
    side: int = 1                        # evolve: 보스 자리
    base: Character | None = None        # evolve: 보스의 바탕 캐릭터(원래 모습)

    @property
    def length(self) -> int:
        if self.kind == "rival":
            return RIVAL_TICKS
        if self.kind == "talk":
            return TALK_TICKS
        return EVOLVE_TALK_TICKS if self.speakers else EVOLVE_TICKS

    @property
    def windows(self) -> tuple:
        """말풍선 차례: (첫째 시작, 둘째 시작, 걷히는 틱). 말풍선이 없는 무대 변신은 ()."""
        if self.kind == "rival":
            return FIRST_FROM, SECOND_FROM, BUBBLE_TO
        if self.kind == "talk":
            return TALK_FIRST, TALK_SECOND, TALK_END
        return (EVOLVE_TALK_FIRST, EVOLVE_TALK_SECOND, EVOLVE_TALK_END) if self.speakers else ()


def rival(speakers: tuple) -> Prelude:
    """맞수 연출. speakers는 말하는 순서대로 (자리, 대사) 둘이고 자리는 0·1 하나씩."""
    speakers = tuple((side, line) for side, line in speakers)
    if len(speakers) != 2 or {side for side, _ in speakers} != {0, 1}:
        raise ValueError(f"맞수 연출은 두 자리가 한마디씩 합니다: {speakers}")
    return Prelude("rival", speakers)


def _talkers(speakers: tuple) -> tuple:
    """말풍선 차례 검사: 0~2개, 둘이면 자리가 0·1 하나씩."""
    speakers = tuple((side, line) for side, line in speakers)
    if len(speakers) > 2 or (len(speakers) == 2 and {side for side, _ in speakers} != {0, 1}):
        raise ValueError(f"보스 말풍선은 두 자리가 한마디씩까지 합니다: {speakers}")
    return speakers


def evolve(side: int, base: Character | None, talk: tuple = ()) -> Prelude:
    """무대 변신. talk((자리, 대사) 0~2개)가 있으면 변신 뒤에 보스 말풍선이 이어진다."""
    return Prelude("evolve", _talkers(talk), side=side, base=base)


def talk(speakers: tuple) -> Prelude:
    """변신 없는 보스 말풍선. speakers는 말하는 순서대로 (자리, 대사) 하나 또는 둘."""
    speakers = _talkers(speakers)
    if not speakers:
        raise ValueError("보스 말풍선에는 말하는 사람이 있어야 합니다")
    return Prelude("talk", speakers)


def split_line(line: str) -> tuple:
    """말풍선 줄 나누기: RIVAL_LINE_MAX자 안이면 한 줄, 넘으면 '. ' 뒤에서, 없으면 가운데에 가장 가까운 띄어쓰기에서
    둘로(나눈 자리의 띄어쓰기는 버린다). 띄어쓰기가 없으면 한 줄."""
    if len(line) <= RIVAL_LINE_MAX:
        return (line,)
    cut = line.find(". ")
    if cut >= 0:
        return line[:cut + 1], line[cut + 2:]
    spaces = [at for at, letter in enumerate(line) if letter == " "]
    if not spaces:
        return (line,)
    cut = min(spaces, key=lambda at: (abs(at - len(line) / 2), at))
    return line[:cut], line[cut + 1:]


def bubble_lines(line: str, shown: str) -> tuple:
    """보일 글(shown, line의 앞부분)을 split_line(line)의 줄 나눔대로 자른 줄들. 아직 안 나온 줄은 넣지 않는다."""
    parts, at = [], 0
    for index, part in enumerate(split_line(line)):
        start = line.index(part, at)
        if index and len(shown) <= start:
            break
        parts.append(shown[start:start + len(part)])
        at = start + len(part)
    return tuple(parts)


def _speaking(prelude: Prelude, tick: int) -> tuple | None:
    """(말하는 자리, 대사, 말 시작 틱) 또는 None."""
    if not prelude.windows or not prelude.speakers:
        return None
    first, second, end = prelude.windows
    if first <= tick < second:
        return (*prelude.speakers[0], first)
    if second <= tick < end and len(prelude.speakers) > 1:
        return (*prelude.speakers[1], second)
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
    """그 틱의 효과음 이름(sfx): 맞수는 말풍선마다 taunt(번개 지지직), 무대 변신은 몸이 바뀌는 틱에 transform,
    보스 말풍선(talk·변신 뒤)은 말풍선마다 speak(톡톡만)."""
    if prelude.kind == "evolve" and tick == EVOLVE_SWAP:
        return ("transform",)
    starts = prelude.windows[:len(prelude.speakers)] if prelude.windows else ()
    if tick in starts:
        return ("taunt",) if prelude.kind == "rival" else ("speak",)
    return ()
