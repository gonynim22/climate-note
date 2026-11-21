"""컴퓨터 상대: 사람처럼 키를 눌러 싸운다. Qt·시계를 쓰지 않는다.

- frame(match, side)가 그 틱의 입력(InputFrame, 바라보는 쪽 기준)을 낸다. 연습 상대(controllers.Dummy)와 같은 모양이다.
  규칙을 건너뛰는 특권은 없다: 기술은 사람이 누르는 것과 같은 입력(motion_frames)으로만 낸다.
- 상대(자리·상태·동작·탄)는 난이도의 reaction 틱만큼 늦게 본다. 자기 상태는 바로 안다.
- 막기·맞받아치기는 위협이 새로 보일 때 한 번만 굴려 정하고, 그 위협이 이어지는 동안 지킨다(틱마다 굴리면 거의 늘
  막게 된다). 상대가 새 동작을 시작하면(뛰어들다 공중 공격을 내면) 새 위협이다.
- 기본기·특수기는 동작 자료(타격 범위·탄·무적·전진)로 고르므로 캐릭터가 늘어도 이 코드를 고치지 않는다(roles).
- 손발이 짧은 쪽(상대 땅 기본기가 더 멀리 닿는다)은 상대 기본기만 닿는 거리로 걸어 들어가지 않는다. 막으며 기다리다
  상대가 헛친 틈에 파고들고, 위협이 한동안 보이지 않을 때만 다가간다(3단계 진단).
- 솟구치기 기술(→↓→ 묶음)을 가진 캐릭터는 기다리는 동안 아래·뒤(↙)로 앉아 막고(막을지는 난이도의 막기 확률로), 그렇게
  RISE_WAIT 틱 기다린 뒤에만 솟구치기를 쓴다(옛 모으기의 습관. 아래 '모은다'는 이 기다림이다). 누르는 것은 휴대폰
  [기술] 단추와 같은 '바로 기술' 한 장이다(rise_frames). 기다려 둔 솟구치기가 닿는 곳에 떠 있는 상대는 내려올 때 맞받는다. 결승 팀의 컴퓨터는 boosted로 더 잘 싸운다.
- 올려치기(→↓→ + 강, 콤보 설계 4.6절)는 특수기 고르기에 들지 않는다: roles가 빼고, 걷다가 우연히 나갈 판은
  _no_stray_command가 막는다. 올려치기는 아래 콤보 순서로만 낸다.
- 콤보(콤보 설계 14절, 2026-11-21): 맞닿아 땅 기본기로 칠 때 난이도의 확률(chain·route)로 '콤보로 치기'를 정한다.
  보통은 약 → 강 → 끝 특수기(cpu_combo.chain), 어려움은 보기 콤보(cpu_combo.route, 올려치기로 띄워 받아친다)이고 쉬움은
  쓰지 않는다. 단계마다 그 표의 틱만큼 기다렸다 사람과 같은 입력을 넣고, 자기 타격이 막히지 않고 맞았는지를 콤보 수
  (match.combos)가 오른 것으로 바로 안다(상대를 보는 늦음을 걸지 않는다: 자기 타격의 결과다). 막히거나 빗나가거나
  내가 맞으면 남은 단계를 버리고 평소 판단으로 돌아간다(_combo_frame).
- 난수는 주입한 주사위(randbelow)만 쓴다. 게임은 SecretDice(secrets)를, 시험·개발 도구는 재현용 주사위를 넣는다.
"""
from collections import deque
from dataclasses import dataclass, field, replace
import secrets

from ministry_fighter import cpu_combo
from ministry_fighter.content import LAUNCH, NORMALS
from ministry_fighter.fighter import LOCKED, NEUTRAL, RISING
from ministry_fighter.inputs import BUTTON_BUFFER, LAUNCH_GAP, LAUNCH_TAP, STEP_GAP, InputFrame, hold, tap
from ministry_fighter.match import MAX_SPREAD, WALL
from ministry_fighter.view_math import STAGE_W, SUB

HALF_BODY = 7           # 상대 몸 상자의 반 폭(도트). 기본기가 닿는지 볼 때 더한다
REACH_MARGIN = 8        # 상대 동작의 타격 범위 끝에서 이만큼 더 떨어져 있어도 위협으로 본다
DANGER_MARGIN = 2       # 손발이 짧은 쪽: 상대 땅 기본기 범위 끝 + 몸 반 폭 + 이만큼 안이 위험한 거리
CALM_TICKS = 30         # 위협이 이만큼(틱) 보이지 않으면 손발이 짧은 쪽도 위험한 거리로 다가간다(멈춰 서지 않게)
SHORT_REACH = 20        # 땅 기본기 범위가 이보다 짧으면 손발이 짧다(국방부형 16, 기후부형 29)
SAME_REACH = 3          # 땅 기본기 범위 차이가 이 안이면 같은 길이로 본다(키 차이로 같은 기본기가 1~3도트 다르다)
JUMP_THREAT = 60        # 이만큼 안에서 다가오며 뛰어든 상대는 위협이다
CLOSE_AIR = 30          # 가까이 떠 있는 상대 앞에서는 땅 공격을 시작하지 않는다(기다렸다 막거나 반격)
AIR_MARGIN = 2          # 다가오지 않는 공중 상대는 그 점프 기본기가 닿는 거리 + 몸 반 폭 + 이만큼 안일 때만 막는다
SHOT_THREAT = 80        # 나를 향한 탄이 이만큼 안이면 위협이다
ANTI_AIR_MARGIN = 2     # 맞받아치기: 뛰어든 상대가 솟구치기 기술의 타격 범위 앞 끝 + 몸 반 폭 + 이만큼 안에 보이면 낸다
FAR = 50                # 이보다 멀면 다가간다
SHOT_GAP = 50           # 탄은 이보다 멀 때 쏜다
RUSH_GAP = 40           # 돌진 기술은 이 거리 안에서
STRIKE_GAP = 26         # 그 밖의 특수기는 이 거리 안에서
THROW_CHANCE = 25       # 잡을 거리에서 잡기를 고를 확률(%)
COMBO_CHANCE = 60       # combo 난이도가 이어지는 기본기를 칠 때 특수기를 이어 넣을 확률(%)
EX_CHANCE = 50          # 기력 절반 이상일 때 강화판을 고를 확률(%)
RISE_WAIT = 40          # 솟구치는 기술을 쓰기 전에 앉아 기다리는 틱. 옛 모으기 시간이다: 입력은 →↓→로 바뀌었지만
                        # 컴퓨터의 세기를 그대로 두려고 '앉아 기다린 뒤에만 쓴다'는 습관을 남긴다(콤보 설계 11.4절)
COMBO_DELAY = 2         # 기본기 뒤 커맨드를 시작하기 전 틱(누른 단추로 바로 특수기가 되지 않게)
JUMPY_SPAN, JUMPY_SHARE = 90, 35     # 최근 이 틱 동안 상대가 떠 있던 비율(%)이 이 이상이면 '자꾸 뛰는 상대'로 본다
QUICK_TICKS = 16        # 자꾸 뛰는 상대에게는 전체 틱이 이 이하인 기본기만 쓴다(긴 기술에 묶여 막지 못하지 않게)
WARY_TICKS = 45         # 받는 자세를 본 뒤 이만큼(틱)은 치지 않는다(끝나자마자 다시 받는 상대가 있다. 90이면 너무 오래 막혔다)
READ_TICKS = 60         # 받아넘기기형: 상대가 이만큼(틱) 안에 친 적이 있으면 손 닿는 거리에서 미리 받는 자세를 낸다
READ_SHARE = 3          # 미리 받는 자세는 special 확률을 이만큼 나눈 확률로 낸다(그대로면 기획처가 다른 컴퓨터를 85% 이겼다)
AIR_COUNTER_SHARE = 2   # 뛰어든 상대를 받아넘기기로 받는 확률: 맞받아치기(anti_air) 확률을 이만큼 나눈다
_DOWNED = ("held", "fall", "launched", "down", "getup")         # 잡히거나 넘어진·뜬 상대(잡을 수 없다)
_PRESSABLE = NEUTRAL + ("air", "prejump")                       # 고르지 않은 단추를 눌러도 되는 내 상태(바로 나간다)
_STUNNED_SEEN = ("hit_high", "hit_low", "block_stand", "block_crouch")

_MOTIONS = {
    "qcf": (2, 2, 3, 3, 6),
    "qcb": (2, 2, 1, 1, 4),
    "super": (2, 3, 6, 2, 3, 6),
}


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
    chain: int = 0      # 맞닿아 땅 기본기로 칠 때 사슬 콤보(약 → 강 → 끝 특수기)로 칠 확률(%), 콤보 설계 14절
    route: int = 0      # 같은 때 보기 콤보(올려치기 공중 콤보)로 칠 확률(%). 먼저 굴리고, 아니면 chain을 굴린다


# 콤보 확률(콤보 설계 14.4절: 보통은 '가끔', 어려움은 더 자주). 보통 15%는 승률 묶음이 정했다(2026-11-21 사용자 결정,
# 25%면 판이 18초로 짧고 결승 팀이 더 세지 않았다. 승률 설계 docs/superpowers/specs/2026-11-21-ministry-fighter-balance-design.md)
LEVELS = {
    "easy": Level(reaction=30, block=15, attack=30, special=10, anti_air=5, rest=(20, 50), combo=False, meter="none"),
    "normal": Level(reaction=16, block=50, attack=60, special=30, anti_air=40, rest=(8, 24), combo=False,
                    meter="super", chain=15),
    "hard": Level(reaction=4, block=85, attack=85, special=45, anti_air=80, rest=(2, 10), combo=True, meter="all",
                  chain=25, route=50),
}


BOOST = 5               # 결승 팀의 컴퓨터가 막기·치기·특수기·맞받아치기를 더 하는 확률(%p)


def boosted(level: Level) -> Level:
    """결승 팀의 컴퓨터: 같은 난이도에서 조금 더 자주 막고 친다(설계 4절 '조금 더 세다'. 캐릭터 능력치는 그대로).

    보는 늦음·쉬는 틱은 그대로다. 늦음 3/4·+10%p·쉬는 틱 3/4이던 처음 보정은 보통 컴퓨터가 대신 치면 3대3 결승을
    40번 중 한 번도 이기지 못하는 벽이었다(사용자 결정 2026-11-14로 줄였다).
    """
    def more(percent: int) -> int:
        return min(95, percent + BOOST)

    def more_if_used(percent: int) -> int:      # 쓰지 않는 콤보(쉬움)는 결승에서도 쓰지 않는다
        return more(percent) if percent else 0

    return replace(level, block=more(level.block), attack=more(level.attack), special=more(level.special),
                   anti_air=more(level.anti_air), chain=more_if_used(level.chain), route=more_if_used(level.route))


class SecretDice:
    def randbelow(self, n: int) -> int:
        return secrets.randbelow(n)


def rise_frames(buttons: tuple) -> list:
    """솟구치는 기술의 마지막 입력: 휴대폰 [기술] 단추와 같은 '바로 기술' 누름 한 장(모으기를 없애기 전의 ↑ + 단추 자리).

    사람의 키보드 입력 →, ↓, → + 단추(세 장)를 그대로 넣으면 앉아 막다가 두 틱 동안 막기를 풀어야 해, 깊게 뛰어든 공격에
    번번이 먼저 맞아 맞받아치기가 무너졌다(2026-11-21 실측: 기후부·국방부 6판 모두). 세기를 그대로 두려고(콤보 설계
    11.4절) 사람도 가진 한 장짜리 입력을 쓴다. 약·강 판과 강화판 모두 전처럼 고른다.
    """
    pressed = frozenset(buttons)
    return [InputFrame(5, pressed, pressed, RISING)]


def motion_frames(motion: str, buttons: tuple) -> list:
    """커맨드 하나의 입력 순서(바라보는 쪽 기준, 한 틱에 하나). buttons가 같은 줄의 약·강 둘이면 강화판이다."""
    if motion == "charge_up":                           # 앉아 기다린 뒤 바로 기술 누름(콤보 설계 11.4절)
        return [hold(2)] * (RISE_WAIT + 2) + rise_frames(buttons)
    *directions, last = _MOTIONS[motion]
    return [hold(direction) for direction in directions] + [tap(last, *buttons)]


def roles(character) -> dict:
    """특수기 커맨드 → 쓰임: grab(약 판이 붙잡기), counter(약 판이 받는 자세), shot(약 판에 탄), rise(약 판이 0틱부터
    무적), rush(전진하며 친다), strike(그 밖). grab·counter는 정해진 자리에서만 쓴다(_special이 고르지 않는다)."""
    result = {}
    for motion, versions in character.commands.items():
        if motion in ("super", LAUNCH):                  # 올려치기는 고르지 않는다(콤보 설계 4.6절: 이번에는 사람만 쓴다)
            continue
        move = character.moves[versions["light"]]
        if move.throw:
            result[motion] = "grab"
        elif move.counter is not None:
            result[motion] = "counter"
        elif move.projectile is not None:
            result[motion] = "shot"
        elif move.invulnerable is not None and move.invulnerable[0] == 0:
            result[motion] = "rise"
        elif move.advance and move.hits:
            result[motion] = "rush"
        else:
            result[motion] = "strike"
    return result


BODY_TOP = 34           # 서 있는 몸 상자의 위 끝(도트). 포물선 탄이 이보다 낮게 내려온 곳에서만 맞는다


def shot_range(move) -> tuple:
    """탄을 쓰는 거리(도트)의 (가까운 끝, 먼 끝). 곧은 탄은 SHOT_GAP 밖 어디든(두 사람이 벌어질 수 있는 거리보다 멀리
    가는 탄). 그보다 짧게 사는 곧은 탄(행안부 안내 방송)은 수명 안에 닿는 거리까지만이다(뒤로 물러서며 쏘면 그만큼 뺀다).

    포물선 탄은 자료(나오는 자리·속도·rise·drop)로 비행을 틱마다 따라가, 내려오는 동안 탄 아래 끝이 서 있는 몸 위
    끝보다 낮은 거리만 잰다(설계: 동전이 몸 높이로 떨어지는 거리. 올라가는 동안 바로 앞 상대에게 맞는 것은 셈하지 않는다).
    """
    shot = move.projectile
    if not shot.drop:
        reach = (shot.x * SUB + shot.speed * shot.life) // SUB + min(0, _advance(move)) + HALF_BODY
        return SHOT_GAP + 1, (reach if reach < MAX_SPREAD else 10_000)
    x, y, vy, near, far = shot.x * SUB, shot.y * SUB, shot.rise, None, None
    for _ in range(shot.life):
        x, y, vy = x + shot.speed, y + vy, vy - shot.drop
        if y < 0:
            break
        if vy < 0 and y + shot.box[1] * SUB < BODY_TOP * SUB:
            near = x if near is None else near
            far = x
    if near is None:
        return 0, -1
    return near // SUB - HALF_BODY, far // SUB + HALF_BODY


def _aimed(move) -> bool:
    """거리에 맞춰 판(약·강)을 골라 쏘는 탄인가: 포물선 탄과 짧게 사는 곧은 탄. 화면 어디서든 닿는 곧은 탄은 판을 주사위로."""
    return bool(move.projectile.drop) or shot_range(move)[1] < 10_000


@dataclass(frozen=True)
class _Seen:
    """reaction 틱 전에 본 상대."""
    x: int
    y: int
    state: str
    move: object        # content.Move | None
    move_tick: int
    shots: tuple        # 상대 탄 ((x, 방향, 막는 법), ...)


@dataclass(frozen=True)
class _Normal:
    posture: str        # stand·crouch·jump
    button: str
    reach: int          # 타격 범위 앞 끝(도트)
    total: int          # 전체 틱
    cancel: bool        # 닿으면 특수기로 이을 수 있다


@dataclass(frozen=True)
class _Kit:
    """한 캐릭터를 컴퓨터가 쓰는 데 필요한 것(자료에서 한 번 계산한다)."""
    normals: tuple
    roles: dict
    shot_super: bool    # 필살기가 탄이다(거리와 무관하게 쓸 수 있다)
    grab_super: bool = False   # 필살기가 붙잡기다(해수부 만선 귀항): 잡을 수 있는 상대가 닿을 때만 쓴다(4묶음)
    counter_super: bool = False    # 필살기가 받는 자세다(법무부 법 앞에 평등): 받는 창에 닿을 타격을 읽었을 때만(5묶음)


COMBO_SETTLE = 70       # 콤보 한 단계의 입력 뒤 그것이 맞는지 지켜보는 최대 틱(도구 combo.SETTLE과 같다)


@dataclass
class _Combo:
    """진행 중인 콤보(콤보 설계 14.4절): 도구 play()와 같은 차례로 기다림 → 단계 입력 → 맞음 지켜보기를 되풀이한다."""
    steps: tuple                # cpu_combo의 단계들
    delays: tuple               # 단계마다 앞 단계가 맞은 뒤 기다리는 틱(첫 칸 0)
    index: int = 0              # 지금 단계
    phase: str = "wait"         # wait(기다림)·feed(입력)·settle(지켜봄)
    wait: int = 0               # wait: 남은 틱
    feed: list = field(default_factory=list)    # feed: 아직 내지 않은 입력 장
    settle: int = 0             # settle: 남은 틱
    before: int = 0             # 이 단계 입력을 시작할 때의 콤보 수
    came_out: bool = False      # 이 단계 동작이 나왔다
    early: int = 0              # 다음 단계가 올려치기: 이 단계 동작이 나온 뒤 낸 →·↓ 장 수


def _grab_reach(move) -> int:
    """붙잡기 손이 닿는 거리: 판정 앞끝 + 앞으로 가는 전진 + 상대 몸 반 폭(3묶음 사소 2: 전진을 세지 않아 통일부가 강을
    거의 쓰지 않았다)."""
    return max(hit.box[2] for hit in move.hits) + max(0, _advance(move)) + HALF_BODY


def _advance(move) -> int:
    """동작이 앞으로 나가는 거리(도트)."""
    return sum((last - first + 1) * speed for first, last, speed in move.advance) // SUB


def _kit(character) -> _Kit:
    normals = []
    for name in NORMALS:
        move = character.moves[name]
        if move.hits:
            posture, button = name.split("_", 1)
            normals.append(_Normal(posture, button, max(hit.box[2] for hit in move.hits), move.total, move.cancel > 0))
    super_move = character.moves[character.commands["super"]["light"]]
    return _Kit(tuple(normals), roles(character), super_move.projectile is not None, super_move.throw,
                super_move.counter is not None)


class Cpu:
    def __init__(self, level: str = "normal", dice=None, *, final: bool = False):
        self._dice = dice if dice is not None else SecretDice()
        self._seen: deque = deque()
        self._kits: dict = {}                # 캐릭터 식별자 → _Kit
        self._final = final                  # 결승 팀: 난이도를 바꿔도 boosted를 씌운다
        self._match = None                   # 지난번에 본 판(바뀌면 새 판이다)
        self.level = level
        self.reset()

    # ── 난이도 ──
    @property
    def final(self) -> bool:
        return self._final

    @property
    def level(self) -> str:
        return self._level_name

    @level.setter
    def level(self, name: str) -> None:
        if name not in LEVELS:
            raise ValueError(f"모르는 난이도: {name}")
        self._level_name = name
        self._level = boosted(LEVELS[name]) if self._final else LEVELS[name]
        self._seen = deque(self._seen, maxlen=self._level.reaction + 1)

    def reset(self) -> None:
        """새 판: 계획한 입력·본 기록·쉬는 틱·막기·모은 틱을 모두 잊는다."""
        self._plan: list = []
        self._seen = deque(maxlen=self._level.reaction + 1)
        self._rest = 0
        self._wait_guard: bool | None = None  # 이번에 기다리는 동안 앉아 막을지(결정마다 block%로 한 번 굴린다)
        self._calm = 0                       # 위협이 보이지 않은 틱
        self._threat: tuple | None = None    # 지금 위협(상대 상태, 동작). 바뀌면 다시 정한다
        self._guard: int | None = None
        self._anti_air = False
        self._down = 0                       # 아래(↙↓↘)를 이어서 쥔 틱(모으기)
        self._last_x: int | None = None      # 지난 틱에 본 상대 자리(공중 상대가 스스로 다가오는지 본다)
        self._last_y: int | None = None      # 지난 틱에 본 상대 높이(내려오는 중인지 본다)
        self._descending = False             # 본 상대가 내려오는 중이다
        self._approaching = True             # 본 상대가 다가오는 중이다
        self._air_seen: deque = deque(maxlen=JUMPY_SPAN)     # 최근에 본 상대가 떠 있었는가
        self._since_down = STEP_GAP + 1      # 아래를 뗀 뒤 지난 틱(앉았다 바로 앞 + 단추면 ↓→ 커맨드로 읽힌다)
        self._wary = 0                       # 받는 자세를 본 뒤 남은 조심하는 틱(보통·어려움만)
        self._struck = READ_TICKS + 1        # 상대가 치는 것을 마지막으로 본 뒤 지난 틱(받아넘기기형이 미리 받는다)
        self._seen_air = 0                   # 상대가 뛰어(뛰기 직전·공중) 있는 것을 이어서 본 틱
        self._air_counter = False            # 뛰어든 상대를 받아넘기기로 받으려고 때를 기다리는 중
        self._ahead = self._ahead_idle = 0   # 앞(→)을 이어서 쥔 틱, 그것을 뗀 뒤의 중립 틱(_not_forward_down)
        self._command_press = None           # (고른 커맨드의 마지막 누름 장, 커맨드 모양) — _mark가 남긴다(_no_stray_command)
        self._recent = (None, 0)             # (방금 낸 고른 커맨드 모양, 남은 틱) — 기억된 누름·다시 읽기로 늦게 나와도 고른 것
        self._direction = 5                  # 지난 장의 방향(초필살기 멈춤 동안 그대로 쥔다)
        self._combo: _Combo | None = None    # 진행 중인 콤보(_combo_frame)
        self._from_combo = False             # 이번 틱의 장이 콤보 장이다(frame이 거르개를 고른다)
        self._side = 0                       # 지금 판에서 내 자리

    @property
    def busy(self) -> bool:
        """계획한 입력이 남았는가."""
        return bool(self._plan)

    # ── 틱 ──
    def frame(self, match, side: int) -> InputFrame:
        if match.cinematic:
            # 초필살기 컷인의 연출 시간(match.cinematic): 판이 입력을 기억하지 않는다. 생각(본 기록·계획·쉬는 틱)을 멈추고
            # 쥔 방향만 낸다. 끝쪽 SUPER_LIVE틱은 예전 멈춤처럼 보고 정한다(아예 멈추면 초필살기를 보고 막을 준비를 못 해
            # 보스 승률이 크게 흔들렸다, 2026-11-18)
            return InputFrame(self._direction)
        self._from_combo = False
        chosen = self._frame(match, side)
        own_shot = any(shot.owner == side for shot in match.projectiles)
        if self._from_combo and not chosen.pressed:
            result = chosen                              # 콤보의 기다림·→ ↓ 장은 고른 입력이다: 거르개를 거치지 않는다
        else:
            result = self._no_stray_command(match.fighters[side], self._not_forward_down(chosen), own_shot)
            if self._from_combo and not result.pressed:
                self._combo = None                       # 단계 누름이 다른 커맨드로 읽힐 판이라 떼었다: 콤보를 끝낸다
        self._direction = result.direction
        if result.direction == 6:                        # 앞(→)을 이어서 쥔 틱과, 그것을 뗀 뒤의 중립 틱을 센다
            self._ahead, self._ahead_idle = (self._ahead + 1 if self._ahead_idle == 0 else 1), 0
        elif result.direction == 5 and self._ahead:
            self._ahead_idle += 1
        else:
            self._ahead = self._ahead_idle = 0
        return result

    def _not_forward_down(self, frame: InputFrame) -> InputFrame:
        """→ 를 짧게 쥔 직후의 ↓ 는 ↙ 로 바꿔 낸다: 컴퓨터의 평소 입력(조금 다가가 앉기, 앉아 치기, ↓↘→)이 →↓→ 묶음
        (솟구치는 기술·올려치기, 콤보 설계 11절)으로 읽히지 않게 한다. 사람의 → 톡, ↓, → 와 같은 꼴이 되면 고른 적 없는
        기술이 나갈 판이라 단추가 버려졌다(2026-11-21 실측: 결승 팀이 보통 팀보다 약해졌다, 80판 41·30 → 39·37).
        ↙ 는 같은 앉은 자세이고 ↓↘→(↙ 에서 굴린 것 포함)·앉아 기본기가 그대로 나간다. 고른 커맨드의 누름 장은 건드리지 않는다.
        """
        marked = self._command_press
        if (frame.direction == 2 and 0 < self._ahead <= LAUNCH_TAP and self._ahead_idle <= LAUNCH_GAP
                and not (marked is not None and frame is marked[0])):
            return replace(frame, direction=1)
        return frame

    def _mark(self, motion: str, frames: list) -> list:
        """고른 커맨드 입력: 마지막 누름 장을 이 계획만의 장으로 바꿔 (장, 모양)을 남긴다(_no_stray_command가 알아본다)."""
        frames = list(frames)
        frames[-1] = replace(frames[-1])                 # 같은 값의 다른 장(계획마다 하나)
        self._command_press = (frames[-1], motion)
        return frames

    # ── 콤보(콤보 설계 14절) ──
    def _combo_start(self, me, reachable, gap: int) -> bool:
        """땅 기본기로 칠 때: 서서 주 약이 닿고 표에 있는 캐릭터면 난이도의 확률로 콤보로 치기를 정한다(_combo). 보기 콤보는
        ROUTE_GAP, 사슬은 CHAIN_GAP 안에서만 고른다(그보다 멀면 표의 틱으로 끝까지 맞지 않는다). 확률이 0인 난이도와
        거리가 맞지 않는 콤보는 주사위를 굴리지 않는다(쉬움의 판이 이 묶음 전과 같게)."""
        who = me.character.id
        if who not in cpu_combo.ENDER or not any(normal.posture == "stand" and normal.button == "main_light"
                                                 for normal in reachable):
            return False
        level = self._level
        if level.route and gap <= cpu_combo.ROUTE_GAP[who] and self._chance(level.route):   # 어려움: 보기 콤보
            self._combo = _Combo(cpu_combo.route(who), cpu_combo.ROUTE_DELAYS[who])
            return True
        if level.chain and gap <= cpu_combo.CHAIN_GAP[who] and self._chance(level.chain):
            self._combo = _Combo(cpu_combo.chain(who), cpu_combo.CHAIN_DELAYS)
            return True
        return False

    def _combo_frame(self, match, side: int) -> InputFrame | None:
        """진행 중인 콤보의 이번 장. 콤보가 끝났으면(다 맞음·빗나감·막힘·내가 맞음) _combo를 지우고 None.

        도구 play()와 같은 차례다: 단계마다 delays틱 기다리고(다음이 올려치기면 ↓ 를 쥔다), 입력 장을 한 틱에 하나씩 낸 뒤,
        그 단계 동작이 나와 콤보 수가 오를 때까지 COMBO_SETTLE틱 지켜본다. 지켜보는 동안 다음 단계가 올려치기면 동작이
        나온 뒤 EARLY_TAP틱 → 를, 그 뒤 ↓ 를 쥔다(이른 꼴). 첫 단계 뒤로는 콤보가 이어져 있어야 맞은 것이다."""
        combo, me = self._combo, match.fighters[side]
        if me.state not in NEUTRAL and me.state != "attack":
            self._combo = None                        # 맞거나 막는 중이다: 남은 단계를 버린다
            return None
        while True:
            step = combo.steps[combo.index]
            if combo.phase == "wait":
                if combo.wait > 0:
                    combo.wait -= 1
                    self._from_combo = True
                    return hold(2) if step == cpu_combo.LAUNCH_STEP else InputFrame()
                combo.before = match.combos[side]
                combo.feed = self._mark(self._step_shape(step), self._step_frames(step))
                combo.phase = "feed"
            if combo.phase == "feed":
                if combo.feed:
                    self._from_combo = True
                    return combo.feed.pop(0)
                combo.phase, combo.settle, combo.came_out, combo.early = "settle", COMBO_SETTLE, False, 0
            combo.came_out = combo.came_out or (me.move is not None and me.move.name == self._step_target(me, step))
            ahead = combo.index + 1 < len(combo.steps) and combo.steps[combo.index + 1] == cpu_combo.LAUNCH_STEP
            idle = InputFrame()
            if ahead and combo.came_out:
                idle = hold(6) if combo.early < cpu_combo.EARLY_TAP else hold(2)
                combo.early += 1
            if (match.combos[side] > combo.before and combo.came_out
                    and (combo.index == 0 or combo.before > 0)):
                combo.index += 1
                if combo.index == len(combo.steps):
                    self._combo = None                # 끝까지 맞았다
                    return None
                combo.phase, combo.wait = "wait", combo.delays[combo.index]
                continue
            if (combo.came_out and me.move is None and match.freeze == 0) or combo.settle == 0:
                self._combo = None                    # 동작이 끝났는데 맞지 않았다(막힘·빗나감)
                return None
            combo.settle -= 1
            self._from_combo = True
            return idle

    @staticmethod
    def _step_frames(step: tuple) -> list:
        """콤보 한 단계의 입력 장(도구 combo._frames의 이른 꼴과 같다). 마지막 장이 누르는 장이다."""
        if step[0] == "normal":
            posture, button = step[1].split("_", 1)
            return [tap(2 if posture == "crouch" else 5, button)]
        if step == cpu_combo.LAUNCH_STEP:             # → 톡과 ↓ 는 앞 단계 동안 넣었다: → + 강
            return [tap(6, "main_heavy")]
        return motion_frames(step[1], step[2])

    @staticmethod
    def _step_shape(step: tuple) -> str:
        """콤보 한 단계의 누름이 나가야 하는 모양(_no_stray_command가 고른 것으로 알아본다)."""
        if step[0] == "normal":
            return "chain"
        if step == cpu_combo.LAUNCH_STEP:
            return LAUNCH
        return step[1]

    @staticmethod
    def _step_target(me, step: tuple) -> str:
        """그 단계에서 나가야 하는 동작 이름."""
        if step[0] == "normal":
            return step[1]
        if step == cpu_combo.LAUNCH_STEP:
            return LAUNCH
        return me.character.commands[step[1]]["ex" if len(step[2]) == 2 else "heavy"]

    def _no_stray_command(self, me, frame: InputFrame, own_shot: bool = False) -> InputFrame:
        """고르지 않은 커맨드 기술(특수기·필살기·강화판)이 나가지 않게 이번 장을 고친다(5묶음 최종 검토 I2를 모든 캐릭터로,
        5단계 ① 과제 3). 막기(↙)→물러서기(←)→단추가 ↓↙←로, 앉았다 달려 ↓↘→가 필살기로 읽혀 고르지 않은 기술이 나갔다.

        - 누르는 장: 싸움꾼의 입력 기록 사본으로 미리 읽어(Fighter.special_next) 고른 커맨드(_mark한 마지막 누름)와 다른
          커맨드가 나갈 판이면 단추를 떼고 계획을 버린다.
        - 바로 나가지 못하는 누름(경직·넘어짐·제 공격 중)은 떼고 계획을 버린다: 기억된 누름이 뒤의 방향과 이어져 다른
          커맨드가 된다. 닿으면 이을 수 있는 기본기를 치는 동안 넣은 고른 커맨드(이어 넣기)만 남긴다.
        - 누르지 않는 장: 막 낸 기본기나 기억된 누름이 이 방향으로 고르지 않은 커맨드가 될 판이면 방향을 중립으로 둔다.
        """
        marked = self._command_press
        if not frame.pressed:
            self._recent = (self._recent[0], max(0, self._recent[1] - 1))
            entering = marked is not None and any(item is marked[0] for item in self._plan)
            if entering or not (me.rereading() or (me.state in NEUTRAL and me.buffered())):
                return frame
            probe = me.history.copy()
            probe.push(frame)
            name = me.special_next(probe, not own_shot)
            recent = self._recent[0] if self._recent[1] > 0 else None
            if name is None or self._motion_of(me, name) == recent:
                return frame
            return replace(frame, direction=5)
        chosen = marked[1] if marked is not None and frame is marked[0] else None
        probe = me.history.copy()
        probe.push(frame)
        name = me.special_next(probe, not own_shot)
        combo = me.state == "attack" and me.move is not None and me.move.name in NORMALS and me.move.cancel > 0
        if name is not None and self._motion_of(me, name) == chosen:
            keep = True
        elif name is None:
            keep = me.state in _PRESSABLE or (chosen is not None and combo)
        else:
            keep = False
        if not keep:
            self._plan.clear()
            return InputFrame(frame.direction)
        if chosen is not None:
            self._recent = (chosen, BUTTON_BUFFER + 1)
        return frame

    @staticmethod
    def _motion_of(me, name: str) -> str:
        return next(motion for motion, versions in me.character.commands.items() if name in versions.values())

    def _frame(self, match, side: int) -> InputFrame:
        if match is not self._match:                  # 새 판(3대3의 다음 사람): 모은 틱·본 기록·계획을 잊는다
            if self._match is not None:               # 처음 보는 판은 만든 그대로라 잊을 것이 없다
                self.reset()
            self._match = match
        self._side = side
        me, other = match.fighters[side], match.fighters[1 - side]
        if match.phase != "fight" or me.state in LOCKED:
            self._plan.clear()
            self._threat, self._guard, self._anti_air, self._down = None, None, False, 0
            self._air_counter = False
            self._combo = None
            return InputFrame()
        shots = tuple((shot.x, shot.direction, shot.spec.guard) for shot in match.projectiles if shot.owner != side)
        self._seen.append(_Seen(other.x, other.y, other.state, other.move, other.move_tick, shots))
        self._air_seen.append(self._seen[0].state in ("air", "prejump", "land"))
        own_shot = any(shot.owner == side for shot in match.projectiles)
        result = self._combo_frame(match, side) if self._combo is not None else None
        if result is None:                            # 콤보가 없거나 방금 끝났다: 평소대로 본다
            result = self._next(me, other, self._seen[0], own_shot)
        down = result.direction in (1, 2, 3)
        self._down = self._down + 1 if down else 0
        self._since_down = 0 if down else self._since_down + 1
        return result

    def _next(self, me, other, seen: _Seen, own_shot: bool) -> InputFrame:
        level = self._level
        if self._stance(seen) and level.reaction <= LEVELS["normal"].reaction:
            self._wary = WARY_TICKS                   # 쉬움은 받는 자세를 알아보지 못한다
        elif seen.state not in _DOWNED:               # 넘어져 있는 동안은 줄지 않는다(일어나자마자 다시 받는 상대)
            self._wary = max(0, self._wary - 1)
        striking = seen.state == "attack" and seen.move is not None and bool(seen.move.hits) and not seen.move.throw
        self._struck = 0 if striking else self._struck + 1
        self._seen_air = self._seen_air + 1 if seen.state in ("prejump", "air") else 0
        threat = self._threat_of(me, other, seen)
        if threat is not None:
            self._calm = 0
        elif seen.state not in _DOWNED:               # 넘어짐·잡힘·일어서기는 '치지 않고 기다림'이 아니다(몸 다양화 사소 4)
            self._calm += 1
        if me.state in ("air", "prejump"):            # 공중에서는 막을 수 없다: 하던 것을 이어 가고 땅에서 다시 정한다
            threat = None
        identity = None if threat is None else (seen.state, seen.move.name if seen.move is not None else None)
        if threat is None:
            self._threat, self._guard, self._anti_air, self._air_counter = None, None, False, False
        elif identity != self._threat and self._guard is not None:      # 막는 중에 상대가 새 동작: 막기를 이어 간다
            self._threat, self._guard = identity, threat
        elif identity != self._threat:                # 새 위협: 맞받아칠지·막을지 한 번만 정한다
            self._threat, self._guard, self._anti_air = identity, None, False
            jump_in = seen.y > 0 or seen.state == "air"
            counter = self._counter_input(me, seen)   # 주사위를 쓰지 않는다(받아넘기기형이 아니면 늘 None)
            if jump_in and self._rise(me) is not None and self._chance(level.anti_air):
                self._anti_air = True
                self._plan.clear()
            elif (jump_in and not self._air_counter and self._rise(me) is None
                  and self._counter_motion(me) is not None and self._chance(level.anti_air // AIR_COUNTER_SHARE)):
                self._air_counter = True              # 솟구치기 대신 받아넘기기로 뛰어드는 상대를 받는다(때를 기다린다)
                self._plan.clear()
            elif self._air_counter:
                pass                                  # 뛰어든 상대의 공중 동작이 바뀌었다: 기다리던 받아넘기기를 이어 간다
            elif counter is not None and self._chance(level.anti_air if jump_in else level.special):
                self._plan = counter                  # 막는 대신 받는 창으로 받아넘긴다
            elif self._chance(level.block):
                self._guard = threat
                self._plan.clear()
        elif self._guard is not None:                 # 막는 중: 위협의 높이를 따라간다
            self._guard = threat
        if self._anti_air:
            rise = self._rise(me)
            gap = abs(seen.x - me.x) // SUB
            # 다가오지 않는 상대(제자리 점프)에게는 여유 없이 잰다: 범위 끝이 맞닿기만 하면 헛친다
            trim = 0 if self._approaching else ANTI_AIR_MARGIN + 1
            if rise is not None and me.actionable() and self._low_enough(me, other, seen, rise):
                near = self._rise_gap(me, rise, "light") - trim
                if gap <= max(near, self._rise_gap(me, rise, "heavy") - trim):
                    self._anti_air = False                # 약 판이 닿지 않으면 더 멀리 솟는 강 판을 낸다
                    self._plan = self._command(me, rise, None if gap <= near else "main_heavy")
                    return self._plan.pop(0)
            return self._waiting(me)
        if self._air_counter:
            plan = self._air_counter_input(me, other) if me.actionable() else None
            if plan == "late":                        # 받는 창이 내려오는 때를 덮지 못한다: 서서 막는다
                self._air_counter, self._guard = False, 4
            elif plan is not None:
                self._air_counter = False
                self._plan = plan
                return self._plan.pop(0)
            else:
                return hold(4)                        # 아직 이르다: 서서 막으며 기다린다
        if self._guard is not None:
            return hold(self._guard)
        if self._plan and self._wary and any(frame.pressed for frame in self._plan) and not self._throwing():
            self._plan.clear()                        # 상대가 받는 자세를 쓴다: 치려던 계획을 버린다(받아넘겨진다)
        if self._plan:
            return self._plan.pop(0)
        if self._rest > 0:
            if self._opening(seen) and me.actionable() and self._outranged(me, other):
                self._rest = 0                        # 손발이 짧은 쪽은 기다리며 틈을 본다: 헛친 상대에게 바로 파고든다
            else:
                self._rest -= 1
                return self._waiting(me)
        if not me.actionable():
            return InputFrame()
        self._wait_guard = None                       # 다음에 기다릴 때 막을지 새로 정한다
        self._plan = self._decide(me, other, seen, own_shot)
        self._rest = self._between(*level.rest)
        if not self._plan and self._combo is not None:    # 콤보로 치기로 했다: 이번 틱부터 콤보 장
            return self._combo_frame(self._match, self._side) or InputFrame()
        return self._plan.pop(0)

    # ── 보기 ──
    def _threat_of(self, me, other, seen: _Seen) -> int | None:
        """막아야 할 것이 보이면 쥘 방향(4 서서·1 앉아), 없으면 None."""
        gap = abs(seen.x - me.x) // SUB
        toward = 1 if me.x > seen.x else -1
        approaching = self._last_x is None or (seen.x - self._last_x) * toward > 0      # 처음 본 틱은 다가오는 것으로
        self._descending = self._last_y is not None and seen.y < self._last_y
        self._approaching = approaching
        self._last_x, self._last_y = seen.x, seen.y
        move = seen.move
        if seen.state == "attack" and move is not None and move.hits and not move.throw:
            ending = max(hit.active[1] for hit in move.hits)          # 회복 구간은 위협이 아니다(반격할 틈)
            reach = max(hit.box[2] for hit in move.hits) + _advance(move) + REACH_MARGIN
            if seen.move_tick <= ending and gap <= reach:
                # 타마다 높이가 다르면(농식품부 제철 수확: 낮게 → 높게) 아직 끝나지 않은 첫 타의 높이로 막는다. 지금 틱은
                # 본 틱 + 보는 늦음으로 어림한다(_counter_input과 같다). 다른 동작은 타의 높이가 같거나 낮은 타와
                # 어느 쪽으로나 막히는 타뿐이라 예전 규칙('하나라도 높으면 서서')과 같다(5묶음 과제 2)
                now = seen.move_tick + self._level.reaction
                coming = next((hit for hit in move.hits if hit.active[1] >= now), move.hits[-1])
                high = seen.y > 0 or coming.guard == "high"
                return 4 if high else 1
        air_reach = max((normal.reach for normal in self._kit_for(other.character).normals if normal.posture == "jump"),
                        default=0) + HALF_BODY + AIR_MARGIN          # 너무 일찍 막으면 뒤로 걸어 반격할 거리를 잃는다
        rise = self._rise(me)
        if rise is not None:                          # 모아 둔 솟구치기가 닿는 곳에 떠 있는 상대도 본다(맞받아칠 수 있다)
            air_reach = max(air_reach, self._rise_gap(me, rise, "light"), self._rise_gap(me, rise, "heavy"))
        if seen.state == "air" and (gap <= air_reach or (approaching and gap <= JUMP_THREAT)):
            return 4                                  # 넘어져 떠 있는 상대(fall)는 위협이 아니다
        for x, direction, guard in seen.shots:                  # 낮은 탄(행안부 질서 있는 대피)은 앉아 막는다
            if (me.x - x) * direction > 0 and abs(me.x - x) // SUB <= SHOT_THREAT:
                return 1 if guard == "low" else 4
        return None

    # ── 고르기 ──
    def _decide(self, me, other, seen: _Seen, own_shot: bool) -> list:
        level = self._level
        kit = self._kit_for(me.character)
        gap = abs(seen.x - me.x) // SUB
        airborne = seen.state == "air"
        can_jump = seen.state not in ("air", "prejump")       # 떠 있거나 뛰려는 상대에게 뛰어들면 공중에서 맞는다
        if airborne and gap <= CLOSE_AIR:             # 가까이 떠 있는 상대 앞에서는 기다렸다 막거나 내려앉을 때 반격한다
            return [self._waiting(me)] * self._between(3, 8)
        if self._wary:                                # 받는 자세를 쓰는 상대: 치지 않고, 받는 자세일 때만 다가가 잡는다
            if seen.state in _DOWNED or seen.state in _STUNNED_SEEN:
                return [self._waiting(me)] * self._between(4, 10)     # 잡을 수 없는 상대에게 누르면 치기가 나간다
            if gap <= me.stats.throw_range:
                stand_up = max(0, STEP_GAP + 1 - self._since_down)
                return [hold(5)] * stand_up + [tap(6, "main_heavy")]
            if self._stance(seen):                    # 받는 자세에는 치기가 없다: 걸어 들어가도 안전하다
                return [hold(6)] * self._between(4, 10)
            return [self._waiting(me)] * self._between(4, 10)        # 아니면 막으며 기다린다(걸어 들어가다 맞았다)
        if level.meter != "none" and me.meter >= 100 and self._super_now(me, kit, seen, gap):
            return self._mark("super", motion_frames("super", (self._strength(),)))
        grab = self._grab_input(me, kit, seen, gap)
        if grab is not None:
            return grab
        read = self._read_counter(me, other, seen, gap)
        if read is not None:
            return read
        if not airborne and gap <= me.stats.throw_range and self._chance(THROW_CHANCE):
            stand_up = max(0, STEP_GAP + 1 - self._since_down)      # 앉아 있었으면 일어선 뒤에 잡는다
            return [hold(5)] * stand_up + [tap(6, "main_heavy")]
        ground = [normal for normal in kit.normals if normal.posture != "jump"]
        reachable = [normal for normal in ground if normal.reach + HALF_BODY >= gap]
        jumpy = len(self._air_seen) * JUMPY_SHARE <= sum(self._air_seen) * 100
        committal = ("shot",) if airborne or jumpy else ("shot", "rush", "strike")     # 떠 있는(자꾸 뛰는) 상대에게 돌진하지 않는다
        if jumpy:
            reachable = [normal for normal in reachable if normal.total <= QUICK_TICKS]
        if reachable and self._chance(level.attack):
            if not airborne and self._combo_start(me, reachable, gap):
                return []                             # _next가 이번 틱부터 콤보 장을 낸다
            special = self._special(me, kit, gap, own_shot, committal) if self._chance(level.special) else None
            if special is not None:
                return special
            normal = reachable[self._dice.randbelow(len(reachable))]
            frames = [self._normal_input(normal)]
            if level.combo and normal.cancel and self._chance(COMBO_CHANCE):
                follow = self._special(me, kit, 0, own_shot, roles_wanted=("rush", "shot"))
                if follow is not None:
                    frames += [hold(2 if normal.posture == "crouch" else 5)] * COMBO_DELAY + follow
            return frames
        roll = self._dice.randbelow(100)
        if gap > FAR:
            if self._chance(level.special):
                special = self._special(me, kit, gap, own_shot, committal)
                if special is not None:
                    return special
            if roll < 15 and can_jump:
                return self._jump_in(me, kit)
            if roll < 30 and self._charges(me):
                return [self._waiting(me)] * self._between(RISE_WAIT // 2, RISE_WAIT + 10)   # 앉아 기다린다
            if roll < 40 and level.reaction <= LEVELS["normal"].reaction:
                return [hold(6), hold(5)] + [hold(6)] * self._between(8, 20)      # 앞 앞: 달리기
            return [hold(6)] * self._between(8, 24)
        if self._chance(level.special):
            special = self._special(me, kit, gap, own_shot, committal)
            if special is not None:
                return special
        quick = level.reaction <= LEVELS["normal"].reaction
        if self._outranged(me, other):
            # 손발이 짧다(3단계 진단: 상대 기본기만 닿는 거리에서 걸어 들어가거나 달려들다 크게 맞았다).
            # 그 거리에서는 막으며 기다리거나 물러나고, 상대가 헛친 틈에만 특수기나 달리기로 파고든다.
            # 돌진 기술이 닿으면 그것으로, 없으면 닿는 거리의 다른 특수기로 친다(4단계 첫 묶음 진단: 돌진만 보면 돌진이
            # 없는 캐릭터는 틈을 보고도 달리기만 했고, 둘을 주사위로 고르면 국방부가 시동 18틱인 철통 경계를 섞었다).
            if self._opening(seen) and quick:
                rush = (self._special(me, kit, gap, own_shot, ("rush",))
                        or self._special(me, kit, gap, own_shot, ("strike",)))
                return rush if rush is not None else [hold(6), hold(5)] + [hold(6)] * self._between(3, 8)
            if gap <= self._danger(other) and self._calm < CALM_TICKS:
                if roll < 30 and not self._back_to_wall(me):
                    return [hold(4)] * self._between(4, 10)        # 상대 사거리 밖으로 물러난다
                if roll < 40 and gap > 30 and can_jump:
                    return self._jump_in(me, kit)
                # 막으며 기다린다(다가오는 상대, 헛친 틈). 모아 쓰는 난이도(보통·어려움)는 이때 늘 앉아 막는다: 반쯤만 막으면
                # 아무 단추 대역의 기본기에 그대로 맞아 손발이 짧은 캐릭터 컴퓨터가 크게 졌다(몸 다양화 과제 8, 국방부 69%)
                return [hold(1) if self._charges(me) else self._waiting(me)] * self._between(3, 8)
            if gap <= self._danger(other):                         # 한동안 위협이 없다: 다가가 붙는다
                if jumpy and self._charges(me) and kit.roles.get("charge_up") == "rise":
                    # 자꾸 뛰는 상대에게는 걸어 들어가지 않고 앉아 모은다(걸으면 모은 것이 풀려 솟구치기로 맞받지 못하고
                    # 제자리 점프 공격에 맞았다. 몸 다양화 과제 8)
                    return [self._waiting(me)] * self._between(3, 8)
                if roll < 35 and quick:
                    return [hold(6), hold(5)] + [hold(6)] * self._between(4, 10)
                if roll < 50 and gap > 30 and can_jump:
                    return self._jump_in(me, kit)
                if roll < 90:
                    return [hold(6)] * self._between(4, 10)
                return [self._waiting(me)] * self._between(3, 8)
            if roll < 50:
                return [hold(6)] * self._between(2, 6)              # 상대 사거리 끝까지만 다가간다
            return [self._waiting(me)] * self._between(4, 10)
        if roll < 25 and not self._back_to_wall(me):  # 사거리가 길다: 물러나 거리를 지키기도 한다
            return [hold(4)] * self._between(6, 16)
        if roll < 45:
            return [self._waiting(me)] * self._between(4, 12)
        if roll < 55 and gap > 30 and can_jump:
            return self._jump_in(me, kit)
        if roll < 75 and quick:
            return [hold(6), hold(5)] + [hold(6)] * self._between(4, 10)
        return [hold(6)] * self._between(4, 12)

    def _special(self, me, kit: _Kit, gap: int, own_shot: bool, roles_wanted=("shot", "rush", "strike")) -> list | None:
        """거리에 맞는 특수기의 입력. 없으면 None."""
        options = []
        for motion, role in kit.roles.items():
            if role not in roles_wanted or (motion == "charge_up" and not self._charged()):
                continue
            aimed = role == "shot" and _aimed(me.character.moves[me.character.commands[motion]["light"]])
            if ((role == "shot" and not own_shot
                 and ((gap == 0 and not aimed) or self._shot_button(me, motion, gap) is not None))
                    or (role == "rush" and gap <= RUSH_GAP) or (role == "strike" and gap <= STRIKE_GAP)):
                options.append(motion)
        if not options:
            return None
        motion = options[self._dice.randbelow(len(options))]
        aimed = kit.roles[motion] == "shot" and _aimed(me.character.moves[me.character.commands[motion]["light"]])
        return self._command(me, motion, self._shot_button(me, motion, gap) if aimed else None)

    def _command(self, me, motion: str, strength: str | None = None) -> list:
        """커맨드 입력. strength를 주면 그 단추(약·강), 없으면 주사위로 고른다. 강화판은 기력이 될 때 가끔."""
        versions = me.character.commands[motion]
        if self._level.meter == "all" and me.meter >= 50 and "ex" in versions and self._chance(EX_CHANCE):
            buttons = ("main_light", "main_heavy")
        else:
            buttons = (strength or self._strength(),)
        if motion == "charge_up" and self._charged():
            return self._mark(motion, rise_frames(buttons))   # 이미 앉아 기다렸다
        return self._mark(motion, motion_frames(motion, buttons))

    @staticmethod
    def _shot_button(me, motion: str, gap: int) -> str | None:
        """이 거리에서 서 있는 상대에게 맞는 탄 판의 단추(약 판 먼저, 아니면 강 판). 곧은 탄은 SHOT_GAP 밖이면 약."""
        versions = me.character.commands[motion]
        for version, button in (("light", "main_light"), ("heavy", "main_heavy")):
            move = me.character.moves[versions[version]]
            if move.projectile is not None:
                near, far = shot_range(move)
                if near <= gap <= far:
                    return button
        return None

    @staticmethod
    def _grabbable(seen: _Seen) -> bool:
        """잡는 판정이 잡는 상대: 땅에 서 있고 뛰려는 중·넘어짐·일어섬·경직(맞음·막음)이 아니다(최종 검토 M1)."""
        return not (seen.y > 0 or seen.state in ("air", "prejump") or seen.state in _DOWNED
                    or seen.state in _STUNNED_SEEN)

    @staticmethod
    def _super_now(me, kit: _Kit, seen: _Seen, gap: int) -> bool:
        """기력이 가득할 때 필살기를 낼 자리인가. 탄 필살기는 어디서든, 붙잡기 필살기는 잡을 수 있는 상대가 잡는 상자에 닿을
        때만(4묶음 검토 초점 2), 그 밖은 돌진 거리 안에서."""
        if kit.counter_super:                 # 받아넘기기 필살기는 상대 타격을 읽은 _counter_input만 낸다
            return False
        if kit.grab_super:
            move = me.character.moves[me.character.commands["super"]["light"]]
            return Cpu._grabbable(seen) and gap <= max(hit.box[2] for hit in move.hits) + HALF_BODY
        return kit.shot_super or gap <= RUSH_GAP + 10

    def _grab_input(self, me, kit: _Kit, seen: _Seen, gap: int) -> list | None:
        """땅에 선 상대가 붙잡기 손이 닿는 거리면 special 확률로 그 커맨드(닿는 판: 약이 닿으면 약, 아니면 강).

        넘어졌거나 일어서는 중이거나 경직(맞음·막음)인 상대는 판정이 잡지 않으므로 고르지 않는다(최종 검토 M1).
        """
        motion = next((name for name, role in kit.roles.items() if role == "grab"), None)
        if motion is None or not self._grabbable(seen):
            return None
        versions = me.character.commands[motion]
        reaches = [button for version, button in (("light", "main_light"), ("heavy", "main_heavy"))
                   if me.character.moves[versions[version]].throw
                   and gap <= _grab_reach(me.character.moves[versions[version]])]
        # 한동안 치지 않고 막기만 하는 상대에게는 치기 확률로 잡는다(붙잡기는 막기를 이기는 수단이다. 몸 다양화 과제 8:
        # 국방부 키가 줄자 막는 상대를 잡는 판이 10번 중 7번으로 줄었다). 보통·어려움만이고 쉬움은 그대로 둔다(최종 검토:
        # 쉬움에도 걸려 막기만 하는 초보가 쉬움에서 세 배 자주 잡혔다)
        boosted = self._calm >= CALM_TICKS and self._level.reaction <= LEVELS["normal"].reaction
        chance = self._level.attack if boosted else self._level.special
        if not reaches or not self._chance(chance):
            return None
        stand_up = max(0, STEP_GAP + 1 - self._since_down)    # 앉아 있었으면 일어선 뒤에 낸다
        return [hold(5)] * stand_up + self._command(me, motion, reaches[0])

    def _counter_motion(self, me) -> str | None:
        """받아넘기기(받는 자세) 커맨드. 받아넘기기형이 아니면 None."""
        return next((name for name, role in self._kit_for(me.character).roles.items() if role == "counter"), None)

    def _read_counter(self, me, other, seen: _Seen, gap: int) -> list | None:
        """받아넘기기형: 최근(READ_TICKS) 친 상대가 땅에서 제 기본기가 닿는 거리에 있으면 special 확률로 미리 받는 자세를
        낸다(창이 긴 강 판). 보통·쉬움은 늦게 봐서 보이는 타격에 맞춰서는 받을 수 없다(최종 검토 C1: 보통에서 0번).
        받아넘기기형이 아니면 주사위를 쓰지 않는다(다른 캐릭터의 판이 바뀌지 않게)."""
        motion = self._counter_motion(me)
        if (motion is None or self._struck > READ_TICKS or seen.y > 0 or seen.state in ("air", "prejump")
                or seen.state in _DOWNED or gap > self._danger(other)
                or not self._chance(self._level.special // READ_SHARE)):
            return None
        return self._command(me, motion, "main_heavy")

    def _air_counter_input(self, me, other) -> list | str | None:
        """뛰어든 상대를 받는 때: 내려오며 치는 때(뛴 지 대략 prejump + air_ticks × 3/4틱)가 강 판 받는 창 가운데에 들게
        낸다. 이제 낼 때면 그 입력, 아직 이르면 None, 창이 그때를 덮지 못할 만큼 늦었으면 'late'."""
        motion = self._counter_motion(me)
        counter = me.character.moves[me.character.commands[motion]["heavy"]].counter
        if (self._kit_for(me.character).counter_super and self._level.meter != "none" and me.meter >= 100
                and self._approaching):
            motion = "super"                      # 받아넘기기 필살기(5묶음): 기력이 가득하면 다가오는 상대를 필살기로 받는다
            # 제자리 점프에는 쓰지 않는다(5단계 ① 과제 3: 빈 점프로 기력을 털 수 있었다)
            counter = me.character.moves[me.character.commands["super"]["light"]].counter
        frames = len(motion_frames(motion, ("main_heavy",)))
        opens, closes = frames + counter.window[0], frames + counter.window[1]
        hit_at = other.stats.prejump + other.stats.air_ticks * 3 // 4
        elapsed = self._seen_air + self._level.reaction          # 상대가 뛴 지 지난 틱(본 틱 + 보는 늦음)
        if elapsed > hit_at - opens:
            return "late"
        if elapsed >= hit_at - (opens + closes) // 2:
            return self._mark(motion, motion_frames(motion, ("main_heavy",)))
        return None

    def _counter_input(self, me, seen: _Seen) -> list | None:
        """보이는 타격이 받는 창 안에 닿을 판(약·강)의 받아넘기기 입력. 맞는 판이 없으면 None(주사위를 쓰지 않는다).

        상대의 지금 동작 틱은 본 틱 + 보는 늦음으로 어림한다. 창이 열리기까지는 커맨드 입력 장 수 + 창 첫 틱이다
        (상대 동작 틱은 판정 전에 한 번 더 오른다. 장 수 − 1로 셌더니 창 바로 앞 틱에 맞았다, 최종 검토 I2).
        타격은 닿는 첫 틱에 맞으므로 그 첫 틱이 창 안이어야 한다(빠른 기본기는 늦게 보는 만큼 받지 못한다).
        """
        motion = next((name for name, role in self._kit_for(me.character).roles.items() if role == "counter"), None)
        move = seen.move
        if motion is None or move is None or not move.hits or move.throw or not me.actionable():
            return None
        now = seen.move_tick + self._level.reaction
        first = min(hit.active[0] for hit in move.hits)
        if self._kit_for(me.character).counter_super and self._level.meter != "none" and me.meter >= 100:
            frames = motion_frames("super", ("main_heavy",))     # 받아넘기기 필살기(5묶음): 강 판처럼 창을 잰다
            counter = me.character.moves[me.character.commands["super"]["light"]].counter
            opens = len(frames) + counter.window[0]
            if opens <= first - now <= opens + counter.window[1] - counter.window[0]:
                return self._mark("super", frames)
        for version, button in (("light", "main_light"), ("heavy", "main_heavy")):
            counter = me.character.moves[me.character.commands[motion][version]].counter
            if counter is None:
                continue
            opens = len(motion_frames(motion, (button,))) + counter.window[0]
            closes = opens + counter.window[1] - counter.window[0]
            first = min(hit.active[0] for hit in move.hits)
            if opens <= first - now <= closes:
                return self._mark(motion, motion_frames(motion, (button,)))
        return None

    def _throwing(self) -> bool:
        """남은 계획이 잡기(앞 + 손 강)뿐인가(받는 자세는 잡기를 받지 못하므로 버리지 않는다)."""
        pressed = [frame for frame in self._plan if frame.pressed]
        return bool(pressed) and all(frame.pressed == {"main_heavy"} and frame.direction == 6 for frame in pressed)

    @staticmethod
    def _stance(seen: _Seen) -> bool:
        """본 상대가 받는 자세의 창 안(또는 창이 열리기 전)인가."""
        move = seen.move
        return (seen.state == "attack" and move is not None and move.counter is not None
                and seen.move_tick <= move.counter.window[1])

    @staticmethod
    def _rise_gap(me, motion: str, version: str = "light") -> int:
        """솟구치기 기술(그 판)이 닿는 거리(도트): 타격 범위 앞 끝 + 솟으며 나가는 거리 + 몸 반 폭 + 여유."""
        move = me.character.moves[me.character.commands[motion][version]]
        return max(hit.box[2] for hit in move.hits) + _advance(move) + HALF_BODY + ANTI_AIR_MARGIN

    def _low_enough(self, me, other, seen: _Seen, motion: str) -> bool:
        """떠 있는 상대가 내려오며 솟구치기의 타격 범위 높이 안까지 왔는가(꼭대기에서 내면 헛친다).

        땅에 있거나 뛰어오르기 직전인 상대는 늘 맞는 높이다.
        """
        if seen.y <= 0:
            return True
        move = me.character.moves[me.character.commands[motion]["light"]]
        top = max(hit.box[3] for hit in move.hits)
        return self._descending and seen.y // SUB + other.stats.hurt_air[1] <= top - ANTI_AIR_MARGIN

    def _rise(self, me) -> str | None:
        """지금 낼 수 있는 솟구치기(무적으로 시작하는) 기술의 커맨드. charge_up(→↓→ 묶음)은 앉아 RISE_WAIT 틱 기다렸을 때만."""
        for motion, role in self._kit_for(me.character).roles.items():
            if role == "rise" and (motion != "charge_up" or self._charged()):
                return motion
        return None

    def _jump_in(self, me, kit: _Kit) -> list:
        """앞으로 뛰어 내려오면서 점프 기본기."""
        air = [normal for normal in kit.normals if normal.posture == "jump"]
        rise = me.stats.prejump + me.stats.air_ticks // 2 - 2
        frames = [hold(9)] + [hold(5)] * rise
        if air:
            frames.append(tap(5, air[self._dice.randbelow(len(air))].button))
        return frames + [hold(5)] * 12

    def _waiting(self, me) -> InputFrame:
        """기다리는 틱: 솟구치기 기술을 모아 쓰는 캐릭터는 아래·뒤(↙)로 앉아 막으며 모은다(쉬움은 모으지 않는다).

        아래(↓)만 쥐면 모이기는 하지만 막지 못한다(3단계 진단: 맞은 순간의 절반이 그때였다). 앉아 막을지는 결정마다
        난이도의 막기 확률(block)로 한 번 굴린다(보통은 반쯤 막고 어려움은 거의 늘 막는다).
        """
        if not self._charges(me):
            return InputFrame()
        if self._wait_guard is None:
            self._wait_guard = self._chance(self._level.block)
        return hold(1) if self._wait_guard else hold(2)

    def _outranged(self, me, other) -> bool:
        """상대의 땅 기본기가 내 것보다 멀리 닿는가(손발이 짧은 쪽). 손발이 짧은 캐릭터끼리는 길이가 같아도 그렇다.

        같은 짧은 손발을 '내가 길다'로 보면 물러나며 재는 규칙을 타서, 같은 기본기를 쓰는 상대(국방부·외교부·문체부)를
        맡은 아무 단추 대역에게 거의 다 졌다(4단계 첫 묶음 진단). 그래서 막으며 기다리다 헛친 틈에 파고든다.
        긴 손발끼리(기후부 거울판)는 원래 잘 싸웠고, 같다고 조심하게 하면 제자리에서 뛰는 상대에게 묶여 시간 끝으로 갔다.
        키 차이(몸 다양화, 2026-11-14)로 같은 기본기의 범위가 1~3도트씩 달라졌으므로 SAME_REACH 안의 차이는 같은 길이로 본다
        (1도트 짧은 교육부가 기후부를 막으며 받아쳐 21:3으로 이겼고, 1도트 긴 노동부는 맨몸 대역에게 물러나다 거의 다 졌다).
        """
        def reach(character):
            return max(normal.reach for normal in self._kit_for(character).normals if normal.posture != "jump")

        mine, theirs = reach(me.character), reach(other.character)
        if abs(mine - theirs) <= SAME_REACH:
            return mine < SHORT_REACH
        return mine < theirs

    def _danger(self, other) -> int:
        """상대 땅 기본기가 닿는 거리(도트): 그 범위 끝 + 몸 반 폭 + 여유."""
        reach = max(normal.reach for normal in self._kit_for(other.character).normals if normal.posture != "jump")
        return reach + HALF_BODY + DANGER_MARGIN

    @staticmethod
    def _opening(seen: _Seen) -> bool:
        """본 상대가 기술을 헛치거나 막힌 뒤의 회복 구간인가(타격이 다 지났고 동작이 남았다)."""
        move = seen.move
        return (seen.state == "attack" and move is not None and bool(move.hits) and not move.throw
                and max(hit.active[1] for hit in move.hits) < seen.move_tick < move.total)

    def _charges(self, me) -> bool:
        """앉아 기다리는가(옛 모으기의 습관): charge_up 커맨드(→↓→ 묶음)에 특수기가 있는 캐릭터이고 쉬움이 아니다. 솟구치기형은 맞받아치기에,
        기획예산처는 모으는 돌진인 재정 운용에 쓴다(최종 검토 C1: 솟구치기에만 열려 있어 재정 운용을 쓰지 못했다)."""
        kit = self._kit_for(me.character)
        return self._level.anti_air >= LEVELS["normal"].anti_air and "charge_up" in kit.roles

    def _charged(self) -> bool:
        return self._down >= RISE_WAIT

    @staticmethod
    def _normal_input(normal: _Normal) -> InputFrame:
        return tap(2 if normal.posture == "crouch" else 5, normal.button)

    def _kit_for(self, character) -> _Kit:
        found = self._kits.get(character.id)
        if found is None:
            found = self._kits[character.id] = _kit(character)
        return found

    @staticmethod
    def _back_to_wall(me) -> bool:
        if me.facing > 0:
            return me.x <= (WALL + 4) * SUB
        return me.x >= (STAGE_W - WALL - 4) * SUB

    # ── 주사위 ──
    def _strength(self) -> str:
        return ("main_light", "main_heavy")[self._dice.randbelow(2)]

    def _chance(self, percent: int) -> bool:
        return self._dice.randbelow(100) < percent

    def _between(self, low: int, high: int) -> int:
        return low + self._dice.randbelow(high - low + 1)
