"""「정부대전」 콤보 재기(개발 도구, 콤보 설계 7절): 보기 콤보의 단계마다 '누를 수 있는 틱 수'를 실제 규칙으로 센다.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_combo.py            # 22명 표(몇 분)
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_combo.py --who climate

- 따로 산수를 하지 않는다. `Match`를 그대로 돌려, 앞 단계가 맞은 틱부터 0~DELAYS틱 뒤에 다음 입력을 넣어 본 모든 경우
  가운데 그 단계의 타격이 콤보로 이어진(콤보 수가 오른) 경우만 센다. 가운데 틱을 골라 다음 단계로 간다.
- 표: 단계별 틱 수(4틱 이상이 목표), 보기 콤보의 타격 수·피해, 끝을 강화판·초필살기로 바꾼 가장 큰 피해, 뜬 상대에게
  가장 빠른 약을 계속 눌렀을 때 눕기까지의 틱(무한 방지), 뜬 상대에게 초필살기를 넣었을 때 맞은 타격 수.
- 띄우는 속도·다시 뜨는 표·올려치기 틱을 바꾸면 이 표를 다시 보고, 값은 설계 4절과 tests/test_ministry_fighter_combo.py에 맞춘다.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
import time
from dataclasses import dataclass
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "src"):                   # `python tools/...` 직접 실행에서 게임과 app_paths를 찾게 한다
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from ministry_fighter import content, cpu, cpu_combo  # noqa: E402
from ministry_fighter.inputs import InputFrame, hold, tap  # noqa: E402
from ministry_fighter.match import Match  # noqa: E402
from ministry_fighter.view_math import SUB  # noqa: E402

# 명단 20명 + 진화 보스 둘(연도판 edition.json 차례). 보스도 연습에서 사람이 고른다(콤보 설계 7절 둘째 묶음).
# 새 캐릭터가 오면 tests/test_ministry_fighter_combo.py가 이 튜플과 연도판이 다르다고 알린다
WHO = ("budget", "finance", "science", "education", "foreign", "unification", "justice", "defense", "interior",
       "veterans", "culture", "agriculture", "industry", "welfare", "climate", "labor", "family", "land", "ocean", "sme",
       "boss_finance", "boss_budget")
SPECIAL = cpu_combo.ENDER                            # 보기 콤보를 끝내는 특수기 커맨드(강 판, 표는 게임 쪽 cpu_combo.py)
ENDERS = ("qcf", "qcb", "charge_up")                 # ender()가 보는 차례
SHORT = cpu_combo.SHORT                              # 뜬 상대에게 강 뒤로 특수기가 안 닿는 넷: 보기 콤보에서 강을 뺀다
GAP = 14                                             # 시작할 때 두 사람 사이(도트): 몸이 맞닿은 거리
AT = 150                                             # 왼쪽 사람 자리(도트). 벽에서 멀다
LEAD_AT = 120                                        # 뛰어들어 시작하는 판의 왼쪽 사람 자리(도트)
DELAYS = 60                                          # 앞 단계가 맞은 뒤 다음 입력까지 기다려 보는 틱(0~59)
SETTLE = 70                                          # 입력을 넣은 뒤 그 단계가 맞는지 지켜보는 틱
ROOM = 4                                             # 단계마다 누를 수 있어야 하는 틱 수(설계 7절)
NEUTRAL = InputFrame()
_edition = None

# 단계: ("normal", 동작 이름) · ("launch",) · ("launch", "taps") · ("command", 커맨드, 단추들)
# 올려치기 입력은 →↓→ + 강(사용자 2026-11-20 "대각선이 어렵다". →를 쥔 채 ↓ 톡 →↘→는 11-21에 뺐다)이고, 두 때로 잰다.
# ("launch",)는 앞 동작이 나오자마자 → 톡, ↓를 미리 넣고 ↓를 쥔 채 기다렸다가 맞은 뒤 → + 강(EARLY, 사람이 콤보 중에
# 넣는 꼴 가운데 가장 이른 것: → 를 늦게 시작할수록 틱이 준다, 설계 12.4절). ("launch", "taps")는 앞 단계가 맞은 뒤에야
# → 톡, ↓, → + 강을 모두 넣는다(TAPS, 가장 빠듯한 꼴).
EARLY, TAPS = cpu_combo.LAUNCH_STEP, ("launch", "taps")
EARLY_TAP = cpu_combo.EARLY_TAP                      # EARLY: 앞 동작이 나온 뒤 → 를 톡 치는 틱(그 뒤는 ↓ 를 쥔다)
LIGHTS = (("normal", "stand_main_light"), ("normal", "stand_sub_light"))


def example(who: str, launch: tuple = EARLY) -> tuple:
    """보기 콤보(설계 2절, 표는 cpu_combo.route): 약 → 약 → 올려치기 → (뜸) → 약 → 강 → 특수기. launch는 올려치기를 넣는 꼴이다.
    SHORT의 넷은 강을 빼고 약 → 특수기로 끝낸다(다섯 단계)."""
    return cpu_combo.route(who, launch)


def _characters() -> dict:
    global _edition
    if _edition is None:
        _edition = content.load_edition(ROOT / "ministry_fighter" / "data")
    return _edition.fighters                        # 명단 + 진화 보스


def start(character, meter: int = 0, lead: tuple | None = None, gap: int = GAP) -> Match:
    """같은 캐릭터 둘이 맞닿아 선 판(왼쪽이 친다, 오른쪽은 가만히 있다).

    lead (사이 도트, 누르는 틱, 단추)를 주면 그 거리에서 앞으로 뛰어들어 공중 기본기를 맞히고 내려선 판이다
    (가장 센 콤보는 뛰어든 타격으로 시작한다). 뛰어든 타격이 맞지 않으면 ValueError. gap은 뛰어들지 않는 판의 사이(도트,
    컴퓨터 콤보의 시작 거리를 잴 때 넓힌다)."""
    game = Match(character, character, intro=False, meter=(meter, 0))
    if lead is None:
        game.fighters[0].x, game.fighters[1].x = AT * SUB, (AT + gap) * SUB
        return game
    gap, press, button = lead
    game.fighters[0].x, game.fighters[1].x = LEAD_AT * SUB, (LEAD_AT + gap) * SUB
    for tick in range(80):
        game.step(hold(9) if tick < 3 else (tap(5, button) if tick == press else NEUTRAL), NEUTRAL)
        if game.combos[0] == 1:
            break
    else:
        raise ValueError(f"{character.id}: 뛰어든 타격이 맞지 않았다")
    for _ in range(30):
        if game.fighters[0].state == "land":
            break
        game.step(NEUTRAL, NEUTRAL)
    return game


def _frames(step: tuple) -> list:
    """한 단계의 입력(틱마다 한 장). 마지막 장이 단추를 누르는 장이다."""
    kind = step[0]
    if kind == "normal":
        posture, button = step[1].split("_", 1)
        return [tap(2 if posture == "crouch" else 5, button)]
    if step == TAPS:                                 # → 톡(두 틱), ↓ 두 틱, → + 강
        return [hold(6), hold(6), hold(2), hold(2), tap(6, "main_heavy")]
    if kind == "launch":                             # → 톡, ↓ 는 앞 단계 동안 미리 넣었다(play가 넣는다): → + 강
        return [tap(6, "main_heavy")]
    return cpu.motion_frames(step[1], step[2])


def _target(character, step: tuple) -> str:
    """그 단계에서 나가야 하는 동작 이름."""
    if step[0] == "normal":
        return step[1]
    if step[0] == "launch":
        return content.LAUNCH
    versions = character.commands[step[1]]
    return versions["ex" if len(step[2]) == 2 else "heavy"]


@dataclass
class Run:
    """콤보 한 번을 돌린 결과."""
    frames: list                 # 왼쪽 사람의 입력(틱마다 한 장)
    landed: int                  # 콤보로 맞은 단계 수(앞에서부터)
    hits: int                    # 콤보 수(마지막 표시)
    damage: int                  # 상대가 잃은 체력
    game: Match


def play(character, steps: tuple, delays: tuple, meter: int = 0, tail: int = 0, lead: tuple | None = None,
         gap: int = GAP) -> Run:
    """steps를 delays대로 넣는다. delays[i]는 앞 단계가 맞은 틱 뒤(첫 단계는 시작 뒤) i번째 단계 입력까지 기다리는 틱.
    어느 단계가 콤보로 맞지 않으면 거기서 멈춘다. tail은 끝난 뒤 더 돌리는 틱(남은 타격을 다 맞힌다).
    lead는 start의 뛰어들기다(그때 frames에는 뛰어든 입력이 들지 않고, 첫 단계도 콤보로 이어져야 한다). gap은 start의 사이."""
    game = start(character, meter, lead, gap)
    left, right = game.fighters
    fed, landed = [], 0

    def step(frame):
        fed.append(frame)
        game.step(frame, NEUTRAL)

    for index, (move, delay) in enumerate(zip(steps, delays)):
        # 올려치기(EARLY) 앞에서는 앞 동작이 나오자마자 → 톡, ↓ 를 미리 넣고 ↓ 를 쥔다(사람도 그렇게 넣는다. 공격 중에는
        # 방향이 몸을 움직이지 않는다). 동작이 나오기 전(착지 중에 누른 단추)에 넣으면 기억된 단추가 앉아 기본기로 나간다.
        # 기다리는 동안에도 ↓ 를 쥔다
        ahead = steps[index + 1] == EARLY if index + 1 < len(steps) else False
        wait = hold(2) if move == EARLY else NEUTRAL
        for _ in range(delay):
            step(wait)
        before = game.combos[0]
        for frame in _frames(move):
            step(frame)
        target, came_out, hit, early = _target(character, move), False, False, 0
        for _ in range(SETTLE):
            came_out = came_out or (left.move is not None and left.move.name == target)
            idle = NEUTRAL
            if ahead and came_out:
                idle, early = (hold(6) if early < EARLY_TAP else hold(2)), early + 1
            if game.combos[0] > before and came_out and ((index == 0 and lead is None) or before > 0):
                hit = True
                break
            if came_out and left.move is None and game.freeze == 0:      # 동작이 끝났는데 맞지 않았다
                break
            step(idle)
        if not hit:
            break
        landed += 1
    for _ in range(tail):
        step(NEUTRAL)
    mark = game.combo_marks[0]
    return Run(fed, landed, mark[0] if mark else 0, right.stats.health - right.health, game)


def _search(character, steps: tuple, meter: int = 0) -> tuple:
    """단계마다 콤보로 이어지는 지연(틱)을 모두 찾고 가운데 값을 골라 나아간다. (단계별 틱 수, 고른 지연들)을 돌려준다.
    첫 단계는 지연 0으로 둔다(재지 않는다). 어느 단계에 길이 없으면 거기서 멈춘다(그 단계 틱 수 0)."""
    chosen, room = [0], []
    for index in range(1, len(steps)):
        good = [delay for delay in range(DELAYS)
                if play(character, steps[:index + 1], (*chosen, delay), meter).landed == index + 1]
        room.append(len(good))
        if not good:
            break
        chosen.append(good[len(good) // 2])
    return room, tuple(chosen)


def windows(who: str, launch: tuple = EARLY) -> list:
    """보기 콤보의 단계마다(첫 단계 빼고 다섯) 누를 수 있는 틱 수. launch는 올려치기를 넣는 꼴이다."""
    return _search(_characters()[who], example(who, launch))[0]


def script(who: str) -> list:
    """단계마다 가운데 틱에 누른 보기 콤보의 입력 대본(왼쪽 사람, 끝까지 맞도록 뒤에 가만히 있는 틱을 붙였다)."""
    character = _characters()[who]
    steps = example(who)
    room, delays = _search(character, steps)
    if len(delays) != len(steps):
        raise ValueError(f"{who}: 보기 콤보가 {len(delays)}단계에서 끊긴다(틱 수 {room})")
    return play(character, steps, delays, tail=90).frames


def route_delays(who: str) -> tuple:
    """컴퓨터 콤보 표(cpu_combo.ROUTE_DELAYS)에 넣을 값: 보기 콤보의 단계마다 누를 수 있는 구간의 가운데 틱. 끝까지 이어지지
    않으면 ValueError."""
    room, delays = _search(_characters()[who], example(who))
    if len(delays) != len(example(who)):
        raise ValueError(f"{who}: 보기 콤보가 {len(delays)}단계에서 끊긴다(틱 수 {room})")
    return delays


def start_limit(who: str, steps: tuple, delays: tuple) -> int:
    """컴퓨터 콤보 표의 시작 거리(cpu_combo.ROUTE_GAP·CHAIN_GAP): 맞닿은 GAP부터 한 도트씩 넓혀 steps가 delays대로 끝까지
    맞는 가장 먼 사이(도트). 맞닿아서도 끊기면 ValueError."""
    character, gap = _characters()[who], GAP
    while play(character, steps, delays, gap=gap + 1).landed == len(steps):
        gap += 1
    if play(character, steps, delays, gap=GAP).landed != len(steps):
        raise ValueError(f"{who}: 맞닿아서도 끝까지 맞지 않는다")
    return gap


def launched(character, meter: int = 0) -> Match:
    """올려치기가 막 맞아 상대가 뜬 판."""
    game = start(character, meter)
    for frame in _frames(TAPS):                          # 사람이 넣는 꼴 그대로: → 톡, ↓, → + 강
        game.step(frame, NEUTRAL)
    for _ in range(40):
        if game.fighters[1].state == "launched":
            return game
        game.step(NEUTRAL, NEUTRAL)
    raise ValueError(f"{character.id}: 올려치기가 맞지 않았다")


def juggle_with(character, step: tuple, meter: int = 100) -> int:
    """뜬 상대에게 step을 넣었을 때 그 동작이 맞힌 타격 수의 최댓값(지연 0~2·DELAYS-1 가운데)."""
    best = 0
    for delay in range(DELAYS * 2):
        game = launched(character, meter)
        for _ in range(delay):
            game.step(NEUTRAL, NEUTRAL)
        before = game.combos[0]
        for frame in _frames(step):
            game.step(frame, NEUTRAL)
        for _ in range(120):
            game.step(NEUTRAL, NEUTRAL)
        mark = game.combo_marks[0]
        if before > 0 and mark is not None and mark[0] > before and game.combos[0] == 0:
            best = max(best, mark[0] - before)
    return best


EX = ("main_light", "main_heavy")                    # 강화판(같은 줄 약·강 함께)
# 찾아 둔 가장 센 콤보(기력 가득): (뛰어들기, 단계들, 지연들). 기후부·국방부는 2026-11-20 검토의 빔 탐색(새 탐색은
# 62·59로 더 약해 그대로 둔다), 나머지는 2026-11-21 search_strongest(넓이 8)가 찾은 길이다. 전수 탐색은 아니다.
# 띄우는 값·기본기 자료·피해 보정을 바꾸면 길이 끊기거나 더 센 길이 생긴다: 다시 찾아 고친다.
STRONGEST = {
    "climate": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "qcf", EX), ("command", "qcf", EX), ("normal", "stand_main_heavy"),
                  ("command", "qcb", ("main_heavy",))),
                 (0, 5, 21, 3, 12, 20, 0)),),
    "defense": (((49, 33, "main_heavy"),
                 (("normal", "stand_main_heavy"), ("launch",), ("command", "qcf", ("main_heavy",)),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "qcb", EX)),
                 (0, 5, 23, 28, 14, 0, 0)),),
    "budget": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 18, 0, 0)),),          # 피해 55
    "finance": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 18, 0, 0)),),          # 피해 57
    "science": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "qcf", EX), ("command", "qcf", EX), ("normal", "stand_main_heavy"),
                  ("command", "qcf", ("main_heavy",))),
                 (0, 0, 22, 0, 12, 18, 0)),),          # 피해 66
    "education": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "qcf", ("main_heavy",)), ("normal", "stand_sub_light"), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 16, 30, 0, 0)),),          # 피해 55
    "foreign": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "qcb", EX)),
                 (0, 0, 22, 20, 14, 0, 0)),),          # 피해 68
    "unification": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 20, 14, 0, 0)),),          # 피해 70
    "justice": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_light"), ("normal", "stand_sub_heavy"), ("normal", "stand_sub_light"),
                  ("command", "qcf", ("main_heavy",))),
                 (0, 0, 22, 22, 0, 16, 0)),            # 피해 58
                (None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 0)),),                     # 피해 59(2026-11-22 법 앞에 평등 치면서 받기, 넓이 8)
    "interior": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("command", "qcf", EX),
                  ("normal", "crouch_main_light"), ("command", "qcf", EX), ("normal", "stand_main_heavy")),
                 (0, 0, 18, 28, 0, 20)),),          # 피해 53
    "veterans": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 18, 14, 0)),),          # 피해 65
    "culture": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "qcf", EX)),
                 (0, 0, 22, 20, 14, 0, 0)),),          # 피해 62
    "agriculture": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 6)),),          # 피해 47
    "industry": ((None,
                 (("normal", "stand_main_heavy"), ("command", "qcf", ("main_heavy",)),
                  ("normal", "stand_main_light"), ("command", "qcf", ("main_heavy",)),
                  ("normal", "stand_main_light"), ("command", "qcf", ("main_heavy",)),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 42, 0, 42, 0, 38)),),          # 피해 61
    "welfare": ((None,
                 (("normal", "stand_main_heavy"), ("command", "qcf", ("main_heavy",)),
                  ("command", "charge_up", ("main_heavy",)), ("command", "qcb", ("main_heavy",)),
                  ("command", "qcf", ("main_heavy",)), ("command", "qcf", EX)),
                 (0, 0, 4, 26, 8, 34)),),          # 피해 72(84에서 건강 검진 강 19 → 13, 2026-11-21 승률 묶음)
    "labor": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 20, 14, 0, 0)),),          # 피해 71
    "family": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "crouch_main_heavy"), ("normal", "stand_main_light"), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 20, 14, 0, 0)),),          # 피해 72(따뜻한 안부 강화판 16 → 12 뒤 다시 찾은 길, 전 길 76 → 70)
    "land": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "qcb", ("main_heavy",)), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 2, 12, 0)),),          # 피해 59
    "ocean": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("normal", "stand_main_light"), ("normal", "stand_main_heavy"), ("command", "qcb", EX)),
                 (0, 0, 22, 18, 0, 0)),),          # 피해 46
    "sme": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 22, 12)),),          # 피해 51
    "boss_finance": ((None,
                 (("normal", "stand_main_heavy"), ("launch",), ("normal", "stand_main_heavy"),
                  ("command", "qcf", EX), ("normal", "stand_main_heavy"), ("command", "qcb", EX)),
                 (0, 0, 22, 0, 8, 14)),),          # 피해 69
    "boss_budget": ((None,
                 (("normal", "stand_main_heavy"), ("command", "qcf", ("main_heavy",)),
                  ("command", "super", ("main_heavy",))),
                 (0, 0, 12)),),          # 피해 56
}


def ender(character, heavy: bool = True) -> str | None:
    """보기 콤보를 끝낼 특수기 커맨드(강 판): ENDERS 가운데 보기 콤보 끝(뜬 상대에게 약 → 강 뒤, heavy가 거짓이면
    약 뒤)에서 누를 수 있는 틱이 가장 많은 것(같으면 ENDERS 차례). 올려치기가 없으면 맞닿아 서서 낸 강 뒤에 이어지는
    처음 것. 없으면 None. 서서 맞는 강 뒤로는 이어져도 뜬 상대에게는 닿지 않는 특수기가 있다(2026-11-21)."""
    best, most = None, 0
    middle = (("normal", "stand_main_light"),) + ((("normal", "stand_main_heavy"),) if heavy else ())
    for motion in ENDERS:
        if motion not in character.commands:
            continue
        ending = ("command", motion, ("main_heavy",))
        if content.LAUNCH in character.commands:
            steps = (*LIGHTS, EARLY, *middle, ending)
        else:
            steps = (("normal", "stand_main_heavy"), ending)
        room, _delays = _search(character, steps)
        count = room[-1] if len(room) == len(steps) - 1 else 0
        if count > most:
            best, most = motion, count
        if count and content.LAUNCH not in character.commands:
            return motion
    return best


STEP_EVERY = 2                                       # search_strongest: 지연은 0~DELAYS-1을 두 틱마다 본다(시간 때문)


def candidates(character) -> list:
    """search_strongest가 단계마다 넣어 보는 것: 땅 기본기 8개, 올려치기(EARLY), 커맨드마다 강 판·강화판, 초필살기."""
    found = [("normal", f"{posture}_{button}") for posture in ("stand", "crouch")
             for button in ("main_light", "sub_light", "main_heavy", "sub_heavy")]
    found.append(EARLY)
    for motion, versions in character.commands.items():
        if motion in (content.LAUNCH, "super"):
            continue
        found.append(("command", motion, ("main_heavy",)))
        if "ex" in versions:
            found.append(("command", motion, EX))
    found.append(("command", "super", ("main_heavy",)))
    return found


def search_strongest(character, width: int = 6, depth: int = 7) -> tuple:
    """기력 가득에서 서서 시작하는 가장 센 콤보를 빔 탐색으로 찾는다: ((None, 단계들, 지연들), 피해).

    단계마다 candidates()를 이어 보고, 이어지는 지연 가운데 가장 이른 것과 가운데 것 둘만 남긴다. 피해(끝난 뒤 60틱을 더
    돌린 값)가 큰 width개를 다음 깊이로 가져간다. 전수 탐색이 아니다(찾은 길은 STRONGEST에 고정해 시험한다).
    뛰어들어 시작하는 길은 찾지 않는다(국방부의 찾아 둔 길은 그대로 둔다). 올려치기는 첫 단계로 넣지 않는다."""
    options = candidates(character)
    beam = [((), ())]
    best = ((None, (), ()), 0)
    seen = set()
    for level in range(depth):
        grown = []
        for steps, delays in beam:
            for step in options:
                if level == 0 and step == EARLY:
                    continue
                tries = (0,) if level == 0 else range(0, DELAYS, STEP_EVERY)
                good = [delay for delay in tries
                        if play(character, (*steps, step), (*delays, delay), meter=100).landed == level + 1]
                for delay in sorted({good[0], good[len(good) // 2]} if good else ()):
                    path = ((*steps, step), (*delays, delay))
                    if path in seen:
                        continue
                    seen.add(path)
                    grown.append((play(character, *path, meter=100, tail=60).damage, path))
        if not grown:
            break
        grown.sort(key=lambda item: -item[0])
        for _damage, (steps, delays) in grown[:3]:
            damage = play(character, steps, delays, meter=100, tail=150).damage
            if damage > best[1]:
                best = ((None, steps, delays), damage)
        # 센 것만 남기면 초필살기·넘어뜨리는 기술로 끝난 막다른 길이 빔을 채운다(2026-11-21 첫 시도: 기후부 38).
        # 마지막 단계 종류마다 가장 센 길 하나씩, 그리고 올려치기로 끝난 길은 피해가 작아도 둘까지 남긴다(받아치기의 시작)
        picked, kinds = [], set()
        for _damage, path in grown:
            if path[0][-1] not in kinds:
                kinds.add(path[0][-1])
                picked.append(path)
        beam = picked[:width]
        beam += [path for _damage, path in grown if path[0][-1] == EARLY and path not in beam][:2]
    return best


def strongest_damage(who: str) -> int:
    """STRONGEST의 길들이 주는 가장 큰 피해. 어느 길이 끝까지 이어지지 않으면 ValueError(숫자가 바뀌어 길이 끊겼다)."""
    character = _characters()[who]
    worst = 0
    for lead, steps, delays in STRONGEST[who]:
        run = play(character, steps, delays, meter=100, tail=150, lead=lead)
        if run.landed != len(steps):
            raise ValueError(f"{who}: 찾아 둔 콤보가 {run.landed}/{len(steps)}단계에서 끊긴다. 다시 찾아 STRONGEST를 고친다")
        worst = max(worst, run.damage)
    return worst


def best_damage(character) -> int:
    """기력 가득에서 보기 콤보의 끝을 특수기 강·강화판·초필살기로 바꾼 것 가운데 가장 큰 피해(끊기면 끊긴 데까지).
    가장 센 콤보는 아니다(그것은 strongest_damage). 보기 콤보를 기력으로 끝냈을 때의 값어치를 본다."""
    who = character.id
    head = example(who)[:-1]
    enders = [("command", SPECIAL[who], ("main_heavy",)), ("command", "super", ("main_heavy",))]
    enders += [("command", motion, ("main_light", "main_heavy")) for motion, versions in character.commands.items()
               if "ex" in versions]
    best = 0
    for ender in enders:
        steps = (*head, ender)
        _room, delays = _search(character, steps, meter=100)
        best = max(best, play(character, steps[:len(delays)], delays, meter=100, tail=150).damage)
    return best


def mash_ticks(character) -> int | None:
    """뜬 상대에게 가장 빠른 약(몸 약)을 한 틱 걸러 계속 눌렀을 때 눕기까지의 틱. 300틱 안에 안 누우면 None."""
    game = launched(character)
    for tick in range(300):
        game.step(tap(5, "sub_light") if tick % 2 else NEUTRAL, NEUTRAL)
        if game.fighters[1].state in ("down", "getup"):
            return tick + 1
    return None


def report(who: str) -> str:
    character = _characters()[who]
    if content.LAUNCH not in character.commands:
        return f"[{who}] 올려치기 없음"
    steps = example(who)
    room, delays = _search(character, steps)
    names = [_target(character, step) for step in steps]
    lines = [f"[{who}] 보기 콤보: {' → '.join(names)}"]
    for name, count, delay in zip(names[1:], room, list(delays[1:]) + [None] * len(room)):
        mark = "" if count >= ROOM else "   ← 모자람"
        lines.append(f"  {name:22s} 누를 수 있는 틱 {count:2d}  (고른 지연 {delay}){mark}")
    lines.append(f"  올려치기를 →↓→(세 번 누름)로 넣을 때 단계별 틱 {windows(who, TAPS)}")
    chain = _search(character, (*LIGHTS, ("normal", "stand_main_heavy"), EARLY))[0]      # 설계 4.1(기록만, 요건 아님)
    lines.append(f"  약 → 약 → 강 → 올려치기 단계별 틱 {chain}")
    if len(delays) == len(steps):
        run = play(character, steps, delays, tail=90)
        lines.append(f"  타격 수 {run.hits}, 피해 {run.damage} / 최대 체력 {character.stats.health}")
    lines.append(f"  보기 콤보를 기력으로 끝낸 피해 {best_damage(character)}")
    if who in STRONGEST:
        lines.append(f"  찾아 둔 가장 센 콤보의 피해 {strongest_damage(who)} (한도 {character.stats.health // 2})")
    lines.append(f"  약 연타로 눕기까지 {mash_ticks(character)}틱")
    super_hits = len(character.moves['super'].hits)
    if super_hits:
        landed = juggle_with(character, ("command", "super", ("main_heavy",)))
        lines.append(f"  뜬 상대에게 초필살기: {landed} / {super_hits}타")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="정부대전 콤보 재기")
    parser.add_argument("--who", choices=WHO, action="append", help="캐릭터(없으면 22명 모두)")
    parser.add_argument("--enders", action="store_true", help="캐릭터마다 ender()가 찾은 끝 특수기만 출력한다")
    parser.add_argument("--strongest", action="store_true",
                        help="캐릭터마다 search_strongest()로 가장 센 콤보를 찾아 STRONGEST에 넣을 꼴로 출력한다(느리다)")
    parser.add_argument("--width", type=int, default=6, help="--strongest: 빔 넓이")
    parser.add_argument("--table", action="store_true",
                        help="캐릭터마다 보기 콤보의 가운데 틱을 cpu_combo.ROUTE_DELAYS에 넣을 꼴로 출력한다(컴퓨터 콤보 표)")
    arguments = parser.parse_args()
    for who in arguments.who or WHO:
        if arguments.strongest:
            began = time.perf_counter()
            (lead, steps, delays), damage = search_strongest(_characters()[who], width=arguments.width)
            print(f"{who}: 피해 {damage} ({time.perf_counter() - began:.0f}초)", flush=True)
            print(f"    {(lead, steps, delays)!r},", flush=True)
        elif arguments.table:
            gaps = (start_limit(who, example(who), cpu_combo.ROUTE_DELAYS[who]),
                    start_limit(who, cpu_combo.chain(who), cpu_combo.CHAIN_DELAYS))
            print(f'    "{who}": {route_delays(who)!r},  # ROUTE_GAP {gaps[0]}, CHAIN_GAP {gaps[1]}', flush=True)
        elif arguments.enders:
            character = _characters()[who]
            print(f"{who}: 약 → 강 뒤 {ender(character)}, 약 뒤 {ender(character, heavy=False)}")
        else:
            print(report(who))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
