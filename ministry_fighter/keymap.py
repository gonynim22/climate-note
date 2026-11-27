"""조작키 표(조작키 바꾸기 설계 2026-11-27). Qt를 쓰지 않는다.

- 키는 Windows 가상 키 코드(int)다. 글자·숫자·스페이스는 Qt 키 값과 같은 수이고 방향키만 다르다(창이 바꾼다).
  한글 입력 상태에서도 가상 키 코드는 글자 키 그대로 온다.
- 바꿀 수 있는 동작은 여덟(ACTIONS). Esc(메뉴·뒤로)·Enter(확인)·M(음악)은 고정이라 고를 수 없다.
- 묶음(bindings)은 ACTIONS 차례의 (동작, 키) 튜플이다(Progress가 얼린 dataclass라 dict 대신).
- 저장 값이 하나라도 틀리면(빠진 동작·허용 밖·수 아님·겹침) 여덟 모두 기본 배치로 읽는다(normalize).
"""
ACTIONS = ("up", "down", "left", "right", "main_light", "main_heavy", "sub_light", "sub_heavy")
LEFT, UP, RIGHT, DOWN = 0x25, 0x26, 0x27, 0x28
ENTER, ESC, MUSIC, SPACE = 0x0D, 0x1B, 0x4D, 0x20
DEFAULT = (("up", UP), ("down", DOWN), ("left", LEFT), ("right", RIGHT),
           ("main_light", 0x5A), ("main_heavy", 0x58), ("sub_light", 0x41), ("sub_heavy", 0x53))   # 방향키·Z X A S
ALLOWED = frozenset({*range(0x41, 0x5B), *range(0x30, 0x3A), LEFT, UP, RIGHT, DOWN, SPACE} - {MUSIC})
_ARROW_NAMES = {UP: "↑", DOWN: "↓", LEFT: "←", RIGHT: "→"}
_FIXED = {ESC: "menu", ENTER: "confirm", MUSIC: "music"}


def as_dict(bindings) -> dict:
    return dict(bindings)


def key_of(bindings, action: str) -> int:
    return dict(bindings)[action]


def action_for(bindings, vk: int) -> str | None:
    return next((action for action, key in bindings if key == vk), None)


def fixed_action(vk: int) -> str | None:
    """바꿀 수 없는 키의 동작(Esc → menu, Enter → confirm, M → music)."""
    return _FIXED.get(vk)


_ARROW_ACTIONS = {UP: "up", DOWN: "down", LEFT: "left", RIGHT: "right"}


def resolve(vk: int, bindings, keys_screen: bool = False) -> str | None:
    """키 → 동작(앱 창과 웹 체험판이 같이 쓴다): 고정 키(Esc·Enter·M) → 조작키 화면이면 방향키 → 지금 배치."""
    fixed = fixed_action(vk)
    if fixed is not None:
        return fixed
    if keys_screen and vk in _ARROW_ACTIONS:
        return _ARROW_ACTIONS[vk]
    return action_for(bindings, vk)


def assign(bindings, action: str, vk: int) -> tuple:
    """action의 키를 vk로. vk를 다른 동작이 쓰고 있으면 두 동작의 키를 서로 바꾼다. 쓸 수 없는 키면 그대로."""
    if vk not in ALLOWED or action not in ACTIONS:
        return tuple(bindings)
    keys = dict(bindings)
    other = action_for(bindings, vk)
    if other is not None and other != action:
        keys[other] = keys[action]
    keys[action] = vk
    return tuple((name, keys[name]) for name in ACTIONS)


def normalize(raw) -> tuple:
    """저장 값(동작 → 키 dict) → 묶음. 하나라도 틀리면 DEFAULT."""
    if not isinstance(raw, dict) or set(raw) != set(ACTIONS):
        return DEFAULT
    keys = [raw[action] for action in ACTIONS]
    if not all(type(key) is int and key in ALLOWED for key in keys) or len(set(keys)) != len(keys):
        return DEFAULT
    return tuple(zip(ACTIONS, keys))


def key_name(vk: int) -> str:
    """화면에 쓰는 키 이름: 글자·숫자 그대로, 방향키 ↑↓←→, 스페이스 `Space`."""
    if vk in _ARROW_NAMES:
        return _ARROW_NAMES[vk]
    return "Space" if vk == SPACE else chr(vk)


def fill(template: str, bindings) -> str:
    """문구 틀의 자리표를 키 이름으로: {up}…{sub_heavy}, {dirs}(이동 넷이 기본이면 `방향키`, 아니면 `W A S D`처럼
    위·왼쪽·아래·오른쪽 이름을 빈칸으로)."""
    names = {action: key_name(vk) for action, vk in bindings}
    keys = dict(bindings)
    moves = dict(DEFAULT)
    if all(keys[action] == moves[action] for action in ("up", "down", "left", "right")):
        names["dirs"] = "방향키"
    else:
        names["dirs"] = " ".join(names[action] for action in ("up", "left", "down", "right"))
    return template.format(**names)
