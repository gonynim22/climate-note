"""키 상태 → 방향, 입력 기록, 커맨드 판정. Qt를 쓰지 않는다.

방향은 바라보는 쪽 기준의 숫자판 표기다: 5 중립, 6 앞, 4 뒤, 2 아래, 8 위, 3 아래·앞, 1 아래·뒤, 9 위·앞, 7 위·뒤.

사무용 키보드에서 잘 나가게 하려고 판정을 넉넉히 둔다(설계 4절):
- 대각선은 건너뛰어도 되고(아래를 뗀 뒤 STEP_GAP 틱 안에 앞), 대각선에서 끝나도 된다(아래 → 아래·앞 + 단추).
  다만 앉은 채 대각선을 누르고 있거나 일어나 걸어 나가며 치는 단추가 특수기가 되지 않도록, 대각선에서 끝나면
  DIAGONAL_GAP 틱 안에, 대각선을 건너뛰면 SKIP_SPAN 틱 안에 단추가 와야 한다.
- 앉아 막기(아래·뒤)에서 앞으로 굴린 1→3→6도 4분의 1 돌리기로 본다.
- 단추는 마지막 방향 뒤 BUTTON_GAP 틱 안이면 방향키를 뗀 뒤여도 된다. 세 키를 함께 누를 일이 없다.
- 단추를 먼저 눌렀어도 BUTTON_BUFFER 틱 동안 기억한다.
- 좌우(상하)를 함께 누르면 나중에 누른 쪽을 따른다.
- 모으기(↓ 모았다 ↑)는 없앴다(콤보 설계 11절, 2026-11-20 사용자 "잘 발동이 안 돼"). 솟구치는 기술(charge_up)은 올려치기와
  같은 →↓→ 묶음으로 낸다: 약 = 솟구치는 기술, 강 = 올려치기(없으면 솟구치는 기술 강 판), 약·강 = 강화판.
- →↓→ 묶음(콤보 설계 4.2절)만은 넉넉히 읽지 않는다(사용자 "대각선이 어렵다"): → 를 톡 치고(LAUNCH_TAP 틱 안) ↓,
  → + 단추. 키가 겹쳐 ↘가 스치거나 키 사이에 잠깐(LAUNCH_GAP 틱) 중립이 끼어도 된다. 길게 걷다가 넣은 ↓→·↓↘→, 굴리기
  끝의 →에서 이어 넣은 것(↓↘→ ↓↘→)은 전과 같은 ↓↘→·초필살기다. 아래(↓·↘·↙) 위에서 누른 단추는 올려치기가 아니다
  (앉아 기본기). →를 쥔 채 ↓를 톡 친 →↘→는 받지 않는다(사용자 2026-11-21 "빼기": 걷다가 서서 친 단추다).
- 앉아 있다가(↓·↙·↘를 SIT_TICKS 틱 넘게 쥐다가) 넣은 →↓→는 ↓→↓→로도 읽히지만 초필살기가 아니다(사용자 2026-11-21
  "솟구치는 기술로"). 그보다 짧게 쥔 ↓ 뒤는 천천히 넣은 초필살기 커맨드일 수 있어 초필살기가 먼저다. →↓→ 의 아래
  구간에서 레버가 ↓/↘ 사이를 떨린 꼴(→ ↓ ↘ ↓ →)도 초필살기가 아니다. 단추를 눌러 기술을 낸 돌리기는 초필살기의 앞
  절반으로 세지 않는다(올려치기 뒤의 ↓↘→ 가 초필살기로 바뀌지 않게).
- 바로 기술(휴대폰 체험판 [기술]·[초필살] 단추, 2026-11-18): 장의 shortcut이 커맨드 이름이면 그 장에 누른 단추를 그
  커맨드로 돌린 것으로 본다. 키보드는 쓰지 않고, 컴퓨터 상대는 솟구치는 기술에만 쓴다(cpu.rise_frames).
"""
from collections import deque
from dataclasses import dataclass

STEP_GAP = 10           # 아래를 뗀 뒤 앞이 들어와야 하는 틱
MOTION_SPAN = 24        # 아래를 뗀 뒤 단추까지의 틱(앉았다가 한참 걸은 뒤의 단추는 커맨드가 아니다)
BUTTON_GAP = 10         # 마지막 방향 뒤 단추가 들어와야 하는 틱
DIAGONAL_GAP = 8        # 대각선에서 끝난 굴리기: 대각선이 시작된 뒤 단추까지의 틱
SKIP_SPAN = 14          # 대각선을 건너뛴 굴리기: 아래를 뗀 뒤 단추까지의 틱
BUTTON_BUFFER = 6       # 먼저 누른 단추를 기억하는 틱
SUPER_SPAN = 40         # 두 번 돌리기 전체가 들어와야 하는 틱
LAUNCH_SPAN = 20        # 올려치기: 아래(↓·↘)가 시작된 뒤 단추(단추가 먼저면 마지막 →)까지의 틱
LAUNCH_TAP = 10         # 올려치기 →↓→: 첫 →를 누르고 있던 틱(이보다 길면 걷던 것이다: ↓→는 ↓↘→ 기술로 읽는다)
LAUNCH_GAP = 6          # 올려치기 →↓→: 키와 키 사이에 낄 수 있는 중립 틱
SIT_TICKS = 20          # →↓→ 앞에 이보다 길게 앉아(↓·↙·↘) 있었으면 ↓→↓→(초필살기)로 읽지 않는다(1/3초)
EX_GAP = 3             # 같은 줄의 약·강을 '함께' 눌렀다고 보는 틱 차이(키보드는 두 키가 조금 어긋난다)
DASH_TAP = 15           # 두 번 누르기: 첫 누름의 길이(걷다가 다시 걷는 것, 막다가 다시 막는 것과 가른다)
DASH_GAP = 12           # 두 번 누르기: 첫 누름을 뗀 뒤 다시 누를 때까지의 틱
HISTORY_TICKS = 90

# 단추 넷: main 줄은 장비(맨몸형은 손), sub 줄은 몸(맨몸형은 발). 줄마다 약(light)·강(heavy)이 있다.
BUTTONS = ("main_light", "main_heavy", "sub_light", "sub_heavy")
KEYS = ("up", "down", "left", "right") + BUTTONS
STRENGTH = {"main_light": "light", "main_heavy": "heavy", "sub_light": "light", "sub_heavy": "heavy"}
PARTNER = {"main_light": "main_heavy", "main_heavy": "main_light", "sub_light": "sub_heavy", "sub_heavy": "sub_light"}
_NONE = frozenset()
_NUMPAD = {(-1, -1): 1, (0, -1): 2, (1, -1): 3, (-1, 0): 4, (0, 0): 5, (1, 0): 6, (-1, 1): 7, (0, 1): 8, (1, 1): 9}
_FORWARD, _BACK, _DOWNS, _UPS = (3, 6), (1, 4), (1, 2, 3), (7, 8, 9)


@dataclass(frozen=True)
class InputFrame:
    """한 틱의 입력. held는 누르고 있는 단추, pressed는 이 틱에 새로 누른 단추다."""
    direction: int = 5
    held: frozenset = _NONE
    pressed: frozenset = _NONE
    shortcut: str | None = None          # 바로 기술: 이 장에 누른 단추를 이 커맨드(qcf·qcb·charge_up·super)로 본다


def tap(direction: int = 5, *buttons: str) -> InputFrame:
    """이 틱에 buttons를 새로 눌렀다."""
    return InputFrame(direction, frozenset(buttons), frozenset(buttons))


def hold(direction: int = 5, *buttons: str) -> InputFrame:
    """buttons를 누르고 있다(새로 누른 것은 아니다)."""
    return InputFrame(direction, frozenset(buttons), _NONE)


class KeyState:
    """창이 알려 주는 누름·뗌을 모아 틱마다 InputFrame으로 낸다."""

    def __init__(self):
        self._held: dict[str, int] = {}      # 키 → 누른 순서
        self._fresh: dict[str, int] = {}     # 지난 틱 뒤에 새로 누른 키(그새 뗐어도 한 틱은 센다)
        self._order = 0
        self._shortcut: str | None = None    # 다음 장에 실을 바로 기술 커맨드

    def press(self, key: str) -> None:
        if key not in KEYS or key in self._held:     # 누르고 있는 키의 자동 반복은 새 입력이 아니다
            return
        self._order += 1
        self._held[key] = self._fresh[key] = self._order

    def release(self, key: str) -> None:
        self._held.pop(key, None)

    def clear(self) -> None:
        self._held.clear()
        self._fresh.clear()
        self._shortcut = None

    def shortcut(self, command: str, button: str) -> None:
        """바로 기술: 다음 장에 button을 새로 누르고(누르고 있지는 않는다) 그 누름을 command로 돌린 것으로 실어 보낸다."""
        if button not in BUTTONS:
            return
        self._order += 1
        self._fresh[button] = self._order
        self._shortcut = command

    def direction(self, facing: int) -> int:
        """지금 누르고 있는 방향(바라보는 쪽 기준 숫자판). 장을 내지 않고 본다(바로 기술이 방향으로 기술을 고른다)."""
        return _direction({**self._fresh, **self._held}, facing)

    def frame(self, facing: int) -> InputFrame:
        active = {**self._fresh, **self._held}
        fresh, self._fresh = self._fresh, {}
        shortcut, self._shortcut = self._shortcut, None
        return InputFrame(_direction(active, facing),
                          frozenset(button for button in BUTTONS if button in active),
                          frozenset(button for button in BUTTONS if button in fresh), shortcut)


def _direction(active: dict, facing: int) -> int:
    """눌린 키(키 → 누른 순서)에서 방향. 좌우(상하)를 함께 누르면 나중에 누른 쪽."""
    def axis(negative: str, positive: str) -> int:
        a, b = active.get(negative, 0), active.get(positive, 0)
        return 0 if not a and not b else (1 if b > a else -1)

    forward = axis("left", "right") * (1 if facing >= 0 else -1)
    return _NUMPAD[(forward, axis("down", "up"))]


class History:
    """최근 입력을 기억하고 단추에 붙은 커맨드를 찾는다. 틱마다 push를 한 번 부른다."""

    def __init__(self, limit: int = HISTORY_TICKS):
        self._frames: deque = deque(maxlen=limit)
        self._tick = -1                              # 마지막으로 넣은 틱(절대 번호)
        self._consumed = {button: -1 for button in BUTTONS}

    def push(self, frame: InputFrame) -> None:
        self._frames.append(frame)
        self._tick += 1

    def copy(self) -> "History":
        """같은 입력을 기억하는 따로 된 사본(장은 바뀌지 않는 값이라 목록만 새로 만든다). 미리 읽기용(cpu)."""
        twin = History.__new__(History)
        twin._frames = deque(self._frames, maxlen=self._frames.maxlen)
        twin._tick = self._tick
        twin._consumed = dict(self._consumed)
        return twin

    def _button_index(self, button: str, reuse: bool = False) -> int | None:
        """기억하고 있는 가장 최근 단추의 자리(기록 안 번호). reuse가 아니면 이미 쓴 누름은 건너뛴다."""
        frames = self._frames
        first_tick = self._tick - len(frames) + 1
        for index in range(len(frames) - 1, max(-1, len(frames) - 1 - BUTTON_BUFFER), -1):
            if button in frames[index].pressed and (
                    reuse or first_tick + index > self._consumed[button]):
                return index
        return None

    def pressed(self, button: str) -> bool:
        return self._button_index(button) is not None

    def shortcut_press(self, button: str) -> bool:
        """아직 쓰지 않은 가장 최근 누름이 바로 기술(휴대폰 단추)인가. 그 누름은 기술이 아니면 아무것도 내지 않는다."""
        index = self._button_index(button)
        return index is not None and self._frames[index].shortcut is not None

    def consume(self, button: str) -> None:
        """이 단추를 동작에 썼다. 같은 누름이 다시 쓰이지 않게 한다."""
        self._consumed[button] = self._tick

    def together(self, button: str) -> bool:
        """button의 가장 최근 누름과 EX_GAP 틱 안에(앞이든 뒤든) 같은 줄의 짝 단추도 눌렸는가. 이미 쓴 누름도 센다."""
        at = self._button_index(button, reuse=True)
        if at is None:
            return False
        frames, partner = self._frames, PARTNER[button]
        return any(partner in frames[index].pressed
                   for index in range(max(0, at - EX_GAP), min(len(frames), at + EX_GAP + 1)))

    def dash(self) -> str | None:
        """이번 틱에 두 번 누르기가 끝났는가: 'forward'(앞 앞)·'back'(뒤 뒤)·None. 대각선은 세지 않는다."""
        directions = [frame.direction for frame in self._frames]
        last = len(directions) - 1
        side = directions[last] if directions else 5
        if side not in (4, 6) or last < 2 or directions[last - 1] != 5:
            return None
        first_end = last - 1
        while first_end >= 0 and directions[first_end] == 5:
            first_end -= 1
        if first_end < 0 or directions[first_end] != side or last - 1 - first_end > DASH_GAP:
            return None
        # 첫 누름의 길이: 같은 좌우 키를 누르고 있던 틱은 대각선(앉아 막기 등)이어도 센다
        if first_end - _run_start(directions, first_end, (side - 3, side, side + 3)) + 1 > DASH_TAP:
            return None
        return "forward" if side == 6 else "back"

    def command(self, button: str) -> str | None:
        found = self.commands(button)
        return found[0] if found else None

    def commands(self, button: str, *, reuse: bool = False, lenient: bool = False) -> tuple:
        """단추에 붙은 커맨드를 급이 높은 순서로: super, launch, charge_up, qcf, qcb.

        launch(올려치기)와 charge_up(솟구치는 기술)은 같은 입력 →↓→ 묶음이다(콤보 설계 11절, 2026-11-20: 모으기를
        없앴다. charge_up이라는 이름은 옛 입력 ↓ 모았다 ↑ 에서 왔다). 어느 판이 나갈지는 싸움꾼이 단추로 고른다.

        reuse는 이미 기본기에 쓴 누름도 다시 본다(단추를 먼저 누르고 커맨드를 뒤에 마친 경우). 이때는 대각선을 지나
        옆까지 돌린 것만 받는다. lenient면 reuse여도 넉넉한 판정 그대로다(사슬로 나간 기본기: 이어 넣기 창의 누름이
        사슬에 쓰였어도 ↘에서 끝낸 굴리기가 전처럼 기술이 된다, 검토 2026-11-20).
        """
        pressed_at = self._button_index(button, reuse)
        if pressed_at is None:
            return ()
        directions = [frame.direction for frame in self._frames]
        shortcut = self._frames[pressed_at].shortcut
        found = [] if shortcut is None else [shortcut]             # 바로 기술이 먼저(돌린 커맨드는 그다음)
        full = reuse and not lenient
        forward = _quarter(directions, len(directions) - 1, pressed_at, _FORWARD, full=full)
        pressed = [bool(frame.pressed) for frame in self._frames]
        zone = _forward_down_forward(directions, pressed_at, pressed)          # →↓→ 의 아래 구간 시작, 아니면 None
        first = None if forward is None else _doubled(directions, forward, pressed_at, pressed)
        if first is not None and (zone is None or _super_over_rising(directions, first, zone)):
            found.append("super")
        if zone is not None:
            found += ["launch", "charge_up"]
        if forward is not None:
            found.append("qcf")
        if _quarter(directions, len(directions) - 1, pressed_at, _BACK, full=full) is not None:
            found.append("qcb")
        return tuple(dict.fromkeys(found))


def _run_start(directions: list, index: int, members: tuple) -> int:
    while index > 0 and directions[index - 1] in members:
        index -= 1
    return index


def _last(directions: list, before: int, members: tuple) -> int | None:
    for index in range(before, -1, -1):
        if directions[index] in members:
            return index
    return None


def _quarter(directions: list, until: int, pressed_at: int | None, side: tuple, *, full: bool = False):
    """until 자리까지에서 가장 최근의 4분의 1 돌리기(아래 → side). (아래를 뗀 자리, 옆이 시작된 자리)를 돌려준다.

    side는 (대각선, 옆)이다. pressed_at을 주면 단추와의 간격도 본다. full이면 대각선을 지나 옆까지 간 것만 받는다.
    """
    diagonal, flat = side
    last_side = _last(directions, until, side)
    if last_side is None:
        return None
    side_start = _run_start(directions, last_side, side)
    run = directions[side_start:last_side + 1]
    rolled, reached = diagonal in run, flat in run
    if full and not (rolled and reached):
        return None
    # 대각선을 지나 옆까지 갔으면 반대쪽 아래 대각선(앉아 막기)에서 시작한 것도 받는다
    starts = (2, 4 - diagonal) if rolled and reached else (2,)
    down = _last(directions, side_start - 1, starts)
    if down is None or side_start - down > STEP_GAP:
        return None
    if pressed_at is not None:
        span = MOTION_SPAN if rolled else SKIP_SPAN
        if pressed_at - last_side > BUTTON_GAP or max(pressed_at, side_start) - down > span:
            return None
        if not reached and pressed_at - side_start > DIAGONAL_GAP:
            return None
    return down, side_start


def _forward_down_forward(directions: list, pressed_at: int, pressed: list) -> int | None:
    """올려치기 →↓→: → 톡, ↓(키가 겹쳐 ↘가 스쳐도 된다), → 차례이고 단추가 가까운가. 아니면 None, 맞으면 아래 구간이
    시작된 자리(첫 → 바로 뒤, 1 이상)를 돌려준다. 초필살기와 가를 때 쓴다(_super_over_rising).

    뒤에서부터 읽는다: 마지막 → 구간, 그 앞의 아래 구간(↓·↘와 짧은 중립, ↓가 하나는 있어야 한다), 그 앞의 첫 → 구간.
    첫 →는 LAUNCH_TAP 틱 안이어야 하고(길면 걷던 것), ↓(↘)→ 굴리기의 끝이면 안 된다(↓↘→ ↓↘→가 초필살기·↓↘→로 남게).
    다만 그 ↓를 LAUNCH_TAP 틱 넘게 쥐고 있었으면(앉아서 기다리다 넣은 것) 받는다: 솟구치는 기술로 대공을 친다.
    그때도 첫 →에서 단추를 눌렀으면 아니다(그 →는 앞의 ↓↘→ 기술을 끝낸 →다: 오래 앉았다 넣은 ↓↘→를 되풀이할 때).
    달리기(→ 톡, → 톡)를 일으킨 →도 첫 →가 아니다(달려들어 넣는 ↓↘→가 그대로다). pressed는 장마다 단추를 눌렀는가.
    두 번째 검토(2026-11-21)에서 넣은 두 조건이다.
    """
    last = _last(directions, len(directions) - 1, _FORWARD)
    if last is None or directions[last] != 6 or directions[pressed_at] in _DOWNS:
        return None
    flat = _run_start(directions, last, (6,))                    # 마지막 →가 시작된 자리
    if pressed_at < flat and directions[pressed_at] != 6:        # 먼저 누른 단추(다시 읽기)는 → 위에서 누른 것만(설계 4.2절)
        return None
    zone_start = _run_start(directions, flat, (2, 3, 5)) if flat > 0 and directions[flat - 1] in (2, 3, 5) else flat
    zone = directions[zone_start:flat]                           # 아래 구간
    if 2 not in zone or zone_start == 0 or directions[zone_start - 1] != 6:
        return None
    idle = longest = 0
    for direction in zone:                                       # 키 사이의 중립은 짧아야 한다
        idle = idle + 1 if direction == 5 else 0
        longest = max(longest, idle)
    if longest > LAUNCH_GAP:
        return None
    tap_end = zone_start - 1                                     # 첫 →의 끝
    tap_start = _run_start(directions, tap_end, (6,))
    if tap_end - tap_start + 1 > LAUNCH_TAP or _dashed(directions, tap_start):
        return None
    rolled = _quarter(directions, tap_end, None, _FORWARD)       # 첫 →가 ↓(↘)→ 굴리기의 끝인가
    if rolled is not None:
        crouched = rolled[0] - _run_start(directions, rolled[0], _DOWNS) + 1
        if crouched <= LAUNCH_TAP or any(pressed[tap_start:tap_end + 1]):
            return None                                          # 짧게 스친 ↓ 뒤(↓→↓→ 초필살기 커맨드)거나 기술을 끝낸 →다
    first_down = zone_start + next(index for index, direction in enumerate(zone) if direction != 5)
    if pressed_at - last > BUTTON_GAP or max(pressed_at, last) - first_down > LAUNCH_SPAN:
        return None
    return zone_start


def _dashed(directions: list, start: int) -> bool:
    """start에서 시작한 → 가 달리기(→ 톡, → 톡)의 둘째 → 인가. History.dash와 같은 잣대: 바로 앞이 DASH_GAP 틱 안의 중립이고
    그 앞의 → 를 DASH_TAP 틱 안으로 쥐었다(길게 걷다가 뗀 것은 달리기가 아니다)."""
    idle = start - 1
    while idle >= 0 and directions[idle] == 5:
        idle -= 1
    gap = start - 1 - idle
    if gap == 0 or gap > DASH_GAP or idle < 0 or directions[idle] != 6:
        return False
    return idle - _run_start(directions, idle, (3, 6, 9)) + 1 <= DASH_TAP


def _doubled(directions: list, second: tuple, pressed_at: int, pressed: list) -> tuple | None:
    """앞 돌리기 바로 앞에 앞 돌리기가 하나 더 있고 전체가 SUPER_SPAN 안이면 그 앞 돌리기(_quarter의 값), 아니면 None.

    앞 돌리기의 옆(→)부터 둘째 돌리기의 ↓ 사이에 단추를 눌렀으면 아니다: 그 돌리기는 이미 기술을 냈다(올려치기 →↓→ + 강
    끝의 ↓→, ↓↘→ 기술. 2026-11-21). pressed는 장마다 단추를 눌렀는가이고, 이 단추의 누름(pressed_at)은 세지 않는다.
    """
    second_down_start = _run_start(directions, second[0], (2,))
    first = _quarter(directions, second_down_start - 1, None, _FORWARD)
    if first is None or max(pressed_at, second[1]) - first[0] > SUPER_SPAN:
        return None
    if any(pressed[index] for index in range(first[1], second_down_start) if index != pressed_at):
        return None
    return first


def _super_over_rising(directions: list, first: tuple, zone_start: int) -> bool:
    """→↓→ 로도 읽힌 ↓→↓→ 를 초필살기로 볼까. first는 초필살기의 앞 돌리기, zone_start는 →↓→ 의 아래 구간 시작이다.

    앞 돌리기가 →↓→ 의 아래 구간 안에 있으면(→ ↓ ↘ ↓ → : 레버가 ↓/↘ 사이를 떨렸다) 아니다. 앞 돌리기의 ↓ 를
    SIT_TICKS 틱 넘게 쥐었으면(앉아 있다가 넣은 →↓→, 사용자 2026-11-21 "솟구치는 기술로") 아니다. 앉은 길이는 앞 돌리기가
    시작한 아래 방향(↓·↙·↘)을 이어 쥔 틱이다: ↙ 에서 ← 를 거쳐 → 를 누르고 키가 겹쳐 ↘ 가 낀 꼴도 잰다(검토 2026-11-21).
    """
    if first[1] >= zone_start:
        return False
    return first[0] - _run_start(directions, first[0], _DOWNS) + 1 <= SIT_TICKS
