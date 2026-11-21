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
            history.push(inputs.tap(direction, button) if button and index == 0 else inputs.hold(direction))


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
    keys.press("main_light")
    first, second = keys.frame(1), keys.frame(1)
    assert (first.held, first.pressed) == ({"main_light"}, {"main_light"})
    assert (second.held, second.pressed) == ({"main_light"}, frozenset())
    keys.press("main_light")                         # 자동 반복처럼 떼지 않고 또 눌러도 새 입력이 아니다
    assert not keys.frame(1).pressed


def test_a_tap_shorter_than_one_tick_still_counts():
    keys = KeyState()
    keys.press("main_heavy")
    keys.release("main_heavy")
    keys.press("down")
    keys.release("down")
    frame = keys.frame(1)
    assert frame.pressed == {"main_heavy"} and frame.direction == 2
    assert keys.frame(1) == InputFrame()


def test_each_of_the_four_buttons_is_pressed_once_and_held_while_down():
    for button in inputs.BUTTONS:
        keys = KeyState()
        keys.press(button)
        first, second = keys.frame(1), keys.frame(1)
        assert (first.held, first.pressed) == ({button}, {button})
        assert (second.held, second.pressed) == ({button}, frozenset())
        keys.release(button)
        assert keys.frame(1) == InputFrame()


def test_buttons_come_in_two_rows_of_light_and_heavy():
    assert inputs.BUTTONS == ("main_light", "main_heavy", "sub_light", "sub_heavy")
    assert inputs.KEYS == ("up", "down", "left", "right") + inputs.BUTTONS
    assert inputs.STRENGTH == {"main_light": "light", "main_heavy": "heavy", "sub_light": "light", "sub_heavy": "heavy"}
    assert inputs.PARTNER == {"main_light": "main_heavy", "main_heavy": "main_light",
                              "sub_light": "sub_heavy", "sub_heavy": "sub_light"}


def test_tap_and_hold_build_frames():
    assert inputs.tap(6, "sub_light") == InputFrame(6, frozenset({"sub_light"}), frozenset({"sub_light"}))
    assert inputs.hold(2, "main_heavy") == InputFrame(2, frozenset({"main_heavy"}), frozenset())
    assert inputs.hold() == InputFrame()


def test_clear_forgets_every_held_key():
    keys = KeyState()
    keys.press("right")
    keys.press("main_heavy")
    keys.clear()
    assert keys.frame(1) == InputFrame()


# ── 4분의 1 돌리기 ──

def test_quarter_circle_forward_with_button():
    assert run((2, 3), (3, 2), (6, 1, "main_light")).command("main_light") == "qcf"
    assert run((2, 3), (3, 2), (6, 1, "main_heavy")).command("main_heavy") == "qcf"
    assert run((2, 3), (3, 2), (6, 1, "main_heavy")).command("main_light") is None


def test_quarter_circle_back():
    assert run((2, 3), (1, 2), (4, 1, "main_light")).command("main_light") == "qcb"


def test_mirrored_keys_make_the_same_command_when_facing_left():
    keys, history = KeyState(), History()
    keys.press("down")
    history.push(keys.frame(-1))
    keys.press("left")
    history.push(keys.frame(-1))
    keys.release("down")
    keys.press("main_light")
    history.push(keys.frame(-1))
    assert history.command("main_light") == "qcf"


def test_diagonal_may_be_skipped_within_ten_ticks():
    assert run((2, 3), (5, 9), (6, 1, "main_light")).command("main_light") == "qcf"       # 아래를 뗀 뒤 10틱째에 앞
    assert run((2, 3), (5, 10), (6, 1, "main_light")).command("main_light") is None       # 11틱째는 늦다


def test_motion_may_end_on_the_diagonal_if_the_button_follows_quickly():
    assert run((2, 3), (3, 2, "main_light")).command("main_light") == "qcf"
    assert run((2, 3), (3, 2), (2, 5), (2, 1, "main_light")).command("main_light") == "qcf"   # 앞을 먼저 뗐다(2,3,2)
    assert run((2, 3), (3, 2), (2, 7), (2, 1, "main_light")).command("main_light") is None    # 대각선 시작 뒤 8틱까지


def test_holding_a_down_diagonal_while_crouching_is_not_a_command():
    """앉은 채 아래·앞(또는 앉아 막기의 아래·뒤)을 누르고 있다가 치는 단추는 앉아 치기여야 한다."""
    assert run((2, 30), (3, 15), (3, 1, "main_light")).command("main_light") is None
    assert run((2, 30), (1, 15), (1, 1, "main_light")).command("main_light") is None


def test_skipped_diagonal_needs_the_button_sooner():
    """앉았다 일어나 걸어 나가며 치는 단추가 ↓↘→ 특수기가 되지 않게, 대각선을 건너뛰면 14틱 안에 단추가 와야 한다."""
    assert run((2, 3), (5, 2), (6, 11), (6, 1, "main_light")).command("main_light") == "qcf"       # 아래를 뗀 뒤 14틱
    assert run((2, 3), (5, 2), (6, 12), (6, 1, "main_light")).command("main_light") is None


def test_roll_from_crouch_block_counts_as_a_quarter_circle():
    """앉아 막기(아래·뒤)에서 앞으로 굴리면 1→3→6이 된다(뒤 키를 떼기 전에 앞 키를 누른다)."""
    assert run((1, 20), (3, 2), (6, 1, "main_light")).command("main_light") == "qcf"
    assert run((3, 20), (1, 2), (4, 1, "main_heavy")).command("main_heavy") == "qcb"
    assert run((1, 20), (3, 2, "main_light")).command("main_light") is None        # 옆까지 가지 않으면 앉은 채 방향만 바꾼 것


def test_reused_button_only_matches_a_full_roll():
    """이미 기본기에 쓴 단추를 다시 볼 때는 대각선을 지나 옆까지 간 굴리기만 받는다."""
    full = run((2, 1, "main_light"), (3, 1), (6, 1))
    full.consume("main_light")
    assert full.commands("main_light", reuse=True) == ("qcf",)
    skipped = run((2, 1, "main_light"), (5, 1), (6, 1))
    skipped.consume("main_light")
    assert skipped.commands("main_light", reuse=True) == ()
    diagonal = run((2, 1, "main_light"), (3, 2))
    diagonal.consume("main_light")
    assert diagonal.commands("main_light", reuse=True) == ()


def test_button_may_come_up_to_ten_ticks_after_the_last_direction():
    assert run((2, 3), (3, 2), (6, 1), (5, 9), (5, 1, "main_light")).command("main_light") == "qcf"
    assert run((2, 3), (3, 2), (6, 1), (5, 10), (5, 1, "main_light")).command("main_light") is None


def test_button_pressed_first_is_remembered_for_six_ticks():
    early = run((2, 1, "main_light"), (2, 2), (3, 2), (6, 1))
    assert early.command("main_light") == "qcf"                                      # 단추 5틱 뒤에 완성
    late = run((2, 1, "main_light"), (2, 3), (3, 3), (6, 1))
    assert late.command("main_light") is None                                        # 7틱 뒤면 잊었다


def test_walking_forward_long_after_crouching_is_not_a_command():
    assert run((2, 5), (6, 30), (6, 1, "main_light")).command("main_light") is None


def test_down_alone_or_reversed_order_is_not_a_command():
    assert run((2, 5), (2, 1, "main_light")).command("main_light") is None
    assert run((6, 3), (2, 2), (2, 1, "main_light")).command("main_light") is None


# ── 모으기는 없다(콤보 설계 11절, 2026-11-20 사용자 "잘 발동이 안 돼"): 솟구치는 기술(charge_up)은 →↓→ 묶음이다 ──

def test_holding_down_then_up_is_no_longer_a_command():
    assert run((2, 40), (8, 1, "main_heavy")).commands("main_heavy") == ()
    assert run((1, 20), (3, 20), (9, 1, "main_light")).commands("main_light") == ()
    assert not hasattr(inputs, "CHARGE_TICKS")


def test_forward_down_forward_is_the_rising_family():
    """→↓→: 올려치기(강 판뿐)와 솟구치는 기술(charge_up, 이름은 옛 입력에서 왔다)을 차례로 낸다.
    →를 쥔 채 ↓ 톡(→↘→)은 받지 않는다(사용자 2026-11-21 "빼기"): 서서 누른 단추다."""
    assert run((6, 4), (2, 3), (6, 2, "main_light")).commands("main_light") == ("launch", "charge_up", "qcf")
    assert run((6, 5), (3, 3), (6, 2, "main_light")).commands("main_light") == ()


def test_a_long_crouch_then_forward_down_forward_is_the_rising_family():
    """앉아서 기다리다(↓를 LAUNCH_TAP 틱 넘게 쥐다가) 넣은 → ↓ → 는 받는다(대공). 짧게 스친 ↓ 뒤는 초필살기 커맨드라 아니다."""
    crouch = inputs.LAUNCH_TAP + 1
    # 잠깐 앉은 ↓ 뒤라 ↓ → ↓ → 초필살기 커맨드로도 읽힌다(기력이 가득이면 초필살기가 먼저, 아니면 솟구치는 기술)
    assert run((2, crouch), (6, 2), (2, 2), (6, 2, "main_light")).commands("main_light") == (
        "super", "launch", "charge_up", "qcf")
    assert run((1, 40), (6, 2), (2, 2), (6, 2, "main_light")).commands("main_light")[:2] == ("launch", "charge_up")
    assert "charge_up" not in run((2, inputs.LAUNCH_TAP), (6, 2), (2, 2), (6, 2, "main_light")).commands("main_light")


def test_sitting_then_forward_down_forward_is_never_the_super():
    """사용자 2026-11-21 "솟구치는 기술로": SIT_TICKS 틱 넘게 앉아 있다가(↓·↙) 넣은 → ↓ → 는 기력이 가득이어도 초필살기가
    아니다. 키가 겹쳐 ↘가 스쳐도 같다. 그보다 짧게 쥔 ↓ 는 천천히 넣은 ↓→↓→ 일 수 있어 초필살기로 둔다."""
    sit = inputs.SIT_TICKS + 1
    assert sit > inputs.LAUNCH_TAP + 1
    L = "main_light"
    assert run((2, sit), (6, 2), (2, 2), (6, 2, L)).commands(L) == ("launch", "charge_up", "qcf")
    assert run((2, sit), (3, 1), (6, 2), (3, 1), (2, 2), (3, 1), (6, 2, L)).commands(L) == ("launch", "charge_up", "qcf")
    assert run((2, sit), (3, 1), (6, 1), (2, 2), (3, 1), (6, 2, L)).commands(L) == ("launch", "charge_up", "qcf")
    assert run((1, 40), (3, 1), (6, 2), (2, 2), (6, 2, L)).commands(L)[:2] == ("launch", "charge_up")
    assert "super" not in run((1, 40), (3, 1), (6, 2), (2, 2), (6, 2, L)).commands(L)
    # 경계: SIT_TICKS 틱까지는 초필살기가 먼저다
    assert run((2, inputs.SIT_TICKS), (6, 2), (2, 2), (6, 2, L)).commands(L)[0] == "super"
    # 서서(또는 잠깐 ↓ 를 스치고) 넣은 ↓↘→ ↓↘→ 는 그대로 초필살기다
    assert run((5, 5), (2, 3), (3, 3), (6, 3), (2, 3), (3, 3), (6, 2, L)).commands(L)[0] == "super"
    # 오래 앉았다가 넣은 ↓↘→ 하나는 그대로 ↓↘→ 기술이다
    assert run((2, 40), (3, 2), (6, 2, L)).commands(L) == ("qcf",)


# ── 두 번 누르기(달리기·뒤로 빠지기) ──

def test_double_tap_forward_is_reported_on_the_tick_of_the_second_press():
    history = run((6, 3), (5, 4))
    assert history.dash() is None
    feed(history, (6, 1))
    assert history.dash() == "forward"
    feed(history, (6, 1))
    assert history.dash() is None                       # 그 틱에만


def test_double_tap_back():
    assert run((4, 3), (5, 4), (4, 1)).dash() == "back"


def test_double_tap_allows_twelve_neutral_ticks_between_the_presses():
    assert run((6, 3), (5, 12), (6, 1)).dash() == "forward"
    assert run((6, 3), (5, 13), (6, 1)).dash() is None


def test_first_press_of_a_double_tap_may_last_fifteen_ticks():
    assert run((5, 2), (6, 15), (5, 3), (6, 1)).dash() == "forward"
    assert run((5, 2), (6, 16), (5, 3), (6, 1)).dash() is None       # 걷다가 다시 걷는 것은 달리기가 아니다
    assert run((5, 2), (4, 40), (5, 3), (4, 1)).dash() is None       # 오래 막다가 다시 막는 것도 아니다


def test_double_tap_needs_a_plain_side_and_a_neutral_gap():
    assert run((6, 3), (3, 2), (6, 1)).dash() is None                # 사이가 중립이 아니다
    assert run((6, 3), (5, 3), (9, 1)).dash() is None                # 대각선은 세지 않는다
    assert run((6, 3), (5, 3), (4, 1)).dash() is None                # 다른 쪽
    assert run((6, 1)).dash() is None
    assert (inputs.DASH_TAP, inputs.DASH_GAP) == (15, 12)


def test_first_press_counts_the_diagonals_held_with_the_same_key():
    """앉아 막기(↙)를 오래 하다 ←만 남기고 다시 누른 것은 두 번 누르기가 아니다(같은 ← 키를 계속 누르고 있었다)."""
    assert run((1, 30), (4, 2), (5, 3), (4, 1)).dash() is None
    assert run((3, 30), (6, 2), (5, 3), (6, 1)).dash() is None
    assert run((7, 20), (4, 2), (5, 3), (4, 1)).dash() is None
    assert run((1, 5), (4, 2), (5, 3), (4, 1)).dash() == "back"       # 짧게 눌렀으면 대각선이 섞여도 된다


def test_double_tap_with_mirrored_keys_when_facing_left():
    keys, history = KeyState(), History()
    for action in ("press", "release", "press"):
        getattr(keys, action)("left")
        history.push(keys.frame(-1))
    assert history.dash() == "forward"


# ── 같은 줄의 두 단추 함께(강화판) ──

def test_together_sees_the_partner_button_within_three_ticks_either_way():
    assert run((5, 1, "main_light"), (5, 2), (5, 1, "main_heavy")).together("main_heavy")      # 짝이 3틱 먼저
    assert run((5, 1, "main_light"), (5, 2), (5, 1, "main_heavy")).together("main_light")      # 짝이 3틱 뒤
    assert not run((5, 1, "main_light"), (5, 3), (5, 1, "main_heavy")).together("main_heavy")  # 4틱은 따로 누른 것
    both = History()
    both.push(inputs.tap(5, "sub_light", "sub_heavy"))
    assert both.together("sub_light") and both.together("sub_heavy")
    assert inputs.EX_GAP == 3


def test_together_ignores_the_other_row_and_counts_used_presses():
    assert not run((5, 1, "main_light"), (5, 1, "sub_heavy")).together("sub_heavy")
    used = run((5, 1, "main_light"))
    used.consume("main_light")
    feed(used, (5, 1, "main_heavy"))
    assert used.together("main_light") and used.together("main_heavy")
    assert not History().together("main_light")


# ── 필살기 ──

def test_double_quarter_circle_is_a_super_within_forty_ticks():
    quick = run((2, 2), (3, 2), (6, 2), (2, 2), (3, 2), (6, 1, "main_heavy"))
    assert quick.command("main_heavy") == "super"
    assert quick.commands("main_heavy") == ("super", "qcf")                          # 기력이 모자라면 다음 것을 쓴다
    slow = run((2, 2), (3, 2), (6, 2), (5, 34), (2, 2), (3, 2), (6, 1, "main_heavy"))
    assert slow.command("main_heavy") == "qcf"


# ── 쓰고 나면 ──

def test_consumed_button_does_not_fire_again():
    history = run((2, 3), (3, 2), (6, 1, "main_light"))
    history.consume("main_light")
    feed(history, (6, 1))
    assert history.command("main_light") is None
    assert not history.pressed("main_light")


def test_pressed_reports_a_buffered_button():
    history = run((5, 1, "main_heavy"), (5, 5))
    assert history.pressed("main_heavy")                    # 6틱 안
    feed(history, (5, 1))
    assert not history.pressed("main_heavy")


def test_limits_are_the_planned_values():
    assert (inputs.STEP_GAP, inputs.MOTION_SPAN, inputs.BUTTON_GAP, inputs.BUTTON_BUFFER) == (10, 24, 10, 6)
    assert inputs.SUPER_SPAN == 40
    assert (inputs.LAUNCH_SPAN, inputs.LAUNCH_TAP, inputs.LAUNCH_GAP) == (20, 10, 6)      # →↓→ 묶음(모으기는 없앴다)
    assert (inputs.DIAGONAL_GAP, inputs.SKIP_SPAN) == (8, 14)


def test_inputs_module_does_not_use_qt():
    import ast
    from pathlib import Path
    tree = ast.parse(Path(inputs.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names


def test_a_history_copy_reads_the_same_and_stays_apart():
    """History.copy(): 같은 커맨드를 읽고, 사본에 넣은 장·쓴 누름은 원본에 닿지 않는다(컴퓨터가 누르기 전에 미리 읽는다,
    5단계 ① 과제 5: 깊은 복사가 짝 승률 표를 93→180초로 늘렸다)."""
    from ministry_fighter.inputs import History, hold, tap
    original = History()
    for frame in [hold(2), hold(3)]:
        original.push(frame)
    copied = original.copy()
    copied.push(tap(6, "main_light"))
    original.push(tap(6, "main_light"))
    assert copied.commands("main_light") == original.commands("main_light") == ("qcf",)
    copied.consume("main_light")
    assert original.pressed("main_light") and not copied.pressed("main_light")
    copied.push(hold(5))
    assert len(copied._frames) == len(original._frames) + 1



# ── 바로 기술(휴대폰 체험판 [기술]·[초필살], 2026-11-18 빠르기·휴대폰 단추 설계) ──
def test_a_shortcut_press_counts_as_that_command_without_motion_or_charge():
    history = run((5, 10))
    history.push(InputFrame(5, frozenset({"main_heavy"}), frozenset({"main_heavy"}), "charge_up"))
    assert history.commands("main_heavy") == ("charge_up",)          # 커맨드를 넣지 않아도 솟구치는 기술
    assert run((5, 10, "main_heavy")).commands("main_heavy") == ()     # 그냥 누름은 커맨드가 아니다


def test_a_shortcut_goes_before_a_motion_and_is_not_repeated():
    history = run((2, 3), (3, 2), (6, 1))
    history.push(InputFrame(6, frozenset({"main_heavy"}), frozenset({"main_heavy"}), "qcf"))
    assert history.commands("main_heavy") == ("qcf",)                  # 돌린 커맨드와 같으면 한 번만


def test_key_state_sends_a_shortcut_on_the_next_frame_only():
    keys = KeyState()
    keys.press("left")
    assert (keys.direction(1), keys.direction(-1)) == (4, 6)          # 장을 내지 않고 방향만 본다
    keys.shortcut("qcb", "main_heavy")
    first = keys.frame(1)
    assert (first.direction, first.shortcut, "main_heavy" in first.pressed) == (4, "qcb", True)
    second = keys.frame(1)
    assert second.shortcut is None and "main_heavy" not in second.pressed | second.held   # 누르고 있지 않는다
    keys.shortcut("qcf", "main_heavy")
    keys.clear()
    assert keys.frame(1).shortcut is None


# ── →↘→(→를 쥔 채 ↓ 톡)는 커맨드가 아니다(사용자 2026-11-21 "빼기". 콤보 설계 4.2절의 처음 올려치기 입력) ──
H = "main_heavy"


def test_holding_forward_and_tapping_down_is_not_a_command():
    """→↘→ 꼴은 걷다가·서서 누른 단추다. 휴대폰 레버가 ↘/→ 경계에서 떨린 것, 다 넣은 뒤 떼고 누른 것도 같다."""
    assert run((6, 5), (3, 3), (6, 2, H)).commands(H) == ()
    assert run((6, 60), (3, 2), (6, 1, H)).commands(H) == ()
    assert run((6, 5), (3, 2), (6, 2), (3, 2), (6, 2, H)).commands(H) == ()
    assert run((6, 5), (3, 2), (6, 2), (5, 3), (5, 1, H)).commands(H) == ()
    assert "launch" not in run((6, 5), (6, 1, H), (3, 2), (6, 2)).commands(H, reuse=True)


def test_plain_quarter_circle_is_still_qcf():
    assert run((2, 3), (3, 3), (6, 2, H)).commands(H) == ("qcf",)


def test_walking_quarter_circle_is_still_qcf():
    """걷다가(→를 LAUNCH_TAP 틱 넘게 쥐다가) 넣은 ↓↘→는 전과 같다. →를 톡 친 뒤의 ↓ →는 올려치기(→↓→)다."""
    walk = inputs.LAUNCH_TAP + 1
    assert run((6, walk), (2, 3), (3, 3), (6, 2, H)).commands(H) == ("qcf",)
    assert run((6, walk), (5, 1), (2, 3), (6, 2, H)).commands(H) == ("qcf",)
    assert run((6, 60), (2, 3), (3, 3), (6, 2, H)).commands(H) == ("qcf",)


def test_lever_swing_through_down_is_not_launch():
    """걷다가 레버를 →에서 ↓로 돌려 넣은 ↓↘→는 올려치기가 아니다(→를 톡 친 것이면 →↓→ 올려치기다)."""
    assert run((6, inputs.LAUNCH_TAP + 1), (3, 2), (2, 3), (3, 2), (6, 2, H)).commands(H) == ("qcf",)


def test_ending_on_the_diagonal_is_not_launch():
    assert run((6, 5), (3, 2, H)).commands(H) == ()


def test_quarter_circle_with_a_wobble_at_the_end_is_still_qcf():
    """검토 지적(2026-11-20): ↓↘→ 끝에서 ↘를 한 번 더 스쳐도 올려치기로 바뀌지 않는다."""
    assert run((2, 3), (3, 2), (6, 2), (3, 1), (6, 1, H)).commands(H) == ("qcf",)
    assert run((1, 3), (2, 2), (3, 2), (6, 2), (3, 1), (6, 1, H)).commands(H) == ("qcf",)
    assert run((2, 3), (3, 3), (6, 4), (3, 3), (6, 1, H)).commands(H) == ("qcf",)


def test_from_a_crouch_down_forward_then_a_dip_is_qcf():
    """앉았다가 넣은 ↓ → ↘ → 는 ↓↘→ 기술이다(→↘→ 를 빼기 전에는 올려치기였다)."""
    assert run((2, 5), (6, 2), (3, 2), (6, 2, H)).commands(H) == ("qcf",)


def test_button_pressed_on_the_diagonal_never_becomes_launch():
    """검토 지적(2026-11-20): 걷다가 ↘ + 강(앉아 강)을 누른 뒤 →로 돌아와도 올려치기로 다시 읽지 않는다."""
    for held in (1, 3, 5):
        history = run((6, 8), (3, held, H), (6, 2))
        assert "launch" not in history.commands(H, reuse=True), held


def test_lenient_reread_accepts_a_roll_that_ends_on_the_diagonal():
    """사슬로 나간 기본기의 다시 읽기(lenient): 단추를 먼저 누르고 ↘에서 끝낸 ↓↘도 받는다(이어 넣기 창의 옛 판정)."""
    history = run((5, 3), (2, 1, H), (3, 2))
    assert history.commands(H, reuse=True) == ()
    assert history.commands(H, reuse=True, lenient=True) == ("qcf",)


def test_back_side_motion_is_not_launch():
    assert "launch" not in run((4, 5), (1, 3), (4, 2, H)).commands(H)


# ── 올려치기 →↓→(사용자 2026-11-20 "대각선이 어렵다"): → 톡, ↓, → + 강 ──

def test_forward_down_forward_is_launch():
    assert run((6, 4), (2, 3), (6, 2, H)).commands(H) == ("launch", "charge_up", "qcf")       # ↓→는 넉넉한 ↓↘→이기도 하다: 올려치기가 먼저


def test_separate_key_taps_with_short_gaps_are_launch():
    assert run((6, 4), (5, 3), (2, 3), (5, 3), (6, 2, H)).commands(H)[0] == "launch"
    assert run((6, 4), (5, inputs.LAUNCH_GAP), (2, 3), (5, inputs.LAUNCH_GAP), (6, 2, H)).commands(H)[0] == "launch"


def test_keys_overlapping_through_the_diagonal_are_launch():
    """키보드에서 →와 ↓가 겹쳐 눌리면 ↘가 스친다: → ↘ ↓ ↘ →."""
    assert run((6, 4), (3, 1), (2, 3), (3, 1), (6, 2, H)).commands(H)[0] == "launch"
    assert run((6, 4), (3, 2), (2, 3), (6, 2, H)).commands(H)[0] == "launch"


def test_first_forward_of_the_taps_must_be_short():
    """걷다가(길게 →) 넣은 ↓ →, ↓ ↘ →는 전과 같은 ↓↘→ 기술이다. →↓→의 첫 →는 톡 친 것이어야 한다."""
    assert run((6, inputs.LAUNCH_TAP), (2, 3), (6, 2, H)).commands(H)[0] == "launch"
    assert run((6, inputs.LAUNCH_TAP + 1), (2, 3), (6, 2, H)).commands(H) == ("qcf",)
    assert run((6, 40), (5, 2), (2, 3), (3, 2), (6, 2, H)).commands(H) == ("qcf",)
    assert run((6, 40), (3, 1), (2, 3), (3, 1), (6, 2, H)).commands(H) == ("qcf",)


def test_double_quarter_circle_is_never_launch():
    """↓↘→ ↓↘→(초필살기 커맨드): 가운데 →가 첫 굴리기의 끝이라 올려치기로 읽지 않는다(기력이 없으면 전처럼 ↓↘→ 기술)."""
    assert run((2, 3), (3, 3), (6, 3), (2, 3), (3, 3), (6, 2, H)).commands(H) == ("super", "qcf")
    assert run((2, 3), (6, 3), (2, 3), (6, 2, H)).commands(H) == ("super", "qcf")


def test_a_motion_that_already_fired_is_not_the_first_half_of_the_super():
    """2026-11-21: 단추를 눌러 기술을 낸 돌리기(그 → 에서 단추를 눌렀다)는 초필살기의 앞 절반이 아니다. 올려치기 →↓→ + 강
    끝의 ↓→ 뒤에 넣은 ↓↘→ 기술이 기력 가득일 때 초필살기로 바뀌지 않는다(→↘→ 를 빼며 드러났다). ↓↘→ 기술 두 번도 같다."""
    assert run((6, 2), (2, 2), (6, 2, H), (5, 10), (2, 2), (3, 2), (6, 1, H)).commands(H) == ("qcf",)
    assert run((2, 3), (3, 3), (6, 3, H), (2, 3), (3, 3), (6, 2, H)).commands(H) == ("qcf",)
    # 단추 없이 넣은 돌리기는 그대로 앞 절반이다
    assert run((6, 2), (2, 2), (6, 2), (5, 10), (2, 2), (3, 2), (6, 1, H)).commands(H)[0] == "super"


def test_presses_that_do_not_spoil_the_first_half_of_the_super():
    """앞 절반을 막는 누름은 앞 돌리기의 → 부터 둘째 ↓ 앞까지다(검토 2026-11-21). 앞 돌리기의 ↓ 에서 누른 앉아 약, 둘째 ↓ 에서
    누른 약, 앞 돌리기의 → 에서 먼저 누른 이 단추(다시 읽기)는 막지 않는다."""
    assert run((2, 1, L), (3, 1), (6, 1), (2, 1), (3, 1), (6, 1, H)).commands(H)[0] == "super"
    assert run((2, 1), (3, 1), (6, 1), (2, 1, L), (3, 1), (6, 1, H)).commands(H)[0] == "super"
    assert run((2, 1), (3, 1), (6, 1, H), (2, 1), (3, 1), (6, 1)).commands(H)[0] == "super"


def test_rising_family_wins_when_the_super_reading_is_only_a_sit_or_a_wobble():
    """검토 2026-11-21: →↓→ 로도 읽히는 ↓→↓→ 는 초필살기가 찾은 앞 돌리기를 직접 본다.
    · ↙ 로 앉아 있다가 ← 를 거쳐(↓ 를 먼저 뗐다) → 를 누르고 키가 겹쳐 ↘ 가 낀 꼴도 앉아 있던 것이다(중요 1).
    · 서서 넣은 →↓→ 의 아래 구간에서 레버가 ↓/↘ 사이를 떨린 꼴(→ ↓ ↘ ↓ →)은 앞 돌리기가 →↓→ 안에 있다(사소 6, 전부터)."""
    sat = run((1, 30), (4, 1), (6, 2), (3, 1), (2, 2), (3, 1), (6, 1, L)).commands(L)
    assert sat[:2] == ("launch", "charge_up") and "super" not in sat
    sat = run((1, 30), (6, 2), (3, 1), (2, 2), (6, 1, L)).commands(L)
    assert sat[:2] == ("launch", "charge_up") and "super" not in sat
    wobble = run((6, 2), (2, 2), (3, 1), (2, 1), (6, 1, H)).commands(H)
    assert wobble[:2] == ("launch", "charge_up") and "super" not in wobble
    # 잠깐(SIT_TICKS 틱 안) 쥔 ↙ 뒤의 같은 꼴은 초필살기가 먼저다
    assert run((1, 3), (4, 1), (6, 2), (3, 1), (2, 2), (3, 1), (6, 1, L)).commands(L)[0] == "super"


def test_forward_down_forward_right_after_a_crouch_is_not_launch():
    assert "launch" not in run((2, 10), (6, 3), (2, 3), (6, 2, H)).commands(H)
    assert "launch" not in run((2, 10), (5, 3), (6, 3), (2, 3), (6, 2, H)).commands(H)


def test_slow_or_broken_taps_are_not_launch():
    assert "launch" not in run((6, 4), (2, inputs.LAUNCH_SPAN + 1), (6, 2, H)).commands(H)
    assert "launch" not in run((6, 4), (5, inputs.LAUNCH_GAP + 1), (2, 3), (6, 2, H)).commands(H)
    assert "launch" not in run((6, 4), (2, 3), (5, inputs.LAUNCH_GAP + 1), (6, 2, H)).commands(H)
    assert "launch" not in run((6, 4), (2, 3), (4, 1), (6, 2, H)).commands(H)        # 사이에 뒤가 끼었다
    assert "launch" not in run((4, 4), (2, 3), (4, 2, H)).commands(H)                # 뒤쪽은 아니다
    # 마지막 → 뒤 BUTTON_GAP 틱까지는 단추가 늦어도 되고, 그보다 늦으면 아니다(검토 2026-11-21)
    assert run((6, 2), (2, 2), (6, 1), (5, inputs.BUTTON_GAP - 1), (5, 1, H)).commands(H)[0] == "launch"
    assert "launch" not in run((6, 2), (2, 2), (6, 1), (5, inputs.BUTTON_GAP), (5, 1, H)).commands(H)


def test_button_on_the_down_of_the_taps_is_a_crouch_normal():
    assert run((6, 4), (2, 3, H)).commands(H) == ()
    assert "launch" not in run((6, 4), (2, 3, H), (6, 2)).commands(H, reuse=True)


# ── 두 번째 검토(2026-11-21): →↓→ 묶음이 기존 ↓↘→ 입력을 바꾸지 않는다 ──
L = "main_light"


def test_repeating_a_quarter_circle_from_a_long_crouch_stays_a_quarter_circle():
    """오래 앉았다 넣은 ↓↘→ + 단추를 되풀이해도 둘째가 솟구치는 기술이 되지 않는다. 첫 기술을 끝낸 →(단추를 누른 →)는
    '톡 친 첫 →'가 아니다(검토 I1: 통일부·외교부·복지부·해수부처럼 ↓↘→ 기술이 짧은 캐릭터에서 둘째가 바뀌었다)."""
    twice = run((2, 12), (3, 1), (6, 1, L), (2, 15), (3, 1), (6, 1, L))
    assert "charge_up" not in twice.commands(L) and "qcf" in twice.commands(L)
    held = run((2, 12), (3, 1), (6, 3, L), (2, 15), (6, 1, L))
    assert "charge_up" not in held.commands(L) and "qcf" in held.commands(L)
    # 단추 없이 오래 앉았다 넣은 → ↓ → 는 그대로 받는다(대공)
    assert "charge_up" in run((2, 12), (6, 2), (2, 2), (6, 1, L)).commands(L)


def test_quarter_circle_right_after_a_dash_is_still_a_quarter_circle():
    """→ 톡, → 톡(달리기)에 이은 ↓↘→ 는 전과 같은 ↓↘→ 다: 달리기를 일으킨 → 는 →↓→ 의 첫 → 가 아니다(검토 I4)."""
    assert run((6, 3), (5, 2), (6, 3), (2, 2), (3, 1), (6, 1, L)).commands(L) == ("qcf",)
    assert run((6, 3), (5, 2), (6, 3), (5, 4), (2, 2), (3, 1), (6, 1, L)).commands(L) == ("qcf",)
    assert run((6, 3), (5, 2), (6, 3), (2, 3), (6, 1, L)).commands(L) == ("qcf",)
    # 길게 걷다가 떼고 다시 톡 친 →(달리기가 아니다)는 그대로 →↓→ 다
    assert run((6, inputs.DASH_TAP + 1), (5, 1), (6, 3), (2, 2), (6, 1, L)).commands(L)[:2] == ("launch", "charge_up")
    # 달리다가(둘째 → 를 길게 쥐다가) 넣은 ↓ → 도 전과 같다
    assert run((6, 3), (5, 2), (6, 30), (2, 3), (6, 1, L)).commands(L) == ("qcf",)


def test_a_button_pressed_before_the_motion_must_be_on_forward():
    """단추를 먼저 누른 다시 읽기는 → 위에서 누른 것만 받는다(설계 4.2절). 중립에서 누른 강이 올려치기로 바뀌지 않는다."""
    assert "launch" not in run((5, 3), (5, 1, H), (6, 1), (2, 2), (6, 1)).commands(H, reuse=True)
    assert "launch" not in run((5, 3), (5, 1, H), (6, 2), (3, 2), (6, 1)).commands(H, reuse=True)
    assert "launch" in run((5, 3), (6, 1, H), (2, 2), (6, 1)).commands(H, reuse=True)
    assert "launch" in run((6, 4), (2, 2), (6, 2), (5, 3), (5, 1, H)).commands(H)      # 다 넣은 뒤 떼고 누른 것은 그대로
