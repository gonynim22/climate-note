"""컴퓨터 상대: 사람처럼 키를 눌러 싸운다. Qt·시계를 쓰지 않는다.

- frame(match, side)가 그 틱의 입력(InputFrame, 바라보는 쪽 기준)을 낸다. 연습 상대(controllers.Dummy)와 같은 모양이다.
  규칙을 건너뛰는 특권은 없다: 기술은 사람이 누르는 것과 같은 입력으로만 낸다.
- 상대(자리·상태·동작·탄)는 난이도의 reaction 틱만큼 늦게 본다. 자기 상태는 바로 안다.
- 막기는 위협이 새로 보일 때 한 번만 굴려 정하고, 위협이 사라질 때까지 지킨다(틱마다 굴리면 거의 늘 막게 된다).
- 기본기는 동작 자료(타격 범위)로 고르므로 캐릭터가 늘어도 이 코드를 고치지 않는다.
- 난수는 주입한 주사위(randbelow)만 쓴다. 게임은 SecretDice(secrets)를, 시험·개발 도구는 재현용 주사위를 넣는다.
"""
from collections import deque
from dataclasses import dataclass
import secrets

from ministry_fighter.content import NORMALS
from ministry_fighter.fighter import LOCKED
from ministry_fighter.inputs import InputFrame, hold, tap
from ministry_fighter.match import WALL
from ministry_fighter.view_math import STAGE_W, SUB

HALF_BODY = 7           # 상대 몸 상자의 반 폭(도트). 기본기가 닿는지 볼 때 더한다
REACH_MARGIN = 8        # 상대 동작의 타격 범위 끝에서 이만큼 더 떨어져 있어도 위협으로 본다
JUMP_THREAT = 60        # 이만큼 안에서 뛰어든 상대는 위협이다
SHOT_THREAT = 80        # 나를 향한 탄이 이만큼 안이면 위협이다
FAR = 50                # 이보다 멀면 다가간다
THROW_CHANCE = 25       # 잡을 거리에서 잡기를 고를 확률(%)


@dataclass(frozen=True)
class Level:
    reaction: int       # 상대를 보는 늦음(틱)
    block: int          # 보이는 공격을 막을 확률(%)
    attack: int         # 닿는 거리에서 칠 확률(%)
    special: int        # 칠 때 특수기를 고를 확률(%)
    anti_air: int       # 뛰어드는 상대를 맞받아칠 확률(%)
    rest: tuple         # 결정 사이에 쉬는 틱(최소, 최대)
    combo: bool         # 닿은 기본기를 특수기로 잇는다
    meter: str          # 기력: none(안 씀)·super(필살기만)·all(강화판과 필살기)


LEVELS = {
    "easy": Level(reaction=30, block=15, attack=30, special=10, anti_air=5, rest=(20, 50), combo=False, meter="none"),
    "normal": Level(reaction=16, block=50, attack=60, special=30, anti_air=40, rest=(8, 24), combo=False,
                    meter="super"),
    "hard": Level(reaction=8, block=85, attack=85, special=45, anti_air=80, rest=(2, 10), combo=True, meter="all"),
}


class SecretDice:
    def randbelow(self, n: int) -> int:
        return secrets.randbelow(n)


@dataclass(frozen=True)
class _Seen:
    """reaction 틱 전에 본 상대."""
    x: int
    y: int
    state: str
    move: object        # content.Move | None
    shots: tuple        # 상대 탄 ((x, 방향), ...)


@dataclass(frozen=True)
class _Normal:
    posture: str        # stand·crouch·jump
    button: str
    reach: int          # 타격 범위 앞 끝(도트)
    top: int            # 타격 범위 위 끝(도트)


def normals_of(character) -> tuple:
    result = []
    for name in NORMALS:
        hits = character.moves[name].hits
        if hits:
            posture, button = name.split("_", 1)
            result.append(_Normal(posture, button, max(hit.box[2] for hit in hits), max(hit.box[3] for hit in hits)))
    return tuple(result)


class Cpu:
    def __init__(self, level: str = "normal", dice=None):
        self._dice = dice if dice is not None else SecretDice()
        self._seen: deque = deque()
        self._normals: dict = {}             # 캐릭터 식별자 → 기본기 정보
        self.level = level
        self.reset()

    # ── 난이도 ──
    @property
    def level(self) -> str:
        return self._level_name

    @level.setter
    def level(self, name: str) -> None:
        if name not in LEVELS:
            raise ValueError(f"모르는 난이도: {name}")
        self._level_name, self._level = name, LEVELS[name]
        self._seen = deque(self._seen, maxlen=self._level.reaction + 1)

    def reset(self) -> None:
        """새 판: 계획한 입력·본 기록·쉬는 틱·막기를 모두 잊는다."""
        self._plan: list = []
        self._seen = deque(maxlen=self._level.reaction + 1)
        self._rest = 0
        self._threat = False
        self._guard: int | None = None

    @property
    def busy(self) -> bool:
        """계획한 입력이 남았는가."""
        return bool(self._plan)

    # ── 틱 ──
    def frame(self, match, side: int) -> InputFrame:
        me, other = match.fighters[side], match.fighters[1 - side]
        if match.phase != "fight" or me.state in LOCKED:
            self._plan.clear()
            self._threat, self._guard = False, None
            return InputFrame()
        shots = tuple((shot.x, shot.direction) for shot in match.projectiles if shot.owner != side)
        self._seen.append(_Seen(other.x, other.y, other.state, other.move, shots))
        seen = self._seen[0]
        threat = self._threat_of(me, seen)
        if threat is None:
            self._threat, self._guard = False, None
        elif not self._threat:                        # 새 위협: 막을지 한 번만 정한다
            self._threat = True
            self._guard = threat if self._chance(self._level.block) else None
            if self._guard is not None:
                self._plan.clear()
        elif self._guard is not None:                 # 막는 중: 위협의 높이를 따라간다
            self._guard = threat
        if self._guard is not None:
            return hold(self._guard)
        if self._plan:
            return self._plan.pop(0)
        if self._rest > 0:
            self._rest -= 1
            return InputFrame()
        if not me.actionable():
            return InputFrame()
        self._plan = self._decide(me, seen)
        self._rest = self._between(*self._level.rest)
        return self._plan.pop(0)

    # ── 보기 ──
    def _threat_of(self, me, seen: _Seen) -> int | None:
        """막아야 할 것이 보이면 쥘 방향(4 서서·1 앉아), 없으면 None."""
        gap = abs(seen.x - me.x) // SUB
        move = seen.move
        if seen.state == "attack" and move is not None and move.hits and not move.throw:
            if gap <= max(hit.box[2] for hit in move.hits) + REACH_MARGIN:
                high = seen.y > 0 or any(hit.guard == "high" for hit in move.hits)
                return 4 if high else 1
        if (seen.y > 0 or seen.state == "air") and gap <= JUMP_THREAT:
            return 4
        for x, direction in seen.shots:
            if (me.x - x) * direction > 0 and abs(me.x - x) // SUB <= SHOT_THREAT:
                return 4
        return None

    # ── 고르기 ──
    def _decide(self, me, seen: _Seen) -> list:
        level = self._level
        gap = abs(seen.x - me.x) // SUB
        normals = self._normals_for(me.character)
        ground = [normal for normal in normals if normal.posture != "jump"]
        airborne = seen.y > 0 or seen.state == "air"
        if airborne and gap <= JUMP_THREAT and self._chance(level.anti_air):
            return [self._normal_input(max(ground, key=lambda normal: normal.top))]
        if not airborne and gap <= me.stats.throw_range and self._chance(THROW_CHANCE):
            return [tap(6, "main_heavy")]
        reachable = [normal for normal in ground if normal.reach + HALF_BODY >= gap]
        if reachable and self._chance(level.attack):
            return [self._normal_input(reachable[self._dice.randbelow(len(reachable))])]
        roll = self._dice.randbelow(100)
        if gap > FAR:
            if roll < 15:
                return self._jump_in(me, normals)
            if roll < 40 and level.reaction <= LEVELS["normal"].reaction:
                return [hold(6), hold(5)] + [hold(6)] * self._between(8, 20)      # 앞 앞: 달리기
            return [hold(6)] * self._between(8, 24)
        if roll < 25 and not self._back_to_wall(me):
            return [hold(4)] * self._between(6, 16)
        if roll < 45:
            return [hold(5)] * self._between(4, 12)
        return [hold(6)] * self._between(4, 12)

    def _jump_in(self, me, normals) -> list:
        """앞으로 뛰어 내려오면서 점프 기본기."""
        air = [normal for normal in normals if normal.posture == "jump"]
        rise = me.stats.prejump + me.stats.air_ticks // 2 - 2
        frames = [hold(9)] + [hold(5)] * rise
        if air:
            frames.append(tap(5, air[self._dice.randbelow(len(air))].button))
        return frames + [hold(5)] * 12

    @staticmethod
    def _normal_input(normal: _Normal) -> InputFrame:
        return tap(2 if normal.posture == "crouch" else 5, normal.button)

    def _normals_for(self, character) -> tuple:
        found = self._normals.get(character.id)
        if found is None:
            found = self._normals[character.id] = normals_of(character)
        return found

    @staticmethod
    def _back_to_wall(me) -> bool:
        if me.facing > 0:
            return me.x <= (WALL + 4) * SUB
        return me.x >= (STAGE_W - WALL - 4) * SUB

    # ── 주사위 ──
    def _chance(self, percent: int) -> bool:
        return self._dice.randbelow(100) < percent

    def _between(self, low: int, high: int) -> int:
        return low + self._dice.randbelow(high - low + 1)
