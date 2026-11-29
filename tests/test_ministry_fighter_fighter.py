"""「정부대전」 캐릭터 한 명의 상태 기계(이동·점프·공격·맞기·넘어지기). 실제 기후부 자료로 본다."""
import ast
from dataclasses import replace
from pathlib import Path

import pytest

from ministry_fighter import content, fighter as fighter_module
from ministry_fighter.fighter import Fighter
from ministry_fighter import inputs
from ministry_fighter.inputs import InputFrame
from ministry_fighter.view_math import SUB

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
FULL = content.load_edition(DATA).characters["climate"].stats.health    # 가득 찬 체력
SPECIAL = fighter_module.SPECIAL_METER * 100 // FULL                     # 특수기 한 번에 차는 기력(최대 체력 비율)
START = 100 * SUB


@pytest.fixture(scope="module")
def climate():
    return content.load_edition(DATA).characters["climate"]


@pytest.fixture
def me(climate):
    return Fighter(climate, START, 1)


def hold(direction=5) -> InputFrame:
    return inputs.hold(direction)


def tap(direction=5, button="main_light") -> InputFrame:
    return inputs.tap(direction, button)


def run(who: Fighter, frame: InputFrame, ticks: int = 1, **options) -> None:
    for _ in range(ticks):
        who.step(frame, **options)


def motion(who: Fighter, *directions, button=None, **options) -> None:
    """방향을 한 틱씩 넣고 마지막 방향에서 단추를 누른다."""
    for index, direction in enumerate(directions):
        last = index == len(directions) - 1
        who.step(tap(direction, button) if last and button else hold(direction), **options)


# ── 이동 ──

def test_walks_forward_twenty_and_back_sixteen_per_tick(me):
    run(me, hold(6), 5)
    assert (me.state, me.x) == ("walk_f", START + 5 * 20)
    run(me, hold(4), 5)
    assert (me.state, me.x) == ("walk_b", START + 5 * 20 - 5 * 16)
    run(me, hold(5))
    assert me.state == "idle"


def test_facing_left_walks_the_other_way(climate):
    left = Fighter(climate, START, -1)
    run(left, hold(6), 2)
    assert left.x == START - 40


def test_jump_takes_four_ticks_to_leave_and_thirty_eight_to_land(me):
    run(me, hold(8), 4)
    assert (me.state, me.y) == ("prejump", 0)
    run(me, hold(5))
    assert me.state == "air" and me.y > 0
    heights = [me.y]
    for _ in range(37):
        run(me, hold(5))
        heights.append(me.y)
    assert max(heights) == 34 * SUB                       # 꼭대기 34 도트
    assert (me.state, me.y) == ("land", 0)
    assert me.x == START                                  # 제자리 점프
    run(me, hold(5), 3)
    assert me.state == "idle"


def test_forward_jump_travels_and_keeps_direction_in_the_air(me):
    run(me, hold(9), 5)
    run(me, hold(4), 37)                                  # 공중에서 뒤를 눌러도 방향은 그대로
    assert me.x == START + 38 * 24


def test_down_crouches_and_lowers_the_hurt_box(me):
    standing = me.hurtbox()
    run(me, hold(2))
    assert me.state == "crouch"
    assert me.hurtbox()[3] < standing[3]
    assert standing == (START - 7 * SUB, 0, START + 7 * SUB, 34 * SUB)


# ── 기본기 ──

def test_light_attack_follows_startup_active_recovery(me):
    run(me, tap(5, "main_light"))
    assert (me.state, me.move.name) == ("attack", "stand_main_light")
    boxes = [me.hitbox()]
    for _ in range(13):
        run(me, hold(5))
        boxes.append(me.hitbox())
    assert [box is not None for box in boxes] == [False] * 4 + [True] * 3 + [False] * 7     # 4/3/7
    assert me.state == "attack"
    run(me, hold(5))
    assert me.state == "idle"


def test_hit_box_reaches_forward_and_mirrors_when_facing_left(climate):
    right, left = Fighter(climate, START, 1), Fighter(climate, START, -1)
    for who in (right, left):
        run(who, tap(5, "main_heavy"))
        run(who, hold(5), 9)
    assert right.hitbox() == (START + 10 * SUB, 14 * SUB, START + 29 * SUB, 25 * SUB)
    assert left.hitbox() == (START - 29 * SUB, 14 * SUB, START - 10 * SUB, 25 * SUB)


GROUND_TIMING = {                        # (시동, 유지, 회복)
    "stand_main_light": (4, 3, 7), "stand_main_heavy": (9, 4, 15), "stand_sub_light": (3, 3, 6),
    "stand_sub_heavy": (8, 4, 14), "crouch_main_light": (4, 3, 6), "crouch_main_heavy": (7, 4, 16),
    "crouch_sub_light": (4, 3, 7), "crouch_sub_heavy": (6, 5, 16),
}


@pytest.mark.parametrize("posture", ["stand", "crouch", "jump"])
@pytest.mark.parametrize("button", inputs.BUTTONS)
def test_each_posture_and_button_has_its_own_normal(me, posture, button):
    if posture == "jump":
        run(me, hold(8), 5)
        run(me, hold(5), 6)
        run(me, tap(5, button))
    else:
        direction = 2 if posture == "crouch" else 5
        run(me, hold(direction), 2)
        run(me, tap(direction, button))
    assert me.move.name == f"{posture}_{button}"


@pytest.mark.parametrize("name", GROUND_TIMING)
def test_ground_normals_follow_the_planned_timing(me, name):
    posture, button = name.split("_", 1)
    direction = 2 if posture == "crouch" else 5
    startup, active, recovery = GROUND_TIMING[name]
    run(me, hold(direction), 2)
    run(me, tap(direction, button))
    alive = [me.hitbox() is not None]
    for _ in range(startup + active + recovery - 1):
        run(me, hold(direction))
        alive.append(me.hitbox() is not None)
    assert alive == [False] * startup + [True] * active + [False] * recovery
    assert me.state == "attack"
    run(me, hold(direction))
    assert me.state != "attack"


@pytest.mark.parametrize("button, startup, active", [("main_light", 4, 8), ("sub_light", 3, 12), ("sub_heavy", 6, 10)])
def test_air_normals_end_before_landing_and_cannot_be_repeated(me, button, startup, active):
    run(me, hold(8), 5)
    run(me, tap(5, button))
    alive = [me.hitbox() is not None]
    for _ in range(startup + active):
        run(me, hold(5))
        alive.append(me.hitbox() is not None)
    assert alive == [False] * startup + [True] * active + [False]
    while me.move is not None:
        run(me, hold(5))
    assert (me.state, me.anim) == ("air", "jump")         # 끝나면 점프 그림으로 돌아간다
    run(me, tap(5, "main_heavy"))
    assert me.move is None                                # 한 번의 점프에 한 번만
    while me.state == "air":
        run(me, hold(5))
    run(me, hold(5), 3)                                   # 기본기가 끝난 뒤의 착지는 3틱
    assert me.state == "idle"


def test_forward_sub_heavy_is_never_a_throw(me):
    run(me, tap(6, "sub_heavy"), throwable=True)
    assert me.move.name == "stand_sub_heavy"


def test_two_buttons_in_one_tick_start_one_normal_by_priority(me, climate):
    run(me, inputs.tap(5, "main_light", "sub_heavy"))
    assert me.move.name == "stand_sub_heavy"
    other = Fighter(climate, START, 1)
    run(other, inputs.tap(5, "sub_light", "main_light"))
    assert other.move.name == "stand_main_light"


def test_shoulder_charge_steps_forward_eight_dots(me):
    run(me, tap(5, "sub_heavy"))
    run(me, hold(5), 25)
    assert me.x == START + 8 * SUB


def test_crouching_normals_keep_the_low_body_box(me):
    run(me, hold(2), 2)
    low = me.hurtbox()
    for button in inputs.BUTTONS:
        run(me, tap(2, button))
        assert me.hurtbox() == low, button
        while me.state == "attack":
            run(me, hold(2))


def test_cannot_walk_or_jump_during_an_attack(me):
    run(me, tap(5, "main_heavy"))
    run(me, hold(6), 3)
    run(me, hold(8), 3)
    assert (me.state, me.x, me.y) == ("attack", START, 0)


def test_crouching_button_is_the_crouch_attack(me):
    run(me, hold(2), 2)
    run(me, tap(2, "main_heavy"))
    assert me.move.name == "crouch_main_heavy"


def test_air_button_is_the_jump_attack_and_it_ends_on_landing(me):
    run(me, hold(8), 5)
    run(me, hold(5), 10)
    run(me, tap(5, "main_heavy"))
    assert (me.state, me.move.name) == ("air", "jump_main_heavy")
    run(me, hold(5), 5)
    assert me.hitbox() is not None
    while me.state == "air":
        run(me, hold(5))
    assert me.state == "land" and me.hitbox() is None
    run(me, hold(5), 4)                                   # 점프 치기의 착지는 4틱
    assert me.state == "idle"


def test_only_one_attack_per_jump(me):
    run(me, hold(8), 5)
    run(me, tap(5, "main_heavy"))
    first = me.move_tick
    run(me, hold(5), 2)
    run(me, tap(5, "main_light"))
    assert me.move.name == "jump_main_heavy" and me.move_tick == first + 3


def test_button_pressed_just_before_recovery_ends_comes_out_right_after(me):
    run(me, tap(5, "main_light"))
    run(me, hold(5), 9)
    run(me, tap(5, "main_heavy"))                              # 끝나기 4틱 전
    run(me, hold(5), 4)
    assert (me.state, me.move.name) == ("attack", "stand_main_heavy")


def test_forward_heavy_next_to_the_opponent_is_a_throw(me):
    run(me, tap(6, "main_heavy"), throwable=True)
    assert me.move.name == "throw"


def test_forward_heavy_out_of_range_is_just_heavy(me):
    run(me, tap(6, "main_heavy"), throwable=False)
    assert me.move.name == "stand_main_heavy"


# ── 특수기와 필살기 ──

def test_quarter_circle_forward_light_is_the_breeze(me):
    motion(me, 2, 3, 6, button="main_light")
    assert (me.state, me.move.name) == ("attack", "special_breeze_light")
    assert me.meter == SPECIAL                            # 특수기를 쓰면 기력이 찬다
    run(me, hold(5), 11)
    assert me.take_projectile() is None
    run(me, hold(5))
    shot = me.take_projectile()
    assert shot is not None and shot.effect == "breeze"
    assert me.take_projectile() is None                   # 한 번만 나간다


def test_no_second_breeze_while_one_is_on_screen(me):
    motion(me, 2, 3, 6, button="main_light", projectile_free=False)
    assert me.move.name == "crouch_main_heavy" or me.move.name == "stand_main_light"


def test_quarter_circle_back_is_the_spin_and_it_advances(me):
    motion(me, 2, 1, 4, button="main_heavy")
    assert me.move.name == "special_spin_heavy"
    start = me.x
    run(me, hold(5), 20)
    assert me.x == start + 10 * 64                        # 8~17틱 동안 64씩


def test_rising_special_comes_out_with_forward_down_forward_and_a_light_button(me):
    """솟구치는 기술(새싹 쑥쑥)은 →↓→ + 약이다(콤보 설계 11절: 모으기를 없앴다)."""
    motion(me, 6, 2, 2, 6, button="main_light")
    assert (me.state, me.move.name, me.y) == ("attack", "special_rise_light", 0)
    assert me.hurtbox() is None                           # 시동부터 무적
    run(me, hold(5), 12)
    assert me.hurtbox() is not None


def test_holding_down_then_up_is_no_longer_a_special(me):
    run(me, hold(2), 45)
    run(me, tap(8, "main_heavy"))
    assert me.move.name == "stand_main_heavy"             # 모으기는 없다: 그냥 서서 강이 나간다


def test_super_needs_a_full_meter(me):
    me.meter = 99
    motion(me, 2, 3, 6, 2, 3, 6, button="main_heavy")
    assert me.move.name == "special_breeze_heavy"         # 기력이 모자라면 같은 입력의 특수기


def test_super_spends_the_whole_meter_and_freezes_the_screen(me):
    me.meter = 100
    motion(me, 2, 3, 6, 2, 3, 6, button="main_heavy")
    assert (me.move.name, me.meter) == ("super", 0)
    assert me.take_freeze() == 36                       # 컷인 0.75초(초당 48틱, 2026-11-18 컷인 설계, 전에는 20)
    assert me.take_freeze() == 0


def test_button_first_then_motion_turns_the_normal_into_the_special(me):
    run(me, tap(2, "main_light"))                              # 단추가 먼저 들어가 앉아 치기가 나갔다
    assert me.move.name == "crouch_main_light"
    run(me, hold(3))
    run(me, hold(6))
    assert me.move.name == "special_breeze_light"


def test_crouch_attack_then_walking_forward_stays_a_crouch_attack(me):
    run(me, tap(2, "main_light"))
    run(me, hold(6), 3)                                   # 아래를 떼고 바로 앞으로
    assert me.move.name == "crouch_main_light"


def test_crouch_attack_then_down_forward_stays_a_crouch_attack(me):
    run(me, tap(2, "main_light"))
    run(me, hold(3), 4)
    assert me.move.name == "crouch_main_light"


def test_normal_is_not_replaced_after_the_buffer(me):
    run(me, tap(2, "main_light"))
    run(me, hold(2), 5)
    run(me, hold(3))
    run(me, hold(6))
    assert me.move.name == "crouch_main_light"


# ── 막기와 맞기 ──

def test_holding_back_blocks_standing_and_down_back_blocks_crouching(me):
    run(me, hold(4))
    assert me.blocking() == "stand"
    run(me, hold(1))
    assert me.blocking() == "crouch"
    run(me, hold(6))
    assert me.blocking() is None
    run(me, tap(4, "main_light"))
    assert me.blocking() is None                          # 공격 중에는 막지 못한다


def test_cannot_block_in_the_air(me):
    run(me, hold(7), 6)
    assert me.state == "air" and me.blocking() is None


def test_blocked_hit_costs_only_chip_and_puts_me_in_block_stun(me, climate):
    hit = climate.moves["special_spin_light"].hits[1]       # 막으면 1
    run(me, hold(4))
    me.take_hit(hit, blocked=True, toward=-1)
    assert (me.state, me.health) == ("block_stand", FULL - 1)
    run(me, hold(4), hit.blockstun - 1)
    assert me.state == "block_stand"
    run(me, hold(4))
    assert me.state == "walk_b"
    assert me.x < START                                   # 뒤로 밀렸다


def test_chip_damage_never_finishes(me, climate):
    me.health = 1
    me.take_hit(climate.moves["special_spin_light"].hits[1], blocked=True, toward=-1)
    assert me.health == 1


def test_standing_hit_and_crouching_hit(me, climate):
    hit = climate.moves["stand_main_heavy"].hits[0]
    me.take_hit(hit, blocked=False, toward=-1)
    assert (me.state, me.health) == ("hit_high", FULL - 14)                # 강 기본기 9 × 1.5(손질 2묶음)
    run(me, hold(6), hit.hitstun - 1)
    assert me.state == "hit_high"
    run(me, hold(5))
    assert me.state == "idle"
    assert me.x == START - 10 * SUB                       # 10 도트 밀렸다
    run(me, hold(2))
    me.take_hit(hit, blocked=False, toward=-1)
    assert me.state == "hit_low"


def test_knockdown_falls_lies_gets_up_and_cannot_be_hit_meanwhile(me, climate):
    me.take_hit(climate.moves["special_rise_light"].hits[0], blocked=False, toward=-1)
    seen = []
    for _ in range(200):
        if me.state == "idle":
            break
        assert me.hurtbox() is None, me.state
        if not seen or seen[-1] != me.state:
            seen.append(me.state)
        run(me, hold(5))
    assert seen == ["fall", "down", "getup"]
    assert me.y == 0 and me.x < START                     # 뒤로 날아가 앉았다 일어난다


def test_any_hit_in_the_air_knocks_down(me, climate):
    run(me, hold(8), 10)
    me.take_hit(climate.moves["stand_main_light"].hits[0], blocked=False, toward=-1)
    assert me.state == "fall"


def test_being_thrown_holds_then_launches(me, climate):
    me.take_throw(climate.moves["throw"].hits[0].damage, toward=1)
    assert (me.state, me.health) == ("held", FULL - 12)
    assert me.hurtbox() is None
    run(me, hold(5), fighter_module.HELD_TICKS)
    assert me.state == "fall"
    run(me, hold(5), 5)
    assert me.x > START                                   # 던진 쪽이 보는 방향으로 날아간다


def test_thrown_fall_lands_where_the_old_throw_landed(me, climate):
    """잡기가 진짜 붙잡아 던지게(2026-11-27): 붙든 동안 match가 옮겨 두어도 떨어지는 x는 잡힌 순간 자리에서 지금처럼
    FALL_TICKS × FALL_SPEED 앞이고, 놓은 뒤 FALL_TICKS틱에 땅에 닿는다. 보통 넘어지기보다 높이 솟는다."""
    me.take_throw(10, toward=1, hold=8)
    assert me.thrown_from == START
    me.x, me.y = START + 12 * SUB, 6 * SUB                 # match가 붙는 자리로 옮겨 둔 셈
    run(me, hold(5), 8)
    assert me.state == "fall"
    peak = 0
    for _ in range(fighter_module.FALL_TICKS):
        assert me.state == "fall"
        run(me, hold(5))
        peak = max(peak, me.y)
    assert me.x == START + fighter_module.FALL_TICKS * fighter_module.FALL_SPEED and me.y == 0
    assert me.state != "fall"
    assert peak > fighter_module.FALL_RISE


def test_thrown_fall_is_an_exact_mirror_left_and_right(climate):
    """좌우를 바꾼 판이 같은 결과를 내도록 던져진 넘어지기의 x도 화소까지 거울이다(음수 나눗셈 내림 차이 없이)."""
    width = 320 * SUB
    one, two = Fighter(climate, START, 1), Fighter(climate, width - START, -1)
    for fighter, toward in ((one, 1), (two, -1)):
        fighter.take_throw(5, toward=toward, hold=1)
        fighter.x += toward * (13 * SUB + 5)                   # 붙는 자리로 옮겨진 셈(나누어떨어지지 않는 거리)
    for _ in range(fighter_module.FALL_TICKS + 1):
        run(one, hold(5))
        run(two, hold(5))
        assert width - one.x == two.x and one.y == two.y


def test_a_knockdown_hit_still_falls_the_old_way(me, climate):
    """잡기가 아닌 넘어지기는 지금 그대로(놓은 자리에서 FALL_SPEED씩, 솟는 높이 FALL_RISE 이하)."""
    run(me, hold(8), 10)
    me.take_hit(climate.moves["stand_main_light"].hits[0], blocked=False, toward=-1)
    peak, before = 0, me.x
    for _ in range(fighter_module.FALL_TICKS):
        run(me, hold(5))
        peak = max(peak, me.y)
    assert me.x == before - fighter_module.FALL_TICKS * fighter_module.FALL_SPEED
    assert peak <= fighter_module.FALL_RISE + me.stats.jump_height * SUB


def test_lofted_held_fighter_shows_the_air_pose(me):
    me.take_throw(5, toward=1)
    assert (me.anim, me.anim_frame) == ("hit_high", 1)
    me.lofted = True
    assert (me.anim, me.anim_frame) == ("fall", 0)
    me.take_throw(5, toward=1)                               # 새로 잡히면 표시를 내린다
    assert me.lofted is False


def test_a_longer_hold_keeps_the_thrown_fighter_longer(me):
    """붙잡기 특수기·받아넘기기는 붙드는 틱(hold)을 따로 정한다(4단계)."""
    me.take_throw(20, toward=1, hold=20)
    run(me, hold(5), 19)
    assert (me.state, me.health) == ("held", FULL - 20)
    run(me, hold(5))
    assert me.state == "fall"


def test_begin_toss_follows_the_moves_toss_or_the_given_name(climate):
    """잡기가 들어가면 그 동작의 toss로, 받아넘기기는 받은 뒤의 동작 이름을 넘겨 이어 간다(4단계)."""
    import ministry_fighter_variants as variants
    defense = content.load_edition(DATA).characters["defense"]
    grabbing = Fighter(variants.grabber(defense), START, 1)
    grabbing._begin("special_rush_light", "main_light")
    grabbing.begin_toss()
    assert (grabbing.move.name, grabbing.state, grabbing.move_tick) == ("throw_toss", "attack", 0)
    countering = Fighter(climate, START, 1)
    countering.begin_toss("intro")
    assert (countering.move.name, countering.state) == ("intro", "attack")


# ── 끝 ──

def test_exhausted_fighter_takes_no_input(me):
    me.exhaust()
    run(me, tap(6, "main_light"), 30)
    assert (me.state, me.x) == ("exhausted", START)
    assert me.hurtbox() is None


def test_exhausted_in_the_air_falls_first_then_sits(me):
    run(me, hold(8), 10)
    me.exhaust()
    assert me.state == "fall"
    while me.state == "fall":
        run(me, hold(5))
    assert me.state == "exhausted"


def test_winner_celebrates_once_back_on_the_ground_and_idle(me):
    run(me, tap(5, "main_light"))
    me.celebrate()
    assert me.state == "attack"
    run(me, hold(5), 14)
    assert me.state == "win"
    run(me, tap(6, "main_heavy"), 5)
    assert me.state == "win"


def test_intro_plays_ninety_ticks_without_input(climate):
    who = Fighter(climate, START, 1, intro=True)
    run(who, tap(6, "main_light"), 89)
    assert (who.state, who.x) == ("intro", START)
    run(who, hold(5))
    assert who.state == "idle"


# ── 그릴 장 ──

def test_animation_frames_follow_the_state(me):
    assert (me.anim, me.anim_frame) == ("idle", 0)
    run(me, hold(5), 5)
    assert me.anim_frame == 1
    run(me, hold(5), 75)
    assert me.anim_frame == 0                             # 16장을 돌고 처음으로
    run(me, tap(5, "main_light"))
    run(me, hold(5), 4)
    assert (me.anim, me.anim_frame) == ("stand_main_light", 2)
    run(me, hold(8), 30)
    assert me.anim == "jump"


# ── 이어 넣기 ──

def land_normal(who: Fighter, button: str, direction: int = 5) -> None:
    """기본기를 내고 타격이 살아 있는 틱에 닿았다고 알린다."""
    run(who, tap(direction, button))
    while not who.active_hits():
        run(who, hold(direction))
    who.landed(0)


def test_normal_that_landed_is_cancelled_into_a_special(me):
    land_normal(me, "main_heavy")
    motion(me, 2, 1, 4, button="main_light")
    assert me.move.name == "special_spin_light" and me.move_tick == 0


def test_whiffed_normal_is_not_cancelled(me):
    run(me, tap(5, "main_heavy"))
    run(me, hold(5), 10)
    motion(me, 2, 1, 4, button="main_light")
    assert me.move.name == "stand_main_heavy"


def test_cancel_window_is_eight_ticks_for_the_long_poke(me, climate):
    land_normal(me, "main_heavy")
    run(me, hold(5), 5)
    motion(me, 2, 1, 4, button="main_light")              # 단추가 닿은 뒤 8번째 틱
    assert me.move.name == "special_spin_light"
    late = Fighter(climate, START, 1)
    land_normal(late, "main_heavy")
    run(late, hold(5), 6)
    motion(late, 2, 1, 4, button="main_light")            # 9번째 틱은 늦다
    assert late.move.name == "stand_main_heavy"


def test_frozen_ticks_do_not_use_up_the_cancel_window(me):
    land_normal(me, "main_heavy")
    for _ in range(20):
        me.remember(hold(5))
    motion(me, 2, 1, 4, button="main_light")
    assert me.move.name == "special_spin_light"


def test_moves_without_a_cancel_value_are_not_cancelled(me):
    land_normal(me, "sub_heavy")                          # 어깨로 밀치기
    motion(me, 2, 1, 4, button="main_light")
    assert me.move.name == "stand_sub_heavy"


def test_cancel_respects_the_one_shot_on_screen_rule(me, climate):
    land_normal(me, "main_light")
    motion(me, 2, 3, 6, button="main_light", projectile_free=False)
    assert me.move.name == "stand_main_light"             # 내 탄이 화면에 있으면 ↓↘→ 특수기로는 못 잇는다
    other = Fighter(climate, START, 1)
    land_normal(other, "main_light")
    motion(other, 2, 1, 4, button="main_light", projectile_free=False)
    assert other.move.name == "special_spin_light"


def test_cancel_into_the_super_with_a_full_meter(me):
    me.meter = 100
    land_normal(me, "main_light")
    motion(me, 2, 3, 6, 2, 3, 6, button="main_heavy")
    assert me.move.name == "super" and me.meter == 0


def test_a_button_alone_does_not_restart_a_normal(me):
    land_normal(me, "main_light")
    tick = me.move_tick
    run(me, tap(5, "main_light"))
    assert (me.move.name, me.move_tick) == ("stand_main_light", tick + 1)


def test_planned_cancel_windows(climate):
    windows = {name: climate.moves[name].cancel for name in content.NORMALS if climate.moves[name].cancel}
    assert windows == {"stand_main_light": 10, "stand_main_heavy": 8, "stand_sub_light": 10,
                       "crouch_main_light": 10, "crouch_sub_light": 8}


# ── 달리기와 뒤로 빠지기 ──

def double_tap(who: Fighter, side: int, **options) -> None:
    for direction in (side, 5, side):
        who.step(hold(direction), **options)


def test_double_tap_forward_runs_forty_four_per_tick_while_held(me):
    run(me, hold(6))
    run(me, hold(5))
    before = me.x
    run(me, hold(6))
    assert (me.state, me.x) == ("run", before + 44)
    run(me, hold(6), 9)
    assert (me.state, me.x) == ("run", before + 440)
    run(me, hold(5))
    assert (me.state, me.x) == ("idle", before + 440)     # 떼면 그 틱에 선다


def test_run_turns_into_a_walk_back_or_a_crouch_at_once(me):
    double_tap(me, 6)
    run(me, hold(4))
    assert me.state == "walk_b"
    double_tap(me, 6)
    run(me, hold(2))
    assert me.state == "crouch"


def test_buttons_work_out_of_a_run(me, climate):
    double_tap(me, 6)
    run(me, tap(6, "main_light"))
    assert (me.state, me.move.name) == ("attack", "stand_main_light")
    grabber = Fighter(climate, START, 1)
    double_tap(grabber, 6)
    run(grabber, tap(6, "main_heavy"), throwable=True)
    assert grabber.move.name == "throw"


def test_up_forward_out_of_a_run_is_a_longer_run_jump(me):
    """달리다 ↗는 달리기 점프: 가로 속도만 1.2배(24 → 28), 높이·떠 있는 틱은 그대로(달리기 점프 설계 2026-11-28)."""
    double_tap(me, 6)
    before = me.x
    run(me, hold(9), 5)
    assert me.run_jumping()
    run(me, hold(5), 37)
    assert me.x == before + 38 * (24 * 6 // 5)
    assert (me.state, me.run_jumping(), me.trail) == ("land", False, [])


def test_up_or_up_back_out_of_a_run_stays_a_plain_jump(me, climate):
    double_tap(me, 6)
    before = me.x
    run(me, hold(8), 5)
    run(me, hold(5), 37)
    assert me.x == before and not me.run_jumping()
    back = Fighter(climate, START, 1)
    double_tap(back, 6)
    before = back.x
    run(back, hold(7), 5)
    run(back, hold(5), 37)
    assert back.x == before - 38 * 24


def test_run_jump_trail_keeps_the_last_ten_positions(me):
    double_tap(me, 6)
    run(me, hold(9), 5)
    assert len(me.trail) == 1 and me.trail[-1][:2] == (me.x, me.y)
    run(me, hold(5), 15)
    assert len(me.trail) == fighter_module.TRAIL_KEEP and me.trail[-1] == (me.x, me.y, me.anim, me.anim_frame, me.facing)


def test_run_jump_trail_clears_when_hit_in_the_air(me, climate):
    double_tap(me, 6)
    run(me, hold(9), 12)
    assert me.run_jumping() and me.trail
    me.take_hit(_hit(climate), blocked=False, toward=1)
    assert me.state != "air" and not me.run_jumping()
    run(me, hold(5))
    assert me.trail == []


def test_run_jump_flag_does_not_leak_into_the_next_jump(me):
    double_tap(me, 6)
    run(me, hold(9))                                      # 점프 준비
    motion(me, 2, 3, 6, button="main_light")              # 준비 중 특수기(↓↘→)
    assert me.state == "attack"
    run(me, hold(5), 120)
    assert me.state == "idle"
    before = me.x
    run(me, hold(9), 5)
    run(me, hold(5), 37)
    assert me.x == before + 38 * 24


def test_frozen_ticks_do_not_grow_the_trail(me):
    double_tap(me, 6)
    run(me, hold(9), 8)
    kept = list(me.trail)
    for _ in range(5):
        me.remember(hold(5))
    assert me.trail == kept


def test_running_fighter_cannot_block_but_can_act(me):
    double_tap(me, 6)
    assert me.blocking() is None and me.actionable() and me.can_turn()


def test_double_tap_back_steps_thirty_dots_in_twelve_ticks_then_recovers(me):
    run(me, hold(4))
    run(me, hold(5))
    before = me.x
    run(me, hold(4))                                      # 1틱째
    assert me.state == "backstep"
    run(me, hold(4), 11)
    assert me.x == before - 30 * SUB                      # 12틱 동안 30도트
    run(me, hold(6), 4)                                   # 회복 4틱 동안은 입력이 먹지 않는다
    assert (me.state, me.x) == ("backstep", before - 30 * SUB)
    run(me, hold(5))
    assert me.state == "idle"


def test_backstep_cannot_block_and_can_be_hit(me, climate):
    double_tap(me, 4)
    run(me, hold(4), 3)
    assert me.state == "backstep" and me.blocking() is None and me.hurtbox() is not None
    me.take_hit(climate.moves["stand_main_light"].hits[0], blocked=False, toward=-1)
    assert me.state == "hit_high"
    while me.state == "hit_high":
        run(me, hold(5))
    assert me.state == "idle"


def test_holding_back_long_then_tapping_again_keeps_blocking(me):
    run(me, hold(4), 40)
    run(me, hold(5), 2)
    run(me, hold(4))
    assert me.state == "walk_b" and me.blocking() == "stand"


def test_crouch_blocking_long_then_back_again_keeps_blocking(me):
    run(me, hold(1), 30)
    run(me, hold(4), 2)
    run(me, hold(5), 3)
    run(me, hold(4), 5)
    assert me.state == "walk_b" and me.blocking() == "stand"


def test_double_tap_finished_on_a_frozen_tick_still_dashes(me, climate):
    """닿은 순간·필살기로 화면이 멈춘 틱에 두 번째 누름이 들어와도 멈춤이 풀리면 달린다."""
    run(me, hold(6), 4)
    run(me, hold(5), 3)
    me.remember(hold(6))
    me.remember(hold(6))
    run(me, hold(6))
    assert me.state == "run"
    back = Fighter(climate, START, 1)
    run(back, hold(4), 4)
    run(back, hold(5), 3)
    back.remember(hold(4))
    run(back, hold(4))
    assert back.state == "backstep"


def test_double_tap_on_a_frozen_tick_is_dropped_if_the_key_was_let_go(me):
    run(me, hold(6), 4)
    run(me, hold(5), 3)
    me.remember(hold(6))
    me.remember(hold(5))
    run(me, hold(5))
    assert me.state == "idle"
    run(me, hold(5), 13)                                  # 새 두 번 누르기로 읽히지 않을 만큼 쉰다
    run(me, hold(6))
    assert me.state == "walk_f"                           # 지난 두 번 누르기가 뒤늦게 살아나지 않는다


def test_run_and_backstep_pick_their_frames_from_the_sheet(me, climate):
    double_tap(me, 6)
    seen = [me.anim_frame]
    for _ in range(23):
        run(me, hold(6))
        seen.append(me.anim_frame)
    assert me.anim == "run" and seen == [index // 4 % 6 for index in range(24)]
    other = Fighter(climate, START, 1)
    double_tap(other, 4)
    frames = [other.anim_frame]
    for _ in range(15):
        run(other, hold(5))
        frames.append(other.anim_frame)
    assert other.anim == "backstep" and frames == [index * 4 // 16 for index in range(16)]


# ── 강화판 ──

BOTH = ("main_light", "main_heavy")


def test_command_with_both_buttons_of_a_row_is_the_enhanced_special(me):
    me.meter = 50
    run(me, hold(2))
    run(me, hold(3))
    run(me, inputs.tap(6, *BOTH))
    assert (me.move.name, me.meter) == ("special_breeze_ex", 0)
    assert not me.history.pressed("main_light") and not me.history.pressed("main_heavy")
    assert me.take_spark() == "ex_spark" and me.take_spark() is None


@pytest.mark.parametrize("late, name, meter", [(2, "special_breeze_ex", 47), (3, "special_breeze_ex", 47),
                                               (4, "special_breeze_light", min(100, 97 + SPECIAL))])
def test_partner_pressed_a_few_ticks_late_upgrades_the_special(me, late, name, meter):
    me.meter = 97
    motion(me, 2, 3, 6, button="main_light")
    assert (me.move.name, me.meter) == ("special_breeze_light", min(100, 97 + SPECIAL))
    run(me, hold(6), late - 1)
    run(me, tap(6, "main_heavy"))
    assert (me.move.name, me.meter) == (name, meter)       # 정확히 50만 빠진다(먼저 찬 기력이 남지 않는다)
    if late <= 3:
        assert me.move_tick == 0


def test_not_enough_meter_keeps_the_plain_special(me, climate):
    me.meter = 49
    motion(me, 2, 3, 6, button="main_light")
    run(me, hold(6))
    run(me, tap(6, "main_heavy"))
    assert (me.move.name, me.meter) == ("special_breeze_light", 49 + SPECIAL)
    same_tick = Fighter(climate, START, 1)
    same_tick.meter = 49
    run(same_tick, hold(2))
    run(same_tick, hold(3))
    run(same_tick, inputs.tap(6, *BOTH))
    assert (same_tick.move.name, same_tick.meter) == ("special_breeze_heavy", 49 + SPECIAL)


def test_buttons_of_different_rows_are_not_an_enhanced_special(me):
    me.meter = 100
    run(me, hold(2))
    run(me, hold(3))
    run(me, inputs.tap(6, "main_light", "sub_heavy"))
    assert me.move.name == "special_breeze_heavy"


def test_enhanced_special_after_letting_go_of_the_direction(me):
    """값싼 키보드는 세 키가 빠진다: 방향키를 뗀 뒤 두 단추만 눌러도 나가야 한다."""
    me.meter = 50
    for direction in (2, 3, 6):
        run(me, hold(direction))
    run(me, hold(5), 9)
    run(me, inputs.tap(5, *BOTH))
    assert me.move.name == "special_breeze_ex"


def test_rising_enhanced_special_cannot_be_hit_for_ten_ticks(me):
    me.meter = 50
    run(me, hold(6))
    run(me, hold(2), 2)
    run(me, inputs.tap(6, *BOTH))
    assert me.move.name == "special_rise_ex"
    for _ in range(9):
        assert me.hurtbox() is None
        run(me, hold(5))
    assert me.hurtbox() is None and me.move_tick == 9
    run(me, hold(5))
    assert me.hurtbox() is not None


def test_super_command_with_both_buttons_is_still_the_super(me):
    me.meter = 100
    for direction in (2, 3, 6, 2, 3):
        run(me, hold(direction))
    run(me, inputs.tap(6, *BOTH))
    assert (me.move.name, me.meter) == ("super", 0)


def test_normal_can_be_cancelled_into_an_enhanced_special(me):
    me.meter = 50
    land_normal(me, "main_light")
    run(me, hold(2))
    run(me, hold(1))
    run(me, inputs.tap(4, *BOTH))
    assert (me.move.name, me.meter) == ("special_spin_ex", 0)


def test_plain_special_has_no_spark(me):
    motion(me, 2, 3, 6, button="main_light")
    assert me.take_spark() is None


def test_rules_do_not_use_qt_or_random():
    tree = ast.parse(Path(fighter_module.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names


# ── 기력의 나머지(3단계: 체력 300) ──

def test_meter_shares_carry_their_remainder(me):
    """최대 체력의 몇 분의 몇으로 버는 기력은 나머지를 이어 센다(작은 타격도 버려지지 않는다)."""
    for _ in range(3):
        me.gain_share(400, 300)
    assert me.meter == 4
    me.gain_share(200, 300)
    assert me.meter == 4
    me.gain_share(200, 300)
    assert me.meter == 5


def test_a_special_fills_the_same_share_of_meter_at_any_health(climate):
    """특수기를 쓰면 최대 체력의 4%만큼 기력이 찬다(체력 300이면 세 번에 4)."""
    sized = replace(climate, stats=replace(climate.stats, health=300))
    fighter = Fighter(sized, START, 1)
    for _ in range(3):
        fighter._begin("special_breeze_light", "main_light")
    assert fighter.meter == 4


def test_catching_is_true_only_inside_the_counter_window(climate):
    """받아넘기기(4단계): 받는 동작의 창 안에서만 받는다."""
    import ministry_fighter_variants as variants
    fighter = Fighter(variants.counterer(climate), START, 1)
    fighter._begin("special_spin_light", "main_light")
    first, last = variants.COUNTER_WINDOW
    seen = {}
    for tick in range(fighter.move.total):
        fighter.move_tick = tick
        seen[tick] = fighter.catching()
    assert [tick for tick, catching in seen.items() if catching] == list(range(first, last + 1))
    assert not Fighter(climate, START, 1).catching()


# ── 올려치기 나가기와 기본기 사슬(콤보 설계 4.1·4.2절, 2026-11-20) ──

def _light_connected(me, button="main_light", direction=5):
    """약 기본기를 내고 닿은 것으로 만든다(이어 넣기 창이 열린다)."""
    run(me, tap(direction, button))
    run(me, hold(direction), 4)
    me.landed(0)


def test_forward_down_forward_heavy_launches(me):
    motion(me, 6, 6, 2, 2, 6, button="main_heavy")
    assert me.move.name == "launch"


def test_holding_forward_and_tapping_down_heavy_is_a_standing_heavy(me):
    """→를 쥔 채 ↓ 톡 + 강(→↘→)은 올려치기가 아니다(사용자 2026-11-21 "빼기"): 서서 강이다."""
    motion(me, 6, 6, 3, 3, 6, button="main_heavy")
    assert me.move.name == "stand_main_heavy"


def test_launch_motion_with_a_light_button_is_the_rising_special(me):
    motion(me, 6, 6, 2, 2, 6, button="main_light")      # →↓→ + 약: 솟구치는 기술(콤보 설계 11절)
    assert me.move.name == "special_rise_light"


def test_launch_beats_the_throw_at_close_range(me):
    motion(me, 6, 6, 2, 2, 6, button="main_heavy", throwable=True)
    assert me.move.name == "launch"


def test_fighter_without_the_launcher_gets_the_heavy_rising_special(climate):
    plain = replace(climate, commands={motion: versions for motion, versions in climate.commands.items()
                                       if motion != "launch"})
    who = Fighter(plain, START, 1)
    motion(who, 6, 6, 2, 2, 6, button="main_heavy")
    assert who.move.name == "special_rise_heavy"         # 올려치기가 없으면 강 = 솟구치는 기술 강 판(콤보 설계 11절)


def test_connected_light_chains_into_a_heavy(me):
    _light_connected(me)
    run(me, tap(5, "main_heavy"))
    assert me.move.name == "stand_main_heavy" and me.move_tick == 0


def test_connected_light_chains_into_another_light_once(me):
    _light_connected(me)
    run(me, tap(5, "sub_light"))
    assert me.move.name == "stand_sub_light"
    run(me, hold(), 3)
    me.landed(0)
    run(me, tap(5, "main_light"))            # 이 사슬에서 이미 쓴 기본기
    assert me.move.name == "stand_sub_light"


def test_whiffed_light_does_not_chain(me):
    run(me, tap(5, "main_light"))
    run(me, hold(), 4)
    run(me, tap(5, "main_heavy"))
    assert me.move.name == "stand_main_light"


def test_heavy_does_not_chain_into_a_normal(me):
    run(me, tap(5, "main_heavy"))
    run(me, hold(), 9)
    me.landed(0)
    run(me, tap(5, "sub_heavy"))
    assert me.move.name == "stand_main_heavy"


def test_chain_reads_the_posture_from_the_direction(me):
    _light_connected(me)
    run(me, tap(2, "sub_heavy"))
    assert me.move.name == "crouch_sub_heavy"


def test_chain_never_throws(me):
    _light_connected(me)
    run(me, tap(6, "main_heavy"), throwable=True)
    assert me.move.name == "stand_main_heavy"


def test_connected_light_cancels_into_the_launcher(me):
    """→ 위에서 누른 약이 닿은 뒤 ↓, → + 강(→↓→)으로 올려치기를 잇는다."""
    run(me, tap(6, "main_light"))
    run(me, hold(6), 3)
    me.landed(0)
    run(me, hold(2), 2)
    run(me, tap(6, "main_heavy"))
    assert me.move.name == "launch"


def test_connected_light_with_forward_held_and_down_tapped_is_not_the_launcher(me):
    """→를 쥔 채 ↓ 톡(→↘→) + 강은 사슬의 서서 강이다(사용자 2026-11-21 "빼기")."""
    run(me, tap(6, "main_light"))
    run(me, hold(6), 3)
    me.landed(0)
    run(me, hold(3), 2)
    run(me, tap(6, "main_heavy"))
    assert me.move.name == "stand_main_heavy"


def test_chain_starts_over_from_neutral(me):
    _light_connected(me)
    run(me, tap(5, "main_heavy"))
    run(me, hold(), 60)
    assert me.state == "idle"
    _light_connected(me)
    run(me, tap(5, "main_heavy"))
    assert me.move.name == "stand_main_heavy"


def test_unusable_shortcut_press_does_not_leak_into_a_chain(me):
    _light_connected(me)
    pressed = frozenset({"main_heavy"})
    run(me, InputFrame(5, pressed, pressed, "super"))     # 휴대폰 [초필살], 기력이 없어 낼 수 없다
    assert me.move.name == "stand_main_light"


def test_serial_counts_every_started_move(me):
    before = me.serial
    run(me, tap(5, "main_light"))
    assert me.serial == before + 1


# ── 뜬 상태와 받아치기(콤보 설계 4.3·4.4절, 2026-11-20) ──
LIFT = 56                                    # 올려치기의 올라가는 속도(1/16 도트/틱, 두 캐릭터 자료의 launch)


def _hit(climate, **changes):
    return replace(climate.moves["stand_main_light"].hits[0], **changes)


def _launch(me, climate, toward=1):
    me.take_hit(_hit(climate, launch=LIFT), blocked=False, toward=toward)


def _pop(number: int) -> int:
    return LIFT * fighter_module.JUGGLE_POP[number - 1] // 100


def test_launching_hit_floats_the_body_and_keeps_it_hittable(me, climate):
    _launch(me, climate)
    assert me.state == "launched" and me.hurtbox() is not None and not me.grounded()
    heights = []
    for _ in range(80):
        run(me, tap(5, "main_heavy"))        # 입력은 먹지 않는다
        heights.append(me.y)
        if me.state == "down":
            break
    assert me.state == "down" and me.y == 0 and me.move is None
    assert 30 * SUB <= max(heights) <= 38 * SUB and 34 <= len(heights) <= 42      # 꼭대기는 키만큼, 0.7초쯤
    assert me.x > START                      # 맞은 반대쪽으로 조금 밀린다


def test_launched_body_then_gets_up_like_a_knockdown(me, climate):
    _launch(me, climate)
    run(me, hold(), 60)
    assert me.state == "down" and me.hurtbox() is None
    run(me, hold(), fighter_module.DOWN_TICKS + fighter_module.GETUP_TICKS)
    assert me.state == "idle"


def test_blocked_launcher_does_not_float(me, climate):
    me.take_hit(_hit(climate, launch=LIFT), blocked=True, toward=1)
    assert me.state == "block_stand"


def test_launcher_floats_a_jumping_body_but_a_plain_hit_knocks_it_down(me, climate):
    run(me, hold(8), 12)
    assert me.state == "air"
    _launch(me, climate)
    assert me.state == "launched"
    other = Fighter(climate, START, 1)
    run(other, hold(8), 12)
    other.take_hit(_hit(climate), blocked=False, toward=1)
    assert other.state == "fall" and other.hurtbox() is None


def test_each_juggle_pops_lower(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    pops = []
    for number in range(1, 5):
        me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", number))
        pops.append(me._vy)
        assert me.state == "launched" and me.juggles == number
    assert pops == [_pop(number) for number in range(1, 5)]
    assert pops == sorted(pops, reverse=True) and len(set(pops)) == 4


def test_fifth_juggle_closes_the_combo(me, climate):
    _launch(me, climate)
    for number in range(1, 6):
        me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", number))
    assert me.state == "fall" and me.hurtbox() is None


def test_multi_hit_move_holds_then_pops_once(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=False)
    assert me._vy == 0 and me.juggles == 1
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=True)
    assert me._vy == _pop(1) and me.juggles == 1


def test_multi_hit_move_holds_the_body_in_place_between_its_hits(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=False)
    spot = (me.x, me.y)
    for _ in range(fighter_module.JUGGLE_HOLD):
        run(me, hold())
        assert (me.x, me.y) == spot and me.state == "launched"      # 다음 타격이 올 때까지 그 자리에 붙들려 있다
    run(me, hold(), 3)
    assert me.y < spot[1]                    # 붙든 시간이 지나면 떨어진다


def test_a_popping_hit_ends_the_hold(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=False)
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1), final=True)
    height = me.y
    run(me, hold())
    assert me.y > height                     # 마지막 타격에서는 바로 다시 뜬다


def test_full_juggle_only_accepts_the_move_already_hitting(me, climate):
    assert me.accepts(("move", 9))           # 뜨지 않았으면 무엇이든 맞는다
    _launch(me, climate)
    for number in range(1, 5):
        assert me.accepts(("move", number))
        me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", number))
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 5), final=False)
    assert me.state == "launched"
    assert me.accepts(("move", 5)) and not me.accepts(("move", 6))


def test_knockdown_hit_finishes_the_juggle(me, climate):
    _launch(me, climate)
    me.take_hit(_hit(climate, knockdown=True), blocked=False, toward=1, source=("move", 1))
    assert me.state == "fall" and me.hurtbox() is None


def test_second_launcher_is_just_a_juggle(me, climate):
    _launch(me, climate)
    run(me, hold(), 30)
    me.take_hit(_hit(climate, launch=LIFT), blocked=False, toward=1, source=("move", 1))
    assert me.state == "launched" and me._vy == _pop(1)


def test_a_new_launch_starts_the_count_again(me, climate):
    _launch(me, climate)
    me.take_hit(_hit(climate), blocked=False, toward=1, source=("move", 1))
    run(me, hold(), 200)
    assert me.state == "idle"
    _launch(me, climate)
    assert me.juggles == 0


def test_scaled_damage_is_what_the_body_loses(me, climate):
    me.take_hit(_hit(climate, damage=14), blocked=False, toward=1, damage=11)
    assert me.health == FULL - 11


def test_exhausted_while_launched_falls_then_sits(me, climate):
    _launch(me, climate)
    me.health = 0
    me.exhaust()
    assert me.state == "launched"
    run(me, hold(), 80)
    assert me.state == "exhausted" and me.y == 0


def test_launched_body_draws_the_fall_frames(me, climate):
    _launch(me, climate)
    assert (me.anim, me.anim_frame) == ("fall", 0)
    run(me, hold(), 25)                      # 내려오는 중
    assert me.state == "launched" and (me.anim, me.anim_frame) == ("fall", 1)


# ── 검토 지적(2026-11-20): 기존 조작이 달라지지 않는다 ──

def test_walking_crouch_heavy_stays_a_crouch_heavy(me):
    """걷다가 ↘ + 강(앉아 강)을 3~5틱 누르고 →로 돌아와도 올려치기로 바뀌지 않는다."""
    for held in (3, 4, 5):
        who = Fighter(me.character, START, 1)
        run(who, hold(6), 8)
        run(who, tap(3, "main_heavy"))
        run(who, hold(3), held - 1)
        run(who, hold(6), 3)
        assert who.move.name == "crouch_main_heavy", held


def test_chained_normal_still_turns_into_a_special_when_the_roll_ends_on_the_diagonal(me):
    """이어 넣기 창에서 ↓ + 강을 먼저 누르고 ↘에서 끝내면 전처럼 ↓↘→ 기술이 나간다(사슬이 누름을 먹지 않는다)."""
    _light_connected(me)
    run(me, tap(2, "main_heavy"))
    assert me.move.name == "crouch_main_heavy"       # 그 틱에는 사슬 기본기
    run(me, hold(3))
    assert me.move.name == "special_breeze_heavy"    # ↘가 들어오면 기술로 바뀐다


# ── 올려치기 →↓→(사용자 2026-11-20) ──

def test_forward_down_forward_heavy_launches_with_either_heavy(climate):
    for button in ("main_heavy", "sub_heavy"):
        who = Fighter(climate, START, 1)
        motion(who, 6, 6, 2, 2, 6, button=button)
        assert who.move.name == "launch", button


def test_forward_down_forward_with_a_light_button_is_the_rising_special(me):
    motion(me, 6, 6, 2, 2, 6, button="main_light")
    assert me.move.name == "special_rise_light"           # →를 톡 친 뒤의 ↓ → 는 약·강 모두 →↓→ 묶음이다


def test_connected_light_cancels_into_the_tapped_launcher(me):
    _light_connected(me)
    run(me, hold(6))
    run(me, hold(2), 2)
    run(me, tap(6, "main_heavy"))
    assert me.move.name == "launch"


def test_walking_then_down_forward_heavy_is_still_the_special(me):
    run(me, hold(6), 30)
    motion(me, 2, 2, 6, button="main_heavy")
    assert me.move.name == "special_breeze_heavy"


# ── →↓→ 묶음(콤보 설계 11절): 약 = 솟구치는 기술, 강 = 올려치기(없으면 강 판), 약·강 = 강화판 ──

BOTH_MAIN = ("main_light", "main_heavy")


def _family(who, *buttons, meter=0, shortcut=None):
    """→, ↓, → + buttons를 넣는다(shortcut이면 방향 없이 휴대폰 [기술] 누름)."""
    who.meter = meter
    if shortcut is None:
        run(who, hold(6))
        run(who, hold(2), 2)
        run(who, inputs.tap(6, *buttons))
    else:
        pressed = frozenset(buttons)
        run(who, InputFrame(5, pressed, pressed, shortcut))
    return who.move.name if who.move is not None else None


def test_rising_family_on_a_fighter_with_the_launcher(climate):
    assert _family(Fighter(climate, START, 1), "main_light") == "special_rise_light"
    assert _family(Fighter(climate, START, 1), "sub_light") == "special_rise_light"
    assert _family(Fighter(climate, START, 1), "main_heavy") == "launch"
    assert _family(Fighter(climate, START, 1), *BOTH_MAIN, meter=50) == "special_rise_ex"
    assert _family(Fighter(climate, START, 1), *BOTH_MAIN, meter=0) == "launch"      # 기력이 없으면 강 = 올려치기


def test_heavy_rising_special_is_not_reachable_when_the_fighter_has_the_launcher(climate):
    for buttons, meter in ((("main_heavy",), 0), (("sub_heavy",), 100), (BOTH_MAIN, 0), (BOTH_MAIN, 49)):
        assert _family(Fighter(climate, START, 1), *buttons, meter=meter) != "special_rise_heavy", (buttons, meter)


def test_rising_family_on_a_fighter_without_the_launcher():
    # 22명 모두 올려치기가 있다(둘째 묶음). 엔진의 '올려치기가 없으면' 길은 커맨드를 뺀 캐릭터로 본다
    full = content.load_edition(DATA).characters["finance"]
    finance = replace(full, commands={motion: versions for motion, versions in full.commands.items()
                                      if motion != "launch"})
    assert _family(Fighter(finance, START, 1), "main_light") == finance.commands["charge_up"]["light"]
    assert _family(Fighter(finance, START, 1), "main_heavy") == finance.commands["charge_up"]["heavy"]
    assert _family(Fighter(finance, START, 1), *BOTH_MAIN, meter=50) == finance.commands["charge_up"]["ex"]


def test_launcher_turns_into_the_enhanced_rising_special_when_the_light_arrives_a_tick_late(climate):
    who = Fighter(climate, START, 1)
    who.meter = 50
    run(who, hold(6))
    run(who, hold(2), 2)
    run(who, tap(6, "main_heavy"))
    assert who.move.name == "launch"
    run(who, tap(6, "main_light"))
    assert who.move.name == "special_rise_ex" and who.meter == 0


def test_phone_skill_button_still_gives_the_heavy_rising_special(climate):
    """휴대폰 [기술] + ↓ 는 그대로다(콤보 설계 11.2절): 바로 기술 누름은 커맨드를 넣지 않고 솟구치는 기술 강 판을 낸다."""
    assert _family(Fighter(climate, START, 1), "main_heavy", shortcut="charge_up") == "special_rise_heavy"


# ── 두 번째 검토(2026-11-21): →↓→ 묶음을 명단 전체에서, 그리고 초필살기와 겹치는 자리 ──

@pytest.mark.parametrize("who", sorted(content.load_edition(DATA).characters))
def test_rising_family_follows_the_table_for_every_fighter(who):
    """설계 11.2절의 표가 명단 스무 명에서 그대로다."""
    character = content.load_edition(DATA).characters[who]
    rising = character.commands["charge_up"]
    heavy = "launch" if "launch" in character.commands else rising["heavy"]
    assert _family(Fighter(character, START, 1), "main_light") == rising["light"]
    assert _family(Fighter(character, START, 1), "main_heavy") == heavy
    if "ex" in rising:
        assert _family(Fighter(character, START, 1), *BOTH_MAIN, meter=50) == rising["ex"]
    old = Fighter(character, START, 1)
    run(old, hold(2), 45)
    run(old, tap(8, "main_light"))
    assert old.move is None or old.move.name == "stand_main_light"          # ↓ 모았다 ↑ 는 없다


def test_sitting_then_the_rising_input_with_a_full_meter_is_still_the_rising_special(me):
    """사용자 2026-11-21 "솟구치는 기술로": ↓ 로 앉아 있다가(SIT_TICKS 틱 넘게) 넣은 → ↓ → 는 기력이 가득이어도 솟구치는
    기술이다(검토 I3의 겹침을 풀었다). 앉아 막기(↙)에서 키가 겹쳐 ↘ 를 스쳐도 같다. 앉자마자 넣은 ↓↘→ ↓↘→ 는 초필살기다."""
    me.meter = 100
    run(me, hold(2), inputs.SIT_TICKS + 1)
    motion(me, 6, 2, 2, 6, button="main_light")
    assert me.move.name == "special_rise_light"
    guarding = Fighter(me.character, START, 1)
    guarding.meter = 100
    run(guarding, hold(1), 30)
    motion(guarding, 3, 6, 2, 2, 6, button="main_light")
    assert guarding.move.name == "special_rise_light"
    quick = Fighter(me.character, START, 1)
    quick.meter = 100
    motion(quick, 2, 2, 3, 6, 2, 3, 6, button="main_light")
    assert quick.move.name == "super"
