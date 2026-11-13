"""「정부대전」 입력: 키 상태 → 방향(숫자판 표기), 입력 기록, 커맨드 판정.

방향은 바라보는 쪽 기준이다: 5 중립, 6 앞, 4 뒤, 2 아래, 8 위, 3 아래·앞, 1 아래·뒤, 9 위·앞, 7 위·뒤.
"""
from ministry_fighter import inputs
from ministry_fighter.inputs import History, InputFrame, KeyState


def feed(history: History, *steps) -> None:
    """steps: (방향, 틱 수) 또는 (방향, 틱 수, 단추) — 단추는 그 구간의 첫 틱에 누른 것으로 넣는다."""
    for step in steps:
        direction, ticks, button = (*step, None)[:3]
        for index in range(ticks):
            pressed = button if index == 0 else None
            history.push(InputFrame(direction, light_pressed=pressed == "light", heavy_pressed=pressed == "heavy",
                                    light=pressed == "light", heavy=pressed == "heavy"))


def run(*steps) -> History:
    history = History()
    feed(history, *steps)
    return history


# ── 키 상태 ──

def test_directions_are_relative_to_the_facing_side():
    keys = KeyState()
    keys.press("right")
    assert keys.frame(1).direction == 6
    assert keys.frame(-1).direction == 4
    keys.press("down")
    assert keys.frame(1).direction == 3
    assert keys.frame(-1).direction == 1
    keys.release("right")
    keys.release("down")
    keys.press("up")
    assert keys.frame(1).direction == 8
    keys.release("up")
    assert keys.frame(1).direction == 5


def test_opposite_keys_resolve_to_the_one_pressed_later():
    keys = KeyState()
    keys.press("left")
    keys.press("right")
    assert keys.frame(1).direction == 6
    keys.release("right")                      # 나중에 누른 키를 떼면 먼저 누른 쪽으로 돌아간다
    assert keys.frame(1).direction == 4
    keys.press("down")
    keys.press("up")
    assert keys.frame(1).direction == 7


def test_button_press_is_reported_once_and_held_after():
    keys = KeyState()
    keys.press("light")
    first, second = keys.frame(1), keys.frame(1)
    assert (first.light, first.light_pressed) == (True, True)
    assert (second.light, second.light_pressed) == (True, False)
    keys.press("light")                         # 자동 반복처럼 떼지 않고 또 눌러도 새 입력이 아니다
    assert not keys.frame(1).light_pressed


def test_a_tap_shorter_than_one_tick_still_counts():
    keys = KeyState()
    keys.press("heavy")
    keys.release("heavy")
    keys.press("down")
    keys.release("down")
    frame = keys.frame(1)
    assert frame.heavy_pressed and frame.direction == 2
    assert keys.frame(1) == InputFrame()


def test_clear_forgets_every_held_key():
    keys = KeyState()
    keys.press("right")
    keys.press("heavy")
    keys.clear()
    assert keys.frame(1) == InputFrame()


# ── 4분의 1 돌리기 ──

def test_quarter_circle_forward_with_button():
    assert run((2, 3), (3, 2), (6, 1, "light")).command("light") == "qcf"
    assert run((2, 3), (3, 2), (6, 1, "heavy")).command("heavy") == "qcf"
    assert run((2, 3), (3, 2), (6, 1, "heavy")).command("light") is None


def test_quarter_circle_back():
    assert run((2, 3), (1, 2), (4, 1, "light")).command("light") == "qcb"


def test_mirrored_keys_make_the_same_command_when_facing_left():
    keys, history = KeyState(), History()
    keys.press("down")
    history.push(keys.frame(-1))
    keys.press("left")
    history.push(keys.frame(-1))
    keys.release("down")
    keys.press("light")
    history.push(keys.frame(-1))
    assert history.command("light") == "qcf"


def test_diagonal_may_be_skipped_within_ten_ticks():
    assert run((2, 3), (5, 9), (6, 1, "light")).command("light") == "qcf"       # 아래를 뗀 뒤 10틱째에 앞
    assert run((2, 3), (5, 10), (6, 1, "light")).command("light") is None       # 11틱째는 늦다


def test_motion_may_end_on_the_diagonal_if_the_button_follows_quickly():
    assert run((2, 3), (3, 2, "light")).command("light") == "qcf"
    assert run((2, 3), (3, 2), (2, 5), (2, 1, "light")).command("light") == "qcf"   # 앞을 먼저 뗐다(2,3,2)
    assert run((2, 3), (3, 2), (2, 7), (2, 1, "light")).command("light") is None    # 대각선 시작 뒤 8틱까지


def test_holding_a_down_diagonal_while_crouching_is_not_a_command():
    """앉은 채 아래·앞(또는 앉아 막기의 아래·뒤)을 누르고 있다가 치는 단추는 앉아 치기여야 한다."""
    assert run((2, 30), (3, 15), (3, 1, "light")).command("light") is None
    assert run((2, 30), (1, 15), (1, 1, "light")).command("light") is None


def test_skipped_diagonal_needs_the_button_sooner():
    """앉았다 일어나 걸어 나가며 치는 단추가 산들바람이 되지 않게, 대각선을 건너뛰면 14틱 안에 단추가 와야 한다."""
    assert run((2, 3), (5, 2), (6, 11), (6, 1, "light")).command("light") == "qcf"       # 아래를 뗀 뒤 14틱
    assert run((2, 3), (5, 2), (6, 12), (6, 1, "light")).command("light") is None


def test_roll_from_crouch_block_counts_as_a_quarter_circle():
    """앉아 막기(아래·뒤)에서 앞으로 굴리면 1→3→6이 된다(뒤 키를 떼기 전에 앞 키를 누른다)."""
    assert run((1, 20), (3, 2), (6, 1, "light")).command("light") == "qcf"
    assert run((3, 20), (1, 2), (4, 1, "heavy")).command("heavy") == "qcb"
    assert run((1, 20), (3, 2, "light")).command("light") is None        # 옆까지 가지 않으면 앉은 채 방향만 바꾼 것


def test_reused_button_only_matches_a_full_roll():
    """이미 기본기에 쓴 단추를 다시 볼 때는 대각선을 지나 옆까지 간 굴리기만 받는다."""
    full = run((2, 1, "light"), (3, 1), (6, 1))
    full.consume("light")
    assert full.commands("light", reuse=True) == ("qcf",)
    skipped = run((2, 1, "light"), (5, 1), (6, 1))
    skipped.consume("light")
    assert skipped.commands("light", reuse=True) == ()
    diagonal = run((2, 1, "light"), (3, 2))
    diagonal.consume("light")
    assert diagonal.commands("light", reuse=True) == ()


def test_button_may_come_up_to_ten_ticks_after_the_last_direction():
    assert run((2, 3), (3, 2), (6, 1), (5, 9), (5, 1, "light")).command("light") == "qcf"
    assert run((2, 3), (3, 2), (6, 1), (5, 10), (5, 1, "light")).command("light") is None


def test_button_pressed_first_is_remembered_for_six_ticks():
    early = run((2, 1, "light"), (2, 2), (3, 2), (6, 1))
    assert early.command("light") == "qcf"                                      # 단추 5틱 뒤에 완성
    late = run((2, 1, "light"), (2, 3), (3, 3), (6, 1))
    assert late.command("light") is None                                        # 7틱 뒤면 잊었다


def test_walking_forward_long_after_crouching_is_not_a_command():
    assert run((2, 5), (6, 30), (6, 1, "light")).command("light") is None


def test_down_alone_or_reversed_order_is_not_a_command():
    assert run((2, 5), (2, 1, "light")).command("light") is None
    assert run((6, 3), (2, 2), (2, 1, "light")).command("light") is None


# ── 모았다 반대로 ──

def test_charge_down_then_up():
    assert run((2, 40), (8, 1, "heavy")).command("heavy") == "charge_up"
    assert run((2, 39), (8, 1, "heavy")).command("heavy") is None
    assert run((1, 20), (3, 20), (9, 1, "light")).command("light") == "charge_up"   # 아래 대각선으로 모아도 된다


def test_charge_is_lost_after_ten_neutral_ticks():
    assert run((2, 40), (5, 9), (8, 1, "light")).command("light") == "charge_up"
    assert run((2, 40), (5, 10), (8, 1, "light")).command("light") is None


# ── 필살기 ──

def test_double_quarter_circle_is_a_super_within_forty_ticks():
    quick = run((2, 2), (3, 2), (6, 2), (2, 2), (3, 2), (6, 1, "heavy"))
    assert quick.command("heavy") == "super"
    assert quick.commands("heavy") == ("super", "qcf")                          # 기력이 모자라면 다음 것을 쓴다
    slow = run((2, 2), (3, 2), (6, 2), (5, 34), (2, 2), (3, 2), (6, 1, "heavy"))
    assert slow.command("heavy") == "qcf"


# ── 쓰고 나면 ──

def test_consumed_button_does_not_fire_again():
    history = run((2, 3), (3, 2), (6, 1, "light"))
    history.consume("light")
    feed(history, (6, 1))
    assert history.command("light") is None
    assert not history.pressed("light")


def test_pressed_reports_a_buffered_button():
    history = run((5, 1, "heavy"), (5, 5))
    assert history.pressed("heavy")                    # 6틱 안
    feed(history, (5, 1))
    assert not history.pressed("heavy")


def test_limits_are_the_planned_values():
    assert (inputs.STEP_GAP, inputs.MOTION_SPAN, inputs.BUTTON_GAP, inputs.BUTTON_BUFFER) == (10, 24, 10, 6)
    assert (inputs.CHARGE_TICKS, inputs.CHARGE_RELEASE, inputs.SUPER_SPAN) == (40, 10, 40)
    assert (inputs.DIAGONAL_GAP, inputs.SKIP_SPAN) == (8, 14)


def test_inputs_module_does_not_use_qt():
    import ast
    from pathlib import Path
    tree = ast.parse(Path(inputs.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names
