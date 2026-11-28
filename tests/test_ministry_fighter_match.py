"""「정부대전」 1대1 한 판: 두 사람·탄·판정·시간·결과, 그리고 연습 상대."""
import ast
from dataclasses import replace
from pathlib import Path

import pytest

from ministry_fighter import content, controllers, cpu as cpu_module, hud, match as match_module
from ministry_fighter import inputs
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import Match

ROUND_SECONDS = match_module.ROUND_TICKS // match_module.TICKS_PER_SECOND   # 45(5단계 ① 과제 4)
from ministry_fighter.view_math import STAGE_W, SUB, camera_x

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
NEUTRAL = InputFrame()
FULL = content.load_edition(DATA).characters["climate"].stats.health    # 가득 찬 체력(두 캐릭터가 같다)


@pytest.fixture(scope="module")
def climate():
    return content.load_edition(DATA).characters["climate"]


@pytest.fixture(scope="module")
def defense():
    return content.load_edition(DATA).characters["defense"]


@pytest.fixture
def game(climate):
    return Match(climate, climate, intro=False)


def hold(direction=5, *buttons) -> InputFrame:
    return inputs.hold(direction, *buttons)


def tap(direction=5, *buttons) -> InputFrame:
    return inputs.tap(direction, *(buttons or ("main_light",)))


def run(game: Match, ticks: int, left: InputFrame = NEUTRAL, right: InputFrame = NEUTRAL) -> None:
    for _ in range(ticks):
        game.step(left, right)


def place(game: Match, gap: int, at: int = 150) -> None:
    """왼쪽 사람을 at 도트에, 오른쪽 사람을 gap 도트 떨어진 곳에 세운다."""
    game.fighters[0].x, game.fighters[1].x = at * SUB, (at + gap) * SUB


def until(game: Match, condition, limit: int = 300, left: InputFrame = NEUTRAL, right: InputFrame = NEUTRAL) -> int:
    for count in range(limit):
        if condition():
            return count
        game.step(left, right)
    raise AssertionError("조건이 되지 않았다")


def render_x(game: Match, x: int) -> int:
    """무대 x → 화면 x(도트)."""
    left, right = game.fighters
    return x // SUB - camera_x(left.x, right.x)



def rise(game: Match, button: str = "main_light", other: InputFrame = NEUTRAL) -> None:
    """왼쪽 사람이 →, ↓, → + 단추를 넣는다(→↓→ 묶음: 솟구치는 기술·올려치기. 콤보 설계 11절, 모으기를 없앴다)."""
    game.step(hold(6), other)
    run(game, 2, hold(2), other)
    game.step(tap(6, button), other)

def qcf(game: Match, button: str = "main_light", side: int = 0) -> None:
    for frame in (hold(2), hold(3), tap(6, button)):
        game.step(*((frame, NEUTRAL) if side == 0 else (NEUTRAL, frame)))


# ── 자리 ──

def test_starts_facing_each_other_seventy_dots_apart(game):
    left, right = game.fighters
    assert (right.x - left.x, left.facing, right.facing) == (70 * SUB, 1, -1)
    assert (left.x + right.x) // 2 == STAGE_W * SUB // 2
    assert (game.phase, game.result, game.seconds_left()) == ("fight", None, ROUND_SECONDS)


def test_bodies_do_not_overlap_and_walking_pushes_the_other(game):
    left, right = game.fighters
    before = right.x
    run(game, 200, left=hold(6))
    assert right.x - left.x == 14 * SUB
    assert right.x > before


def test_stage_edges_and_screen_width_hold_both_in(game):
    left, right = game.fighters
    run(game, 400, left=hold(4), right=hold(4))
    assert right.x - left.x == 188 * SUB                  # 화면에 함께 들어오는 거리까지만 벌어진다
    assert render_x(game, left.x) == 18 and render_x(game, right.x) == 224 - 18
    run(game, 600, left=hold(4), right=hold(6))           # 둘 다 왼쪽으로
    assert left.x == 18 * SUB and right.x - left.x == 14 * SUB      # 무대 끝에서도 몸이 화면 안에 다 보인다
    run(game, 900, left=hold(6), right=hold(4))           # 둘 다 오른쪽으로
    assert right.x == (STAGE_W - 18) * SUB


def test_walking_away_does_not_drag_the_other(game):
    left, right = game.fighters
    place(game, 70, at=180)                               # 왼쪽 벽에 닿기 전에 화면 폭에 걸리게
    spot = right.x
    run(game, 400, left=hold(4))
    assert right.x == spot and right.x - left.x == 188 * SUB


def test_fighters_turn_to_face_each_other_after_switching_sides(game):
    left, right = game.fighters
    left.x, right.x = right.x, left.x
    run(game, 1)
    assert (left.facing, right.facing) == (-1, 1)


# ── 맞기와 막기 ──

def test_light_hit_takes_four_health_once_and_fills_meters(game):
    left, right = game.fighters
    place(game, 20)
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: right.health < FULL)
    assert (right.health, right.state) == (FULL - 4, "hit_high")
    assert (left.meter, right.meter) == (4 * 150 // FULL, 4 * 100 // FULL)   # 최대 체력에 대한 피해 비율 ×1.5, ×1
    run(game, 40)
    assert right.health == FULL - 4                       # 같은 공격은 한 번만 맞는다


def test_attack_out_of_reach_misses(game):
    place(game, 40)
    game.step(tap(5, "main_light"), NEUTRAL)
    run(game, 20)
    assert game.fighters[1].health == FULL


def test_holding_back_blocks(game):
    left, right = game.fighters
    place(game, 20)
    game.step(tap(5, "main_light"), hold(4))
    until(game, lambda: right.state == "block_stand", right=hold(4))
    assert right.health == FULL
    assert (left.meter, right.meter) == (4 * 50 // FULL, 0)       # 막히면 비율 ×0.5


def test_low_attack_must_be_blocked_crouching(game, climate):
    left, right = game.fighters
    place(game, 14)                                        # 발끝 차기는 짧다
    run(game, 2, left=hold(2))
    game.step(tap(2, "sub_light"), hold(4))
    until(game, lambda: right.health < FULL or right.state.startswith("block"), right=hold(4))
    assert right.health == FULL - 3                       # 서서 막으면 맞는다

    again = Match(climate, climate, intro=False)
    place(again, 14)                                        # 발끝 차기는 짧다
    run(again, 2, left=hold(2))
    again.step(tap(2, "sub_light"), hold(1))
    until(again, lambda: again.fighters[1].state.startswith("block") or again.fighters[1].health < FULL,
          right=hold(1))
    assert (again.fighters[1].health, again.fighters[1].state) == (FULL, "block_crouch")


def test_jump_attack_must_be_blocked_standing(game, climate):
    def jump_in(defence: InputFrame) -> Match:
        fresh = Match(climate, climate, intro=False)
        place(fresh, 50)                                  # 점프는 57 도트를 간다
        run(fresh, 5, left=hold(9), right=defence)
        run(fresh, 12, right=defence)
        fresh.step(tap(5, "main_heavy"), defence)
        until(fresh, lambda: fresh.fighters[0].state != "air", right=defence)
        return fresh
    assert jump_in(hold(1)).fighters[1].health == FULL - 11  # 앉아 막으면 맞는다(뛰어 강 7 × 1.5, 손질 2묶음)
    assert jump_in(hold(4)).fighters[1].health == FULL


def test_same_tick_attacks_both_land(game):
    left, right = game.fighters
    place(game, 20)
    game.step(tap(5, "main_light"), tap(5, "main_light"))
    until(game, lambda: left.health < FULL or right.health < FULL)
    assert (left.health, right.health) == (FULL - 4, FULL - 4)


def test_hit_pushes_the_attacker_back_when_the_defender_is_cornered(game):
    left, right = game.fighters
    place(game, 20, at=STAGE_W - 18 - 20)
    start = left.x
    game.step(tap(5, "main_heavy"), NEUTRAL)
    until(game, lambda: right.health < FULL)
    run(game, 30)
    assert right.x == (STAGE_W - 18) * SUB and left.x < start


def _breeze_lands_while_idle(game: Match):
    """멀리서 쏜 회오리(↓↘→)가 맞아 화면이 잠깐 멈춘 순간(쏜 쪽은 이미 서 있다)."""
    left = game.fighters[0]
    place(game, 110, at=60)
    qcf(game)
    until(game, lambda: game.freeze > 0)
    assert left.state == "idle"
    return left


def test_button_pressed_during_the_hit_pause_comes_out_right_after(game):
    left = _breeze_lands_while_idle(game)
    game.step(tap(5, "main_heavy"), NEUTRAL)                   # 멈춘 틱에 누른다
    assert game.freeze > 0 and left.state == "idle"
    until(game, lambda: game.freeze == 0, left=hold(5, "main_heavy"))
    game.step(hold(5, "main_heavy"), NEUTRAL)
    assert (left.state, left.move.name) == ("attack", "stand_main_heavy")


def test_motion_started_during_the_hit_pause_still_counts(game):
    left = _breeze_lands_while_idle(game)
    game.step(hold(2), NEUTRAL)                           # 아래가 멈춘 틱에 들어갔다
    until(game, lambda: game.freeze == 0, left=hold(2))
    until(game, lambda: not game.projectiles, left=hold(2))
    game.step(hold(3), NEUTRAL)
    game.step(tap(6, "main_light"), NEUTRAL)
    assert left.move.name == "special_breeze_light"


def test_no_input_reaches_a_fighter_during_the_intro_or_after_the_end(climate):
    game = Match(climate, climate)
    run(game, 60, left=tap(5, "main_light"))                   # 등장 중에 누른 단추
    run(game, 40)
    assert game.phase == "fight" and game.fighters[0].state == "idle"


# ── 잡기 ──

def test_throw_cannot_be_blocked_and_knocks_down(game):
    left, right = game.fighters
    place(game, 14)
    game.step(tap(6, "main_heavy"), hold(4))
    assert left.move.name == "throw"
    until(game, lambda: right.state == "held", right=hold(4))
    assert (right.health, left.move.name) == (FULL - 12, "throw_toss")
    until(game, lambda: right.state == "fall")
    until(game, lambda: right.state == "idle")
    assert right.x > left.x + 30 * SUB                    # 앞으로 넘겨졌다


def test_forward_heavy_from_afar_is_not_a_throw(game):
    place(game, 30)
    game.step(tap(6, "main_heavy"), NEUTRAL)
    assert game.fighters[0].move.name == "stand_main_heavy"


def test_cannot_throw_someone_in_the_air(game):
    left, right = game.fighters
    place(game, 14)
    run(game, 3, right=hold(8))                           # 점프 준비 중에 잡기 시작
    game.step(tap(6, "main_heavy"), hold(8))
    run(game, 10, right=hold(5))
    assert right.health == FULL and left.move.name == "throw"      # 헛쳤다


# ── 탄 ──

def test_breeze_flies_hits_once_and_disappears(game):
    left, right = game.fighters
    qcf(game)
    assert left.move.name == "special_breeze_light"
    until(game, lambda: game.projectiles)
    shot = game.projectiles[0]
    first = shot.x
    run(game, 1)
    assert shot.x - first == 32                           # 가볍게: 2 도트/틱
    until(game, lambda: right.health < FULL)
    assert (right.health, game.projectiles) == (FULL - 8, [])


def test_blocked_breeze_chips_one(game):
    right = game.fighters[1]
    qcf(game)
    until(game, lambda: right.state == "block_stand", right=hold(4))
    assert right.health == FULL - 1


def test_only_one_breeze_on_screen(game):
    left = game.fighters[0]
    place(game, 180, at=20)
    qcf(game)
    until(game, lambda: game.projectiles and left.state == "idle")
    qcf(game)
    assert left.move.name == "stand_main_light"
    assert len(game.projectiles) == 1


def test_two_breezes_cancel_each_other(game):
    place(game, 120)
    for frame in (hold(2), hold(3), tap(6, "main_light")):
        game.step(frame, frame)
    until(game, lambda: len(game.projectiles) == 2)
    until(game, lambda: not game.projectiles)
    assert [fighter.health for fighter in game.fighters] == [FULL, FULL]


def test_super_freezes_the_screen_then_hits_four_times_and_knocks_down(game):
    left, right = game.fighters
    left.meter = 100
    place(game, 60)
    for frame in (hold(2), hold(3), hold(6), hold(2), hold(3), tap(6, "main_heavy")):
        game.step(frame, NEUTRAL)
    assert (left.move.name, game.freeze) == ("super", 36)    # 컷인 동안 36틱(겨루는 화면 초당 48틱에서 0.75초, 2026-11-18)
    spot, tick = right.x, left.move_tick
    run(game, 36, right=hold(6))
    assert (right.x, left.move_tick, game.freeze) == (spot, tick, 0)      # 멈춘 동안은 아무도 움직이지 않는다
    until(game, lambda: right.state == "fall")
    assert right.health == FULL - 24


# ── 넘어지기 ──

def test_hit_in_the_air_knocks_down_and_downed_fighter_cannot_be_hit(game):
    left, right = game.fighters
    place(game, 20)
    run(game, 28, right=hold(8))                          # 내려오는 길에 찌르기가 닿게 맞춘다
    game.step(tap(5, "main_heavy"), NEUTRAL)
    until(game, lambda: right.state == "fall")
    health = right.health
    until(game, lambda: right.state == "down")
    place(game, 16, at=right.x // SUB - 16)
    game.step(tap(2, "main_light"), NEUTRAL)
    run(game, 20)
    assert right.health == health


# ── 끝 ──

def test_knockout_ends_the_round(game):
    left, right = game.fighters
    place(game, 20)
    right.health = 4
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.phase == "over")
    assert (game.result, game.reason, right.state) == ("left", "ko", "exhausted")
    until(game, lambda: left.state == "win")
    spot = left.x
    run(game, 30, left=hold(6), right=tap(5, "main_light"))
    assert (left.x, left.state, right.state) == (spot, "win", "exhausted")      # 끝난 뒤에는 입력이 먹지 않는다


def test_double_knockout_is_a_draw(game):
    left, right = game.fighters
    place(game, 20)
    left.health = right.health = 4
    game.step(tap(5, "main_light"), tap(5, "main_light"))
    until(game, lambda: game.phase == "over")
    assert (game.result, game.reason) == ("draw", "ko")
    assert (left.state, right.state) == ("exhausted", "exhausted")


def test_the_clock_starts_from_the_round_time(climate):
    """판 시간은 45초다(60초에서 줄임, 사용자 결정 2026-11-17, 5단계 ① 과제 4: 대회 길이). 시계는 그 초에서 시작한다."""
    assert match_module.ROUND_TICKS == 45 * match_module.TICKS_PER_SECOND
    assert Match(climate, climate, intro=False).seconds_left() == 45


def test_round_time_defaults_follow_the_module_constant(climate, monkeypatch):
    """판 시간은 match.ROUND_TICKS 한 곳에서 정한다(5단계 ① 과제 2·4: 대회 흐름·3대3·균형 도구가 같은 값을 쓴다)."""
    from ministry_fighter.team import TeamBout
    monkeypatch.setattr(match_module, "ROUND_TICKS", 2700)
    assert Match(climate, climate, intro=False).round_ticks == 2700
    bout = TeamBout({"climate": climate}, (("climate",) * 3, ("climate",) * 3))
    assert bout.match.round_ticks == 2700
    assert Match(climate, climate, intro=False, round_ticks=120).round_ticks == 120


def test_time_up_goes_to_the_healthier_side(climate):
    game = Match(climate, climate, intro=False, round_ticks=120)
    game.fighters[1].health = 50
    assert game.seconds_left() == 2
    run(game, 61)
    assert (game.phase, game.seconds_left()) == ("fight", 1)
    run(game, 59)
    assert (game.phase, game.result, game.reason, game.seconds_left()) == ("over", "left", "time", 0)


def test_time_up_with_equal_health_is_a_draw(climate):
    game = Match(climate, climate, intro=False, round_ticks=30)
    run(game, 30)
    assert (game.phase, game.result, game.reason) == ("over", "draw", "time")


@pytest.mark.parametrize("health, expected", [((120, 279), "left"), ((120, 310), "draw"), ((60, 186), "right")])
def test_time_up_is_judged_by_the_share_of_health_left(climate, health, expected):
    """진화 보스 설계 7절: 시간 끝은 남은 체력을 최대 체력으로 나눈 비율로 가린다(보스 체력이 보통의 2.6배라도 공평하게).
    기후부 120/144(5/6) 대 체력 372인 상대 279/372(3/4)는 왼쪽이 이긴다(절대값이면 오른쪽). 손질 2묶음에서 144·372로."""
    big = replace(climate, stats=replace(climate.stats, health=372))
    game = Match(climate, big, intro=False, round_ticks=30)
    game.fighters[0].health, game.fighters[1].health = health
    run(game, 30)
    assert (game.phase, game.result, game.reason) == ("over", expected, "time")


def test_intro_plays_before_the_fight_and_the_clock_waits(climate):
    game = Match(climate, climate)
    spot = game.fighters[0].x
    run(game, 89, left=hold(6))
    assert (game.phase, game.fighters[0].x, game.seconds_left()) == ("intro", spot, ROUND_SECONDS)
    run(game, 2, left=hold(6))
    assert game.phase == "fight" and game.fighters[0].x > spot


# ── 되풀이 ──

def _scripted(seed: int):
    """정해진 순서의 입력(난수 모듈 없이)."""
    state = seed
    while True:
        state = (state * 1103515245 + 12345) % (1 << 31)
        direction = (5, 5, 6, 4, 2, 8, 3, 1, 9)[(state >> 8) % 9]
        light, heavy = (state >> 16) % 11 == 0, (state >> 20) % 13 == 0
        yield inputs.tap(direction, *(name for name, on in (("main_light", light), ("main_heavy", heavy)) if on))


def test_same_inputs_give_the_same_match_every_tick(climate):
    def play() -> list:
        game, left, right = Match(climate, climate, intro=False), _scripted(7), _scripted(99)
        shots = []
        for _ in range(600):
            game.step(next(left), next(right))
            shots.append(game.snapshot())
        return shots
    first, second = play(), play()
    assert first == second
    assert len({shot[1:] for shot in first}) > 300        # 실제로 많은 일이 일어났다


# ── 연습 상대 ──

def test_dummy_stand_and_crouch(game):
    assert controllers.Dummy("stand").frame(game, 1) == InputFrame()
    assert controllers.Dummy("crouch").frame(game, 1).direction == 2


def test_dummy_block_blocks_high_and_low(game, climate):
    dummy = controllers.Dummy("block")
    left, right = game.fighters
    place(game, 18)
    run(game, 2, left=hold(2))
    game.step(tap(2, "main_light"), dummy.frame(game, 1))
    for _ in range(30):
        game.step(NEUTRAL, dummy.frame(game, 1))
    assert right.health == FULL
    fresh = Match(climate, climate, intro=False)
    place(fresh, 50)
    for frame in [hold(9)] * 5 + [hold(5)] * 12 + [tap(5, "main_heavy")] + [hold(5)] * 30:
        fresh.step(frame, dummy.frame(fresh, 1))
    assert fresh.fighters[1].health == FULL


def test_dummy_jump_keeps_jumping(game):
    dummy = controllers.Dummy("jump")
    states = set()
    for _ in range(120):
        game.step(NEUTRAL, dummy.frame(game, 1))
        states.add(game.fighters[1].state)
    assert {"air", "land"} <= states


def test_dummy_attack_cycles_the_four_buttons_and_the_breeze(game):
    dummy = controllers.Dummy("attack")
    place(game, 150, at=40)
    used = []
    for _ in range(450):
        game.step(NEUTRAL, dummy.frame(game, 1))
        move = game.fighters[1].move
        if move is not None and (not used or used[-1] != move.name):
            used.append(move.name)
    assert used == ["stand_main_light", "stand_main_heavy", "stand_sub_light", "stand_sub_heavy",
                    "special_breeze_light"]


def test_unknown_dummy_kind_is_rejected():
    with pytest.raises(ValueError):
        controllers.Dummy("fly")


@pytest.mark.parametrize("module", [match_module, controllers])
def test_rules_do_not_use_qt_or_random(module):
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "PySide6" not in names and "random" not in names

# ── 이어 넣기 ──

def test_cancelled_special_combos_while_the_defender_is_still_reeling(climate):
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    place(game, 22)
    game.step(tap(5, "main_heavy"), NEUTRAL)
    until(game, lambda: right.health < FULL)
    until(game, lambda: game.freeze == 0)
    for frame in (hold(2), hold(1), tap(4, "main_light")):
        game.step(frame, NEUTRAL)
    assert left.move.name == "special_spin_light"
    states = set()
    for _ in range(40):
        if right.health < FULL - 14:                              # 첫 강 기본기 14(손질 2묶음)
            break
        states.add(right.state)
        game.step(NEUTRAL, NEUTRAL)
    assert right.health < FULL - 14 and states == {"hit_high"}        # 서기로 돌아오기 전에 다시 맞았다


def test_blocked_normal_can_be_cancelled_too(climate):
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    place(game, 22)
    game.step(tap(5, "main_heavy"), hold(4))
    until(game, lambda: right.state == "block_stand", right=hold(4))
    until(game, lambda: game.freeze == 0, right=hold(4))
    for frame in (hold(2), hold(1), tap(4, "main_light")):
        game.step(frame, hold(4))
    assert left.move.name == "special_spin_light" and right.health == FULL


def test_command_finished_during_the_hit_pause_cancels_on_the_first_free_tick(climate):
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    place(game, 22)
    game.step(tap(5, "main_heavy"), NEUTRAL)
    until(game, lambda: right.health < FULL)
    assert game.freeze == 4
    for frame in (hold(2), hold(1), tap(4, "main_light")):      # 멈춘 틱에 넣는다
        game.step(frame, NEUTRAL)
    assert left.move.name == "stand_main_heavy"
    until(game, lambda: game.freeze == 0)
    game.step(NEUTRAL, NEUTRAL)
    assert left.move.name == "special_spin_light"

# ── 달리기 ──

def test_running_stops_at_the_wall_and_at_the_other_fighter(climate):
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    place(game, 60, at=200)
    for frame in (hold(6), hold(5)):
        game.step(frame, NEUTRAL)
    run(game, 200, left=hold(6))
    assert left.state == "run"
    assert right.x == (STAGE_W - 18) * SUB and left.x == right.x - 14 * SUB      # 밀고 가도 벽을 넘지 않는다

# ── 강화판 ──

def test_enhanced_breeze_hits_twice_and_shows_a_spark(climate):
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    place(game, 40)
    left.meter = 50
    for frame in (hold(2), hold(3), inputs.tap(6, "main_light", "main_heavy")):
        game.step(frame, NEUTRAL)
    assert left.move.name == "special_breeze_ex"
    assert [effect.name for effect in game.effects] == ["ex_spark"]
    run(game, 120)
    assert right.health == FULL - 16 and right.state == "idle"         # 8 + 8(6 × 1.25, 손질 2묶음), 넘어뜨리지 않는다

# ── 자리 대칭 ──

def _varied(seed: int):
    """방향을 몇 틱씩 쥐고 네 단추를 섞어 누르는 입력(걷기·달리기·빠지기·점프·기본기·특수기가 고루 나온다)."""
    state = seed
    while True:
        state = (state * 1103515245 + 12345) % (1 << 31)
        pick, span = (state >> 8) % 14, 1 + (state >> 13) % 6
        if pick >= 12:                                    # 두 번 누르기: 앞 앞(달리기) 또는 뒤 뒤(빠지기)
            side = 6 if pick == 12 else 4
            steps = [side, side, 5, 5] + [side] * span
        else:
            steps = [(5, 6, 6, 4, 4, 2, 8, 3, 1, 9, 5, 6)[pick]] * span
        for direction in steps:
            state = (state * 1103515245 + 12345) % (1 << 31)
            buttons = [name for shift, name, every in ((14, "main_light", 23), (17, "main_heavy", 29),
                                                       (20, "sub_light", 31), (23, "sub_heavy", 37))
                       if (state >> shift) % every == 0]
            yield inputs.tap(direction, *buttons)


def _seen(fighter, mirrored: bool) -> tuple:
    x, facing = (STAGE_W * SUB - fighter.x, -fighter.facing) if mirrored else (fighter.x, fighter.facing)
    return (x, fighter.y, facing, fighter.health, fighter.meter, fighter.state,
            fighter.move.name if fighter.move is not None else None, fighter.move_tick)


def _mirror_start(one: Match, other: Match, start: str, health: int) -> None:
    """one을 start 자리에 세우고 other를 그 거울로 세운다. one의 왼쪽 사람(= other의 오른쪽 사람)의 체력을 health로."""
    wall = match_module.WALL
    if start == "left_wall":
        place(one, 30, at=wall)
    elif start == "right_wall":
        place(one, 30, at=STAGE_W - wall - 30)
    a, b = one.fighters
    other.fighters[0].x, other.fighters[1].x = STAGE_W * SUB - b.x, STAGE_W * SUB - a.x
    a.health = other.fighters[1].health = health


@pytest.mark.parametrize("health", [FULL, 37])
@pytest.mark.parametrize("start", ["middle", "left_wall", "right_wall"])
@pytest.mark.parametrize("seeds", [(7, 99), (3, 4), (2026, 11), (51, 13), (8, 800)])
def test_swapping_sides_gives_the_mirror_result(climate, seeds, start, health):
    """두 사람의 입력을 맞바꾸면 결과가 정확히 거울이다(왼쪽·오른쪽 자리에 유리함이 없다). 벽 앞·체력이 다른 판에서도."""
    one, other = Match(climate, climate, intro=False), Match(climate, climate, intro=False)
    _mirror_start(one, other, start, health)
    for fighter in one.fighters + other.fighters:
        fighter.meter = 60                                # 강화판도 나오게
    first, second = _varied(seeds[0]), _varied(seeds[1])
    busy = set()
    for tick in range(600):
        a, b = next(first), next(second)
        one.step(a, b)
        other.step(b, a)
        assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), tick
        assert _seen(one.fighters[1], False) == _seen(other.fighters[0], True), tick
        assert (one.phase, one.freeze) == (other.phase, other.freeze), tick
        busy.update(fighter.state for fighter in one.fighters)
    assert "attack" in busy                               # 실제로 서로 쳤다
    if (start, health) == ("middle", FULL):                # 체력이 적거나 벽 앞이면 판이 일찍 끝나기도 한다
        assert "air" in busy and busy & {"run", "backstep"}


def test_trading_hits_at_either_wall_ends_mirrored(climate):
    """벽에 몰린 채 같은 틱에 서로 맞히면 어느 쪽 벽이든 결과가 거울이다(벽 앞 되밀림을 처리하는 순서와 무관)."""
    wall = match_module.WALL
    one, other = Match(climate, climate, intro=False), Match(climate, climate, intro=False)
    place(one, 16, at=wall)                                # 왼쪽 사람이 왼쪽 벽에 붙었다
    place(other, 16, at=STAGE_W - wall - 16)               # 오른쪽 사람이 오른쪽 벽에 붙었다
    stand, low = tap(5, "main_light"), tap(2, "main_light")     # 둘 다 4틱째에 닿고 밀림이 6·5로 다르다
    one.step(stand, low)
    other.step(low, stand)
    for tick in range(40):
        assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), tick
        assert _seen(one.fighters[1], False) == _seen(other.fighters[0], True), tick
        one.step(NEUTRAL, NEUTRAL)
        other.step(NEUTRAL, NEUTRAL)
    assert all(fighter.health < FULL for fighter in one.fighters)       # 실제로 서로 맞았다


@pytest.mark.parametrize("facings", [(1, 1), (-1, -1), (1, -1), (-1, 1)])
def test_fighters_on_the_same_spot_are_parted_by_where_they_were(climate, facings):
    """x가 같아지면 이 틱에 움직이기 전의 순서대로 갈라 놓는다(왼쪽 자리의 보는 쪽으로 정하지 않는다)."""
    for before, left_first in (((1500, 1700), True), ((1700, 1500), False)):
        game = Match(climate, climate, intro=False)
        a, b = game.fighters
        a.x = b.x = 1600
        a.facing, b.facing = facings
        game._keep_apart(before)
        assert (a.x < b.x) == left_first, before


@pytest.mark.parametrize("facing", [1, -1])
@pytest.mark.parametrize("higher", [0, 1])
def test_stacked_fighters_part_toward_the_middle_from_either_wall(climate, defense, facing, higher):
    """벽에서 위에서 내려와 같은 자리에 겹치고 보는 쪽도 같으면, 높이 뜬 쪽이 무대 가운데 쪽으로 간다(어느 벽이든 같게)."""
    for left_wall in (True, False):
        game = Match(climate, defense, intro=False)
        a, b = game.fighters
        x = match_module.WALL * SUB if left_wall else (STAGE_W - match_module.WALL) * SUB
        a.x = b.x = x
        a.facing = b.facing = facing
        game.fighters[higher].y = 300
        game._keep_apart((x, x))
        middle = 1 if left_wall else -1
        top, bottom = game.fighters[higher], game.fighters[1 - higher]
        assert (top.x - bottom.x) * middle > 0, (left_wall, facing, higher)


def test_odd_overlap_is_split_evenly(climate):
    """겹친 거리가 홀수여도 한쪽이 더 밀리지 않는다(1/16 도트를 올려 양쪽에 똑같이)."""
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    left.x, right.x = 2400, 2400 + 14 * SUB - 3
    game.step(NEUTRAL, NEUTRAL)
    assert (2400 - left.x, right.x - (2400 + 14 * SUB - 3)) == (2, 2)


def test_odd_overstretch_is_pulled_back_evenly(climate):
    game = Match(climate, climate, intro=False)
    left, right = game.fighters
    start = 1000
    far = start + 188 * SUB + 1                           # 이미 1/16 도트 더 벌어져 있다
    left.x, right.x = start, far
    game.step(hold(4), hold(4))                           # 둘 다 16씩 더 물러난다 → 33 넘침
    assert (left.x - start, far - right.x) == (1, 1)


@pytest.mark.parametrize("thrower", [0, 1])
def test_strike_beats_a_throw_on_the_same_tick_from_either_side(climate, thrower):
    game = Match(climate, climate, intro=False)
    place(game, 16)
    grab, kick = tap(6, "main_heavy"), tap(5, "sub_light")       # 둘 다 3틱 뒤에 닿는다
    game.step(*((grab, kick) if thrower == 0 else (kick, grab)))
    run(game, 3)
    grabber, kicker = game.fighters[thrower], game.fighters[1 - thrower]
    assert (grabber.health, grabber.state) == (FULL - 3, "hit_high")
    assert (kicker.health, kicker.state) == (FULL, "attack")


def test_two_throws_on_the_same_tick_still_break_each_other(climate):
    game = Match(climate, climate, intro=False)
    place(game, 16)
    game.step(tap(6, "main_heavy"), tap(6, "main_heavy"))
    run(game, 6)
    assert [fighter.health for fighter in game.fighters] == [FULL, FULL]
    assert all(fighter.state not in ("held", "fall") for fighter in game.fighters)


# ── 국방부(맨몸형) ──

def _command(game: Match, frames, right: InputFrame = NEUTRAL) -> None:
    for frame in frames:
        game.step(frame, right)


@pytest.mark.parametrize("guard, blocked", [(1, False), (4, True)])
def test_defense_axe_kick_beats_a_crouching_block_but_not_a_standing_one(climate, defense, guard, blocked):
    """철통 경계(↓↙← + 강)는 서서만 막힌다(앉아 막기를 위에서 깬다)."""
    game = Match(defense, climate, intro=False)
    left, right = game.fighters
    place(game, 22, at=STAGE_W - match_module.WALL - 22)   # 막는 쪽은 벽에 등을 대고 있다(뒤로 걸어 빠지지 않게)
    _command(game, (hold(2), hold(1), tap(4, "main_heavy")), hold(guard))
    assert left.move.name == "special_axe_heavy"
    until(game, lambda: right.health < FULL, limit=60, right=hold(guard))
    hit = defense.moves["special_axe_heavy"].hits[0]
    assert right.health == FULL - (hit.chip if blocked else hit.damage)


def test_defense_knee_is_invulnerable_at_the_start(defense, climate):
    """기상 나팔(→↓→ + 약)은 처음 몇 틱 맞지 않는다."""
    game = Match(defense, climate, intro=False)
    left = game.fighters[0]
    place(game, 60)
    rise(game, "main_light")
    move = left.move
    assert move.name == "special_knee_light" and move.invulnerable == (0, 4)
    seen = []
    while left.move is move and left.move_tick <= 6:
        seen.append((left.move_tick, left.hurtbox() is None))
        game.step(NEUTRAL, NEUTRAL)
    assert all(hidden == (tick <= 4) for tick, hidden in seen) and len(seen) >= 6


def test_defense_rush_moves_forward_and_hits_twice(defense, climate):
    """5분 대기(↓↘→ + 약)는 달려 나가며 두 번 지른다."""
    game = Match(defense, climate, intro=False)
    left, right = game.fighters
    place(game, 24)
    start = left.x
    _command(game, (hold(2), hold(3), tap(6, "main_light")))
    assert left.move.name == "special_rush_light"
    run(game, 40)
    hits = defense.moves["special_rush_light"].hits
    assert len(hits) == 2 and right.health == FULL - sum(hit.damage for hit in hits)
    assert (left.x - start) // SUB >= 15


def test_defense_super_hits_five_times_and_knocks_down(defense, climate):
    """마지막 구호는 생략(필살기): 무적으로 시작해 돌진하며 네 번 치고, 끝난 줄 알았는데 한 번 더 치고 넘어뜨린다."""
    game = Match(defense, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 30)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super" and left.meter == 0
    until(game, lambda: right.state in ("fall", "down"), limit=200)
    assert right.health == FULL - 4 * 4 - 8


@pytest.mark.parametrize("seeds", [(7, 99), (3, 4), (2026, 11)])
def test_swapping_sides_with_two_different_characters_gives_the_mirror_result(climate, defense, seeds):
    """기후부 대 국방부와 국방부 대 기후부에 입력을 맞바꿔 넣으면 결과가 거울이다."""
    one, other = Match(climate, defense, intro=False), Match(defense, climate, intro=False)
    for fighter in one.fighters + other.fighters:
        fighter.meter = 60
    first, second = _varied(seeds[0]), _varied(seeds[1])
    for tick in range(600):
        a, b = next(first), next(second)
        one.step(a, b)
        other.step(b, a)
        assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), tick
        assert _seen(one.fighters[1], False) == _seen(other.fighters[0], True), tick


def test_make_opponent_gives_a_dummy_or_a_computer():
    from ministry_fighter import cpu
    assert controllers.OPPONENTS == controllers.KINDS + ("cpu",)
    assert isinstance(controllers.make_opponent("block"), controllers.Dummy)
    computer = controllers.make_opponent("cpu", "hard")
    assert isinstance(computer, cpu.Cpu) and computer.level == "hard"
    with pytest.raises(ValueError):
        controllers.make_opponent("fly")


def test_knockdown_trade_at_either_wall_ends_mirrored(climate, defense):
    """벽에 몰린 쪽의 넘어뜨리는 기본기와 상대의 타격이 같은 틱에 닿아도 어느 쪽 벽이든 거울이다.

    되밀림을 받을지는 아무도 맞기 전의 자세로 정한다(맞아서 넘어진 공격자가 한쪽 벽에서만 미끄러지지 않게).
    """
    wall = match_module.WALL
    traded = 0
    for cornered, sweep in ((defense, "crouch_sub_heavy"), (climate, "crouch_main_heavy")):
        for attacker in (climate, defense):
            for poke in ("stand_main_light", "crouch_main_light", "stand_sub_light"):
                for gap in (16, 20):
                    for delay in range(-6, 7):
                        one, other = Match(cornered, attacker, intro=False), Match(attacker, cornered, intro=False)
                        one.fighters[0].x, one.fighters[1].x = wall * SUB, (wall + gap) * SUB
                        other.fighters[1].x, other.fighters[0].x = (STAGE_W - wall) * SUB, (STAGE_W - wall - gap) * SUB
                        both_hit = False
                        for tick in range(50):
                            low = tap(2, sweep.split("_", 1)[1]) if tick == max(0, -delay) else NEUTRAL
                            jab = tap(2 if poke.startswith("crouch") else 5, poke.split("_", 1)[1])                                 if tick == max(0, delay) else NEUTRAL
                            before = [f.health for f in one.fighters]
                            one.step(low, jab)
                            other.step(jab, low)
                            both_hit |= all(f.health < h for f, h in zip(one.fighters, before))
                            assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), (sweep, poke, gap, delay, tick)
                            assert _seen(one.fighters[1], False) == _seen(other.fighters[0], True), (sweep, poke, gap, delay, tick)
                        traded += both_hit
    assert traded > 0                                         # 실제로 같은 틱에 서로 맞힌 경우가 있었다


# ── 기력은 최대 체력에 대한 비율(3단계: 체력 300) ──

def _sized(character, health):
    return replace(character, stats=replace(character.stats, health=health))


@pytest.mark.parametrize("health, damage", [(100, 4), (300, 12)])
def test_reward_is_a_share_of_the_defenders_health(climate, health, damage):
    """체력이 100이든 300이든 최대 체력의 4%를 맞히면 공격자 6·맞은 쪽 4, 막히면 공격자 2만 번다."""
    sized = _sized(climate, health)
    hit = Match(sized, sized, intro=False)
    hit._reward(*hit.fighters, damage, False)
    assert [fighter.meter for fighter in hit.fighters] == [6, 4]
    blocked = Match(sized, sized, intro=False)
    blocked._reward(*blocked.fighters, damage, True)
    assert [fighter.meter for fighter in blocked.fighters] == [2, 0]


def test_small_hits_add_up_to_the_same_meter(climate):
    """체력 300에서 피해 4를 세 번 맞혀도 피해 12 한 번과 같은 기력이다(나머지를 버리지 않는다)."""
    sized = _sized(climate, 300)
    hits, blocks = Match(sized, sized, intro=False), Match(sized, sized, intro=False)
    for _ in range(3):
        hits._reward(*hits.fighters, 4, False)
        blocks._reward(*blocks.fighters, 4, True)
    assert [fighter.meter for fighter in hits.fighters] == [6, 4]
    assert [fighter.meter for fighter in blocks.fighters] == [2, 0]


@pytest.mark.parametrize("button, at_least", [("main_light", 8), ("main_heavy", 14)])
def test_defense_knee_springs_forward_as_it_rises(defense, climate, button, at_least):
    """기상 나팔은 엎드렸다 벌떡 일어나며 앞으로 솟는다(3단계: 무릎만으로는 제자리에서 뛰는 상대에게 닿지 않았다)."""
    game = Match(defense, climate, intro=False)
    left = game.fighters[0]
    place(game, 90)
    start = left.x
    pressed = frozenset({button})                          # 국방부는 →↓→ + 강이 올려치기라, 강 판은 휴대폰 바로 기술 누름으로 낸다
    game.step(InputFrame(5, pressed, pressed, "charge_up"), NEUTRAL)
    assert left.move.name == "special_knee_" + ("light" if button == "main_light" else "heavy")
    run(game, 30)
    assert (left.x - start) // SUB >= at_least


@pytest.mark.parametrize("button", ["main_light", "main_heavy"])
def test_a_blocked_rush_lets_the_defender_move_first(defense, climate, button):
    """막힌 5분 대기는 막은 쪽이 3틱 이상 먼저 움직인다(3단계: 막혀도 손해가 없던 돌진이 국방부를 넘치게 세게 했다)."""
    game = Match(defense, climate, intro=False)
    place(game, 24, at=120)
    _command(game, (hold(2), hold(3), tap(6, button)), hold(4))
    rusher, blocker = game.fighters
    assert rusher.move.name.startswith("special_rush")
    blocked, rusher_free, blocker_free = False, None, None
    for tick in range(80):
        game.step(NEUTRAL, hold(4))
        blocked |= blocker.state.startswith("block")
        if blocked and rusher_free is None and rusher.actionable():
            rusher_free = tick
        if blocked and blocker_free is None and blocker.actionable():
            blocker_free = tick
    assert blocked and rusher_free - blocker_free >= 3, (rusher_free, blocker_free)


# ── 3대3에서 이어 싸우기(3단계): 시작 체력·기력, 새로 나온 사람만 등장 ──

def test_starting_health_meter_and_one_sided_intro(climate, defense):
    game = Match(climate, defense, health=(120, None), meter=(40, 0), intro=(False, True))
    left, right = game.fighters
    assert (left.health, right.health, left.meter, right.meter) == (120, defense.stats.health, 40, 0)
    assert game.phase == "intro" and left.state == "idle" and right.state == "intro"
    for _ in range(200):
        if game.phase != "intro":
            break
        game.step(NEUTRAL, NEUTRAL)
    assert game.phase == "fight" and left.health == 120          # 등장하는 동안 서 있었다


# ── 연습 방(3단계): 판이 끝나지 않고, 체력은 1 밑으로 내려가지 않고, 조용한 1초 뒤 가득 찬다 ──

def test_practice_never_ends_and_keeps_one_health(climate):
    from ministry_fighter.cpu import Cpu
    from tools.dev_ministry_fighter_balance import SeededDice
    game, attacker, hit_ticks = Match(climate, climate, practice=True), Cpu("hard", SeededDice(3)), 0
    for _ in range(70 * 60):
        game.fighters[0].health = 1                      # 늘 한 대면 쓰러질 체력
        game.step(NEUTRAL, attacker.frame(game, 1))
        hit_ticks += game.fighters[0].state in ("hit_high", "hit_low", "fall", "held")
        assert game.phase != "over" and game.fighters[0].health >= 1
    assert hit_ticks > 0 and (game.result, game.seconds_left()) == (None, None)


def test_practice_refills_after_a_calm_second(climate):
    game = Match(climate, climate, practice=True, intro=False)
    me, dummy = game.fighters
    me.health, dummy.health, me.meter, dummy.meter = 100, 50, 0, 10
    run(game, 1)                                           # 깎인 것을 본 틱부터 센다
    run(game, match_module.PRACTICE_REFILL - 1)
    assert (me.health, dummy.health, me.meter) == (100, 50, 0)
    run(game, 1)
    assert (me.health, dummy.health, me.meter, dummy.meter) == (FULL, FULL, 100, 10)   # 상대 기력은 그대로


def test_practice_does_not_refill_while_someone_is_busy(climate):
    game = Match(climate, climate, practice=True, intro=False)
    me = game.fighters[0]
    me.health = 100
    run(game, 1, hold(2))                                   # 앉아 있는 것은 움직일 수 있는 자세다
    run(game, match_module.PRACTICE_REFILL, hold(2))
    assert me.health == FULL
    me.health = 100
    run(game, 1)
    run(game, match_module.PRACTICE_REFILL - 2)
    game.step(hold(8), NEUTRAL)                            # 뛰어오른 동안은 차지 않는다
    run(game, 3)
    assert me.health == 100 and me.state in ("prejump", "air")


def test_a_normal_round_still_ends_and_counts_down(climate):
    game = Match(climate, climate, intro=False)
    assert game.seconds_left() == ROUND_SECONDS and not game.practice


# ── 4단계: 붙잡기 특수기(커맨드로 내는 잡기) ──

import ministry_fighter_variants as variants  # noqa: E402  (시험용 합성 캐릭터)

QCF_LIGHT = (hold(2), hold(3), tap(6, "main_light"))                # ↓↘→ + 손 약


def _grab_game(defense, climate, gap: int = 20) -> Match:
    game = Match(variants.grabber(defense), climate, intro=False)
    place(game, gap)
    return game


def _steps_held(game: Match, fighter, right: InputFrame = NEUTRAL) -> int:
    """fighter가 붙들려 있는 동안 진행한 틱 수(화면이 멈춘 틱은 세지 않는다)."""
    ticks = 0
    while fighter.state == "held":
        frozen = game.freeze > 0
        game.step(NEUTRAL, right)
        ticks += not frozen
    return ticks


def test_command_grab_takes_an_opponent_holding_block(defense, climate):
    """설계 4절: 붙잡기 특수기는 막을 수 없고, 막기 자세로 서 있기만 한 상대는 잡힌다."""
    game = _grab_game(defense, climate)
    left, right = game.fighters
    _command(game, QCF_LIGHT, hold(4))
    assert left.move.name == "special_rush_light"
    until(game, lambda: right.state == "held", limit=6, right=hold(4))
    assert (right.health, left.move.name) == (FULL - variants.GRAB_DAMAGE, "throw_toss")
    assert _steps_held(game, right, hold(4)) == variants.GRAB_HOLD
    assert right.state == "fall"


@pytest.mark.parametrize("busy", ["jumping", "blockstun", "getting_up"])
def test_command_grab_misses_an_opponent_it_may_not_take(defense, climate, busy):
    """뛰고 있거나, 막은 직후의 경직 중이거나, 일어서는 상대는 잡지 못한다(헛잡으면 끝까지 빈틈)."""
    game = _grab_game(defense, climate)
    left, right = game.fighters
    other = hold(8) if busy == "jumping" else NEUTRAL
    if busy == "jumping":
        run(game, climate.stats.prejump + 1, right=other)            # 이미 떠 있다
    _command(game, QCF_LIGHT, other)
    if busy == "blockstun":
        blow = replace(climate.moves["stand_main_light"].hits[0], chip=0, blockstun=30, push=0)
        right.take_hit(blow, blocked=True, toward=1)
    elif busy == "getting_up":
        right.state, right.state_tick = "getup", 0
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, other)
        seen.add(right.state)
    assert "held" not in seen and right.health == FULL
    assert left.move is None                                          # 넘기기 없이 헛잡기가 끝까지 갔다


def test_command_grab_loses_to_a_strike_on_the_same_tick(defense, climate):
    game = _grab_game(defense, climate, gap=16)
    left, right = game.fighters
    _command(game, QCF_LIGHT[:2])
    game.step(QCF_LIGHT[2], tap(5, "sub_light"))                      # 둘 다 3틱 뒤에 닿는다
    assert left.move.name == "special_rush_light"
    run(game, 3)
    assert left.state == "hit_high" and right.state == "attack" and right.health == FULL


def test_command_grab_that_finishes_the_round_leaves_the_loser_exhausted(defense, climate):
    """검토 초점 3: 붙잡기로 판이 끝나면 진 쪽은 붙들렸다 넘어진 뒤 지쳐 주저앉는다."""
    game = _grab_game(defense, climate)
    left, right = game.fighters
    right.health = 10
    _command(game, QCF_LIGHT, hold(4))
    until(game, lambda: game.phase == "over", limit=30, right=hold(4))
    assert (game.result, game.reason, right.health) == ("left", "ko", 0)
    until(game, lambda: right.state == "exhausted", limit=200)


def _grab_script():
    """다가가 ↓↘→ + 약으로 잡고 기다리기를 되풀이한다."""
    while True:
        yield from [hold(6)] * 12 + list(QCF_LIGHT) + [NEUTRAL] * 30


@pytest.mark.parametrize("seed", [7, 3, 51])                         # 상대가 늘 피하는 씨앗(2026)은 잡기가 나오지 않는다
def test_swapping_sides_with_a_command_grab_gives_the_mirror_result(defense, climate, seed):
    grab = variants.grabber(defense)
    one, other = Match(grab, climate, intro=False), Match(climate, grab, intro=False)
    first, second = _grab_script(), _varied(seed)
    seen = set()
    for tick in range(600):
        a, b = next(first), next(second)
        one.step(a, b)
        other.step(b, a)
        assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), tick
        assert _seen(one.fighters[1], False) == _seen(other.fighters[0], True), tick
        seen.add(one.fighters[1].state)
    assert "held" in seen                                             # 실제로 잡았다


# ── 4단계: 받아넘기기(받는 창 안의 타격을 붙들고 되받아치기) ──

QCB_LIGHT = (hold(2), hold(1), tap(4, "main_light"))                # ↓↙← + 약(자기가 보는 쪽 기준)


def _both(game: Match, lefts, rights) -> None:
    """두 사람의 입력 목록을 한 틱씩 나란히 넣는다(짧은 쪽은 손을 뗀다)."""
    for index in range(max(len(lefts), len(rights))):
        game.step(lefts[index] if index < len(lefts) else NEUTRAL, rights[index] if index < len(rights) else NEUTRAL)


def _counter_game(attacker, climate, gap: int = 24) -> Match:
    game = Match(attacker, variants.counterer(climate), intro=False)
    place(game, gap)
    return game


def test_counter_catches_a_standing_strike_in_its_window(climate):
    """설계 4절: 받는 창 안에 상대 타격이 닿으면 피해 없이 받고, 공격자는 잡힌 것처럼 붙들렸다 넘어진다."""
    game = _counter_game(climate, climate)
    left, right = game.fighters
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)   # 받는 자세와 서서 장비 강이 같은 틱에 시작
    assert (left.move.name, right.move.name) == ("stand_main_heavy", "special_spin_light")
    until(game, lambda: left.state == "held", limit=20)
    assert (left.health, right.health, right.move.name) == (FULL - variants.COUNTER_DAMAGE, FULL, "throw_toss")
    assert any(effect.name == "block_puff" for effect in game.effects) and game.freeze > 0
    assert _steps_held(game, left) == variants.COUNTER_HOLD
    assert left.state == "fall"


def test_counter_outside_its_window_is_hit(climate):
    game = _counter_game(climate, climate)
    left, right = game.fighters
    _both(game, (), QCB_LIGHT)
    reach = climate.moves["stand_main_heavy"].hits[0].active[0]
    until(game, lambda: right.move_tick >= variants.COUNTER_WINDOW[1] + 1 - reach, limit=30)
    game.step(tap(5, "main_heavy"), NEUTRAL)                          # 창이 닫힌 뒤에 닿는다
    until(game, lambda: right.health < FULL, limit=30)
    assert right.state == "hit_high" and left.state != "held"


def test_counter_records_who_caught_for_drawing(climate):
    """받은 순간(틱·받은 사람·x)을 그리기용으로 적는다(받아넘기기 표시 설계 4절, hud의 '회수!'). 규칙에는 쓰지 않는다."""
    game = _counter_game(climate, climate)
    left, right = game.fighters
    assert game.caught is None
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    until(game, lambda: left.state == "held", limit=20)
    assert game.caught == (game.tick, 1, right.x // SUB)


@pytest.mark.parametrize("kind", ["shot", "throw", "grab"])
def test_counter_does_not_catch_projectiles_or_throws(climate, defense, kind):
    """검토 초점 1: 날아오는 기술·잡기·붙잡기는 받지 못한다(받는 자세는 잡힌다)."""
    attacker = variants.grabber(defense) if kind == "grab" else climate
    game = _counter_game(attacker, climate, gap=60 if kind == "shot" else 14)
    left, right = game.fighters
    if kind == "shot":
        _both(game, (hold(2), hold(3), tap(6, "main_light")), ())     # 바람도 출근한다(약)
        until(game, lambda: game.projectiles, limit=30)
        shot = game.projectiles[0]
        until(game, lambda: abs(shot.x - right.x) <= 12 * shot.spec.speed, limit=60)
    _both(game, (), QCB_LIGHT)
    until(game, right.catching, limit=10)
    if kind == "throw":
        game.step(tap(6, "main_heavy"), NEUTRAL)
    elif kind == "grab":
        _both(game, QCF_LIGHT, ())
    caught_while_open = False
    for _ in range(60):
        was_open = right.catching()
        game.step(NEUTRAL, NEUTRAL)
        if right.health < FULL:
            caught_while_open = was_open
            break
    assert caught_while_open                                          # 창이 열린 채 맞거나 잡혔다
    assert left.state != "held"


def test_a_shot_ends_the_counter_glow(climate):
    """검토 초점 1: 탄은 받지 못한다. 빛나는 받는 자세가 탄에 맞으면 빛이 바로 꺼진다(받는 중이라고 거짓 안내하지 않게)."""
    game = _counter_game(climate, climate, gap=60)
    left, right = game.fighters
    _both(game, (hold(2), hold(3), tap(6, "main_light")), ())         # 바람도 출근한다(약)
    until(game, lambda: game.projectiles, limit=30)
    shot = game.projectiles[0]
    until(game, lambda: abs(shot.x - right.x) <= 12 * shot.spec.speed, limit=60)
    _both(game, (), QCB_LIGHT)
    until(game, right.catching, limit=10)
    assert hud.counter_glow(right, motion=False)                       # 창이 열려 빛난다
    until(game, lambda: right.health < FULL, limit=60)
    assert not hud.counter_glow(right, motion=False)                   # 맞으면 바로 꺼진다

def test_counter_catches_a_jump_attack_and_drops_it_from_the_air(climate):
    game = _counter_game(climate, climate, gap=56)
    left, right = game.fighters
    until(game, lambda: left.state == "air", limit=10, left=hold(9))
    until(game, lambda: left._air_tick >= 10, limit=30, left=hold(5))
    game.step(tap(5, "main_heavy"), NEUTRAL)                          # 내려오며 점프 장비 강
    _both(game, (), QCB_LIGHT)
    until(game, lambda: left.state == "held", limit=70)
    assert left.y > 0 and left.health == FULL - variants.COUNTER_DAMAGE and right.health == FULL
    until(game, lambda: left.state == "down", limit=120)
    assert left.y == 0


def test_catching_the_first_hit_of_a_super_stops_the_rest(climate, defense):
    """검토 초점 2: 여러 번 치는 기술의 첫 타를 받으면 나머지 타격은 받은 쪽을 때리지 않는다."""
    game = _counter_game(defense, climate, gap=30)
    left, right = game.fighters
    left.meter = 100
    super_input = (hold(2), hold(3), hold(6), hold(2), hold(3), tap(6, "main_light"))
    _both(game, super_input, ())
    assert left.move.name == "super"
    first = min(hit.active[0] for hit in left.move.hits)
    # 커맨드 3틱 + 창이 열리기까지 2틱: 첫 타가 닿기 6틱 전에 넣기 시작해야 창이 첫 타를 덮는다
    until(game, lambda: game.freeze == 0 and left.move_tick >= first - 6, limit=60)
    _both(game, (), QCB_LIGHT)
    until(game, lambda: left.state == "held", limit=30)
    until(game, lambda: left.state == "down", limit=120)
    assert right.health == FULL and left.health == FULL - variants.COUNTER_DAMAGE


def test_counter_that_finishes_the_round_leaves_the_attacker_exhausted(climate):
    """검토 초점 3: 받아넘기기로 판이 끝나면 공격자는 붙들렸다 넘어진 뒤 지쳐 주저앉는다."""
    game = _counter_game(climate, climate)
    left, right = game.fighters
    left.health = 10
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    until(game, lambda: game.phase == "over", limit=30)
    assert (game.result, game.reason, left.health) == ("right", "ko", 0)
    until(game, lambda: left.state == "exhausted", limit=200)


def _counter_script():
    """받는 자세를 내고 끝날 때까지 기다리기를 되풀이한다."""
    while True:
        yield from list(QCB_LIGHT) + [NEUTRAL] * 26


@pytest.mark.parametrize("seed", [7, 3, 51])
def test_swapping_sides_with_a_counter_gives_the_mirror_result(climate, seed):
    stance = variants.counterer(climate)
    one, other = Match(stance, climate, intro=False), Match(climate, stance, intro=False)
    first, second = _counter_script(), _varied(seed)
    seen = set()
    for tick in range(900):
        a, b = next(first), next(second)
        one.step(a, b)
        other.step(b, a)
        assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), tick
        assert _seen(one.fighters[1], False) == _seen(other.fighters[0], True), tick
        seen.add(one.fighters[1].state)
    assert "held" in seen                                             # 실제로 받았다


# ── 4단계 2묶음 과제 1: 등 뒤에서 받은 타격(4단계 최종 검토 M2) ──

def _from_behind(climate, defense, mirrored: bool = False):
    """받는 쪽이 공격자를 등지고 받는 창 안에 있을 때 공격자가 서서 손 강을 낸 판(뛰어넘어 내린 자리와 같다).

    받는 쪽은 받는 자세 중에는 돌아서지 않는다. mirrored면 좌우를 바꾼다. (판, 받는 쪽, 공격자)를 돌려준다.
    """
    stance = variants.counterer(climate)
    game = Match(defense, stance, intro=False) if mirrored else Match(stance, defense, intro=False)
    keeper, striker = (game.fighters[1], game.fighters[0]) if mirrored else game.fighters

    def where(dots: int) -> int:
        return STAGE_W * SUB - dots * SUB if mirrored else dots * SUB

    def step(keeper_frame: InputFrame, striker_frame: InputFrame) -> None:
        game.step(*((striker_frame, keeper_frame) if mirrored else (keeper_frame, striker_frame)))

    keeper.x, striker.x = where(150), where(174)             # 처음에는 서로 마주 본다
    step(NEUTRAL, NEUTRAL)
    for frame in QCB_LIGHT:                                   # 받는 쪽이 공격자를 보며 받는 자세를 낸다
        step(frame, NEUTRAL)
    striker.x = where(150 - 16)                               # 공격자가 받는 쪽 등 뒤 16도트로 넘어갔다
    step(NEUTRAL, tap(5, "main_heavy"))
    return game, keeper, striker


def test_a_counter_caught_from_behind_turns_and_throws_away_from_the_body(climate, defense):
    game, keeper, striker = _from_behind(climate, defense)
    start = striker.x
    until(game, lambda: striker.state == "held", limit=20)
    assert keeper.facing == -1 and keeper.move.name == "throw_toss"          # 공격자 쪽으로 돌아서서 되받아친다
    for _ in range(300):
        assert striker.x < keeper.x                                          # 받는 쪽 몸을 뚫고 넘어가지 않는다
        if striker.state not in ("held", "fall"):
            break
        game.step(NEUTRAL, NEUTRAL)
    else:
        raise AssertionError("넘어진 공격자가 땅에 닿지 않았다")
    assert striker.x < start                                                 # 제 쪽(뒤)으로 넘어졌다


def test_swapping_sides_on_a_counter_from_behind_gives_the_mirror_result(climate, defense):
    one, other = _from_behind(climate, defense), _from_behind(climate, defense, mirrored=True)
    seen = set()
    for tick in range(150):
        assert _seen(one[1], False) == _seen(other[1], True), tick
        assert _seen(one[2], False) == _seen(other[2], True), tick
        seen.add(one[2].state)
        one[0].step(NEUTRAL, NEUTRAL)
        other[0].step(NEUTRAL, NEUTRAL)
    assert "held" in seen                                                    # 실제로 받았다


# ── 4단계: 포물선 탄(재정경제부 동전) ──

def _lob_game(climate, gap: int) -> Match:
    game = Match(variants.lobber(climate), climate, intro=False)
    place(game, gap, at=40)
    _both(game, QCF_LIGHT, ())
    until(game, lambda: game.projectiles, limit=30)
    return game


def _flight(game: Match, right: InputFrame = NEUTRAL) -> list:
    """탄이 사라질 때까지 틱마다 (x, y) 도트를 모은다."""
    shot, path = game.projectiles[0], []
    while shot in game.projectiles:
        path.append((shot.x // SUB, shot.y // SUB))
        game.step(NEUTRAL, right)
    return path


def test_lobbed_shot_rises_then_falls_and_vanishes_on_the_ground(climate):
    game = _lob_game(climate, gap=170)
    shot = game.projectiles[0]
    heights = [y for _x, y in _flight(game)]
    peak = heights.index(max(heights))
    assert 0 < peak < len(heights) - 1
    assert heights[:peak + 1] == sorted(heights[:peak + 1]) and heights[peak:] == sorted(heights[peak:], reverse=True)
    assert shot.y < 0 and shot.age < shot.spec.life                   # 수명이나 화면 끝이 아니라 땅에 닿아 사라졌다
    assert any(effect.name == "dust" and effect.y == 0 and abs(effect.x - shot.x // SUB) <= 2
               for effect in game.effects)
    assert game.fighters[1].health == FULL


def test_lobbed_shot_hits_an_opponent_where_it_comes_down(climate):
    game = _lob_game(climate, gap=82)
    _flight(game)
    assert game.fighters[1].health < FULL


def test_lobbed_shot_flies_over_an_opponent_under_its_peak(climate):
    """꼭대기 밑에 선 상대는 머리 위로 넘어간다(동전은 몸 높이로 내려오는 거리에서만 맞는다)."""
    game = _lob_game(climate, gap=54)
    path = _flight(game)
    right = game.fighters[1]
    assert right.health == FULL and path[-1][0] > right.x // SUB           # 머리 위로 넘어가 뒤에 떨어졌다


def test_straight_shots_are_unchanged(climate):
    """기후부 바람 탄은 곧게 난다: 높이가 그대로이고 틱마다 속도만큼 나아간다."""
    game = Match(climate, climate, intro=False)
    place(game, 170, at=20)
    _both(game, QCF_LIGHT, ())
    until(game, lambda: game.projectiles, limit=30)
    shot = game.projectiles[0]
    start_y, start_x, ticks = shot.y, shot.x, 0
    while shot in game.projectiles and ticks < 40:
        assert (shot.y, shot.x) == (start_y, start_x + ticks * shot.spec.speed)
        game.step(NEUTRAL, NEUTRAL)
        ticks += 1
    assert ticks == 40


# ── 4단계 첫 묶음: 기획예산처(받아넘기기형)·재정경제부(원거리형) ──

@pytest.fixture(scope="module")
def budget():
    return content.load_edition(DATA).characters["budget"]


@pytest.fixture(scope="module")
def finance():
    return content.load_edition(DATA).characters["finance"]


def test_budget_review_catches_a_strike_and_marks_it(climate, budget):
    """한 번 더 검토(↓↙← + 약): 계산기 방패로 서서 장비 강을 받아넘기고 빨간 펜으로 체크한다."""
    game = Match(climate, budget, intro=False)
    left, right = game.fighters
    place(game, 24)
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    assert right.move.name == "special_review_light"
    until(game, lambda: left.state == "held", limit=20)
    damage = budget.moves["special_review_light"].counter.damage
    assert (left.health, right.health, right.move.name) == (FULL - damage, FULL, "special_review_hit")


def test_budget_pen_moves_forward_and_hits_twice(climate, budget):
    game = Match(budget, climate, intro=False)
    left, right = game.fighters
    place(game, 26)
    start = left.x
    _both(game, QCF_LIGHT, ())
    assert left.move.name == "special_pen_light"
    until(game, lambda: left.state != "attack", limit=60)
    hits = budget.moves["special_pen_light"].hits
    assert right.health == FULL - sum(hit.damage for hit in hits) and left.x > start


@pytest.mark.parametrize("guard, blocked", [(1, False), (4, True)])
def test_budget_leap_must_be_blocked_standing(climate, budget, guard, blocked):
    """재정 운용(↓ 모았다 ↑): 뛰어올라 내려찍어 앉아 막기를 깬다(서서만 막힌다)."""
    game = Match(budget, climate, intro=False)
    left, right = game.fighters
    place(game, 26, at=match_module.WALL + 4)
    right.x = (STAGE_W - match_module.WALL) * SUB                   # 막는 쪽은 벽에 등을 댄다
    left.x = right.x - 30 * SUB
    rise(game, "main_light", hold(guard))
    assert left.move.name == "special_leap_light"
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
        seen.add(right.state)
    hit = budget.moves["special_leap_light"].hits[0]
    assert right.health == FULL - (hit.chip if blocked else hit.damage)
    assert ("block_stand" in seen) == blocked


def test_finance_coin_comes_down_in_an_arc_and_ex_throws_three(climate, finance):
    game = Match(finance, climate, intro=False)
    place(game, 150, at=30)
    _both(game, QCF_LIGHT, ())
    until(game, lambda: game.projectiles, limit=30)
    heights = [y for _x, y in _flight(game)]
    assert max(heights) > heights[0] and heights[-1] < max(heights)            # 올랐다가 내려온다
    ex = finance.moves["special_coin_ex"].projectile
    assert (ex.hits, ex.effect) == (3, "coin_ex")


@pytest.mark.parametrize("guard, blocked", [(4, False), (1, True)])
def test_finance_sweep_must_be_blocked_crouching_and_knocks_down(climate, finance, guard, blocked):
    game = Match(finance, climate, intro=False)
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB                   # 막는 쪽은 벽에 등을 댄다(뒤로 걸어 빠지지 않게)
    left.x = right.x - 24 * SUB
    _both(game, QCB_LIGHT, (hold(guard),) * 3)
    assert left.move.name == "special_sweep_light"
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
        seen.add(right.state)
    hit = finance.moves["special_sweep_light"].hits[0]
    assert right.health == FULL - (hit.chip if blocked else hit.damage)
    assert ("block_crouch" in seen) == blocked and ("fall" in seen) != blocked


def test_finance_rebound_is_invulnerable_at_the_start(finance):
    move = finance.moves["special_rebound_light"]
    assert move.invulnerable is not None and move.invulnerable[0] == 0


# ── 4단계 첫 묶음: 외교부(잡기형)·문화체육관광부(빠른 연타형) ──

@pytest.fixture(scope="module")
def foreign():
    return content.load_edition(DATA).characters["foreign"]


@pytest.fixture(scope="module")
def culture():
    return content.load_edition(DATA).characters["culture"]


def test_foreign_handshake_grabs_a_blocking_opponent(climate, foreign):
    """반갑게 악수(↓↘→ + 약): 막기 자세로 선 상대를 악수하듯 잡아 돌려 메친다."""
    game = Match(foreign, climate, intro=False)
    left, right = game.fighters
    place(game, 16)                                       # 뒤로 걷는 상대에게 약 판(앞 끝 16)이 닿는 자리
    _command(game, QCF_LIGHT, hold(4))
    assert left.move.name == "special_handshake_light"
    until(game, lambda: right.state == "held", limit=8, right=hold(4))
    grab = foreign.moves["special_handshake_light"]
    assert (right.health, left.move.name) == (FULL - grab.hits[0].damage, "special_handshake_toss")
    assert _steps_held(game, right, hold(4)) == grab.hold


def test_foreign_heavy_handshake_reaches_farther_and_is_slower(foreign):
    light, heavy = foreign.moves["special_handshake_light"], foreign.moves["special_handshake_heavy"]
    assert heavy.hits[0].box[2] > light.hits[0].box[2] and heavy.hits[0].active[0] > light.hits[0].active[0]
    assert light.throw and heavy.throw and foreign.moves["special_handshake_ex"].throw


def test_foreign_palm_pushes_far_even_when_blocked(climate, foreign):
    """상호 존중(↓↙← + 약): 막혀도 두 번째 손바닥이 멀리 밀어낸다."""
    game = Match(foreign, climate, intro=False)
    left, right = game.fighters
    place(game, 20)
    _command(game, QCB_LIGHT, hold(4))
    assert left.move.name == "special_palm_light"
    while left.state == "attack":
        game.step(NEUTRAL, hold(4))
    run(game, 10, right=hold(4))
    second = foreign.moves["special_palm_light"].hits[1]
    assert second.push >= 18 and (right.x - left.x) // SUB > 30 and right.health >= FULL - 2


def test_culture_kicks_move_forward_and_hit_three_times(climate, culture):
    game = Match(culture, climate, intro=False)
    left, right = game.fighters
    place(game, 24)
    start = left.x
    _both(game, QCF_LIGHT, ())
    assert left.move.name == "special_kicks_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    hits = culture.moves["special_kicks_light"].hits
    assert len(hits) == 3 and right.health == FULL - sum(hit.damage for hit in hits) and left.x > start


def test_culture_back_kick_knocks_down(climate, culture):
    game = Match(culture, climate, intro=False)
    left, right = game.fighters
    place(game, 24)
    _both(game, QCB_LIGHT, ())
    assert left.move.name == "special_back_kick_light"
    until(game, lambda: right.state == "fall", limit=40)
    assert right.health == FULL - culture.moves["special_back_kick_light"].hits[0].damage


@pytest.mark.parametrize("who, motion", [("foreign", "special_twirl_light"), ("culture", "special_whirl_light")])
def test_bare_first_batch_rises_invulnerable_at_the_start(who, motion):
    move = content.load_edition(DATA).characters[who].moves[motion]
    assert move.invulnerable is not None and move.invulnerable[0] == 0


# ── 최종 검토 I1: 잡은 직후 약·강을 함께 눌러도 넘기는 동작은 그대로 ──

def test_light_and_heavy_together_after_a_grab_keep_the_toss(climate, foreign):
    """특수기가 남긴 강화판 바꾸기가 넘기는 동작에 옮아 붙어, 약·강을 함께 누르면 강화판으로 바뀌고 기력 50을 잃었다."""
    game = Match(foreign, climate, intro=False)
    left, right = game.fighters
    place(game, 16)
    left.meter = 100
    _command(game, QCF_LIGHT, hold(4))
    until(game, lambda: right.state == "held", limit=10, right=hold(4))
    assert left.move.name == "special_handshake_toss"
    game.step(tap(5, "main_light", "main_heavy"), NEUTRAL)
    run(game, 6)
    assert (left.move.name, left.meter) == ("special_handshake_toss", 100)


def test_light_and_heavy_together_after_a_counter_keep_the_follow_up(climate, budget):
    game = Match(climate, budget, intro=False)
    left, right = game.fighters
    place(game, 24)
    right.meter = 100
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    until(game, lambda: left.state == "held", limit=20)
    assert right.move.name == "special_review_hit"
    game.step(NEUTRAL, tap(5, "main_light", "main_heavy"))
    run(game, 6)
    assert (right.move.name, right.meter) == ("special_review_hit", 100)


# ── 최종 검토 I3: 실제 동전도 바로 앞 상대 위로 넘어간다 ──

@pytest.mark.parametrize("gap", [16, 24, 32])
def test_finance_coin_flies_over_a_close_opponent(climate, finance, gap):
    """계획 과제 4 '바로 앞 상대 위로는 넘어간다'를 실제 동전으로 본다. 동전은 가슴 높이에서 나와 올라가는 동안
    14~36도트 안의 상대를 맞혔다. 포물선 탄은 내려오는 동안만 몸에 맞는다(컴퓨터의 shot_range와 같은 모형)."""
    game = Match(finance, climate, intro=False)
    place(game, gap)
    _both(game, QCF_LIGHT, ())
    thrown = False
    for _ in range(120):                                  # 던져서 땅에 떨어질 때까지(나온 틱에 맞아 사라지면 목록에 안 남는다)
        game.step(NEUTRAL, NEUTRAL)
        thrown = thrown or bool(game.projectiles) or game.fighters[1].health < FULL
    assert thrown and game.fighters[1].health == FULL


# ── 4단계 2묶음: 과학기술정보통신부(원거리형)·교육부(기본형) ──

@pytest.fixture(scope="module")
def science():
    return content.load_edition(DATA).characters["science"]


@pytest.fixture(scope="module")
def education():
    return content.load_edition(DATA).characters["education"]


def test_science_drone_is_slow_and_lives_long(climate, science):
    """신호 양호(↓↘→): 느리고 오래 사는 곧은 탄(2묶음 계획 '드론 탄'). 약은 기후부 바람 탄 약의 절반 이하 속도에
    수명 1.5배 이상, 강은 조금 빠르고 멀리 가고, 강화판은 2타다."""
    breeze = climate.moves["special_breeze_light"].projectile
    light, heavy = (science.moves[f"special_drone_{version}"].projectile for version in ("light", "heavy"))
    assert light.speed * 2 <= breeze.speed and light.life * 2 >= breeze.life * 3
    assert not light.drop and light.effect == "drone"
    assert heavy.speed > light.speed and heavy.speed * heavy.life > light.speed * light.life
    ex = science.moves["special_drone_ex"].projectile
    assert (ex.hits, ex.effect) == (2, "drone_ex")


def test_science_drone_does_not_outlive_the_round(climate, science):
    """검토 초점 2: 드론이 떠 있는 동안 같은 사람의 탄 특수기는 나가지 않고(지금 규칙), 떠 있는 채로 판이 끝나
    다음 판이 시작되면 새 판에 남지 않는다."""
    from ministry_fighter.team import TeamBout
    bout = TeamBout({"science": science, "climate": climate}, (("science",) * 3, ("climate",) * 3), round_ticks=120)
    while bout.match.phase != "fight":
        bout.step(NEUTRAL, NEUTRAL)
    first = bout.match
    left = first.fighters[0]
    place(first, 180, at=20)
    for frame in QCF_LIGHT:
        bout.step(frame, NEUTRAL)
    assert left.move.name == "special_drone_light"
    while not (first.projectiles and left.actionable()):
        bout.step(NEUTRAL, NEUTRAL)
    for frame in QCF_LIGHT:
        bout.step(frame, NEUTRAL)
    assert left.move.name == "stand_main_light" and len(first.projectiles) == 1
    while first.phase != "over":
        assert first.projectiles, "드론이 판이 끝나기 전에 사라졌다"
        bout.step(NEUTRAL, NEUTRAL)
    while bout.match is first:
        bout.step(NEUTRAL, NEUTRAL)
    assert first.reason == "time" and bout.round == 1 and bout.match.projectiles == []


def test_science_wave_hits_a_jumping_opponent(climate, science):
    """전파 관리(↓↙← + 강): 안테나 봉을 머리 위로 크게 휘둘러 점프 정점 근처의 상대에게도 닿는다."""
    game = Match(science, climate, intro=False)
    left, right = game.fighters
    place(game, 24)
    until(game, lambda: right.state == "air", limit=10, right=hold(8))     # 제자리에서 뛴다
    until(game, lambda: right.y >= 20 * SUB, limit=30)                     # 오르는 중
    _both(game, (hold(2), hold(1), tap(4, "main_heavy")), ())
    assert left.move.name == "special_wave_heavy"
    height = right.y
    for _ in range(40):
        height = right.y
        game.step(NEUTRAL, NEUTRAL)
        if right.health < FULL:
            break
    wave = science.moves["special_wave_heavy"]
    assert len(wave.hits) == 1 and wave.invulnerable is None
    assert right.health == FULL - wave.hits[0].damage
    assert height >= 26 * SUB                                              # 정점(34도트) 가까이에서 맞았다


@pytest.mark.parametrize("who, motion", [("science", "special_innovation"), ("education", "special_promotion"),
                                         ("industry", "special_lift"), ("unification", "special_shoulder"),
                                         ("boss_finance", "special_vigor"), ("boss_budget", "special_vision")])
def test_science_and_education_rise_from_tick_zero_invulnerable(who, motion):
    """기술 혁신·학년 진급(↓ 모았다 ↑): 무적으로 시작하는 대공(약·강·강화판 모두). 진화 보스 둘도."""
    character = content.load_edition(DATA).fighters[who]
    assert set(character.commands["charge_up"].values()) == {f"{motion}_{version}" for version in ("light", "heavy", "ex")}
    for version in ("light", "heavy", "ex"):
        move = character.moves[f"{motion}_{version}"]
        assert move.invulnerable is not None and move.invulnerable[0] == 0, version
        assert move.hits and move.projectile is None, version


def test_science_super_is_not_a_projectile_and_hits_eight_times(climate, science):
    """초고속 인터넷(필살기): 안테나로 빠르게 찌르며 나아가는 8타 연타다(무적으로 시작, 탄이 아니다)."""
    move = science.moves["super"]
    assert move.projectile is None and len(move.hits) == 8 and move.advance
    assert move.invulnerable is not None and move.invulnerable[0] == 0
    game = Match(science, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 30)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super" and left.meter == 0
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


@pytest.mark.parametrize("guard", [4, 1])
def test_education_point_hits_three_times_and_the_last_is_low(climate, education, guard):
    """요점 정리(↓↘→ + 약): 지시봉으로 세 번 짚으며 나아간다. 마지막 타는 앉아서만 막힌다(서서 막으면 맞는다)."""
    move = education.moves["special_point_light"]
    assert [hit.guard for hit in move.hits] == ["any", "any", "low"] and move.advance
    game = Match(education, climate, intro=False)
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB                   # 막는 쪽은 벽에 등을 댄다(뒤로 걸어 빠지지 않게)
    left.x = right.x - 26 * SUB
    start = left.x
    _both(game, QCF_LIGHT, (hold(guard),) * 3)
    assert left.move.name == "special_point_light"
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
    first, second, last = move.hits
    assert right.health == FULL - first.chip - second.chip - (last.damage if guard == 4 else last.chip)
    assert left.x > start


@pytest.mark.parametrize("guard, blocked", [(1, False), (4, True)])
def test_education_homework_must_be_blocked_standing(climate, education, guard, blocked):
    """숙제 검사(↓↙← + 약): 큰 책을 머리 위에서 내려쳐 앉아 막기를 깬다(서서만 막힌다). 강은 넘어뜨린다."""
    game = Match(education, climate, intro=False)
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB
    left.x = right.x - 24 * SUB
    _both(game, QCB_LIGHT, (hold(guard),) * 3)
    assert left.move.name == "special_homework_light"
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
        seen.add(right.state)
    hit = education.moves["special_homework_light"].hits[0]
    assert hit.guard == "high"
    assert right.health == FULL - (hit.chip if blocked else hit.damage)
    assert ("block_stand" in seen) == blocked
    assert education.moves["special_homework_heavy"].hits[-1].knockdown


# ── 4단계 2묶음: 국가보훈부(받아넘기기형)·고용노동부(돌진형) ──

@pytest.fixture(scope="module")
def veterans():
    return content.load_edition(DATA).characters["veterans"]


@pytest.fixture(scope="module")
def labor():
    return content.load_edition(DATA).characters["labor"]


def test_veterans_courtesy_catches_a_strike_and_throws(climate, veterans):
    """받들어 모십니다(↓↙← + 약): 손바닥을 펴 서서 장비 강을 받고, 손목을 잡아 업어 메친다."""
    game = Match(climate, veterans, intro=False)
    left, right = game.fighters
    place(game, 24)
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    assert right.move.name == "special_courtesy_light"
    until(game, lambda: left.state == "held", limit=20)
    counter = veterans.moves["special_courtesy_light"].counter
    assert (left.health, right.health, right.move.name) == (FULL - counter.damage, FULL, "special_courtesy_toss")
    until(game, lambda: left.state == "fall", limit=counter.hold + 10)
    assert right.health == FULL


@pytest.mark.parametrize("guard, blocked", [(4, False), (1, True)])
def test_veterans_still_active_must_be_blocked_crouching_and_knocks_down(climate, veterans, guard, blocked):
    """아직 현역(↓ 모았다 ↑): 웅크렸다가 앞으로 미끄러지며 낮게 쓴다(앉아서만 막힘, 넘어뜨림, 무적 없음)."""
    move = veterans.moves["special_active_light"]
    assert move.invulnerable is None and move.advance and move.hits[-1].guard == "low" and move.hits[-1].knockdown
    game = Match(veterans, climate, intro=False)
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB                   # 막는 쪽은 벽에 등을 댄다
    left.x = right.x - 30 * SUB
    rise(game, "main_light", hold(guard))
    assert left.move.name == "special_active_light"
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
        seen.add(right.state)
    hit = move.hits[-1]
    assert right.health == FULL - (hit.chip if blocked else hit.damage)
    assert ("block_crouch" in seen) == blocked and ("fall" in seen) != blocked


def _stride(move) -> int:
    """동작이 전진(advance)으로 가는 거리(대전 좌표)."""
    return sum((last - first + 1) * speed for first, last, speed in move.advance)


def test_veterans_heavy_jab_steps_farther_and_knocks_down(climate, veterans):
    """국가유공자 예우(↓↘→): 한 걸음 내딛으며 곧게 지르는 정권 1타. 강은 더 멀리 내딛고 넘어뜨린다."""
    light, heavy = veterans.moves["special_jab_light"], veterans.moves["special_jab_heavy"]
    assert len(light.hits) == len(heavy.hits) == 1
    assert _stride(heavy) > _stride(light) > 0
    assert heavy.hits[0].knockdown and not light.hits[0].knockdown
    game = Match(veterans, climate, intro=False)
    left, right = game.fighters
    place(game, 28)
    _both(game, (hold(2), hold(3), tap(6, "main_heavy")), ())
    assert left.move.name == "special_jab_heavy"
    until(game, lambda: right.state == "fall", limit=60)
    assert right.health == FULL - heavy.hits[0].damage


def test_labor_heavy_clockout_rushes_farther_than_light(climate, labor):
    """정시 퇴근(↓↘→): 어깨로 들이받으며 길게 달려 나간다(돌진 1타). 강은 더 멀리 간다."""
    assert all(len(labor.moves[f"special_clockout_{version}"].hits) == 1 for version in ("light", "heavy"))
    reached = {}
    for button in ("main_light", "main_heavy"):
        game = Match(labor, climate, intro=False)
        left, _right = game.fighters
        place(game, 170, at=20)                                     # 닿지 않는 거리에서 달린 거리만 잰다
        start = left.x
        _both(game, (hold(2), hold(3), tap(6, button)), ())
        assert left.move.name.startswith("special_clockout")
        while left.state == "attack":
            game.step(NEUTRAL, NEUTRAL)
        reached[button] = left.x - start
    assert reached["main_heavy"] > reached["main_light"] > 0, reached


@pytest.mark.parametrize("button", ["main_light", "main_heavy"])
def test_labor_elbows_leave_the_attacker_free_first_when_blocked(climate, labor, button):
    """안전 제일(↓↙←): 짧게 내딛는 팔꿈치 2타. 막혀도 공격자가 막은 쪽보다 늦게 풀리지 않는다(막은 둘째 타 뒤로 잰다)."""
    game = Match(labor, climate, intro=False)
    place(game, 20, at=120)
    _command(game, (hold(2), hold(1), tap(4, button)), hold(4))
    attacker, blocker = game.fighters
    assert attacker.move.name.startswith("special_elbows") and len(attacker.move.hits) == 2
    landed, attacker_free, blocker_free = None, None, None
    for tick in range(90):
        game.step(NEUTRAL, hold(4))
        if landed is None and attacker.move is not None and len(attacker.connected) == 2:
            landed = tick
        if landed is not None:
            if attacker_free is None and attacker.actionable():
                attacker_free = tick
            if blocker_free is None and blocker.actionable():
                blocker_free = tick
    assert landed is not None and blocker.health >= FULL - 2, (landed, blocker.health)
    assert attacker_free is not None and blocker_free is not None and attacker_free <= blocker_free, (
        attacker_free, blocker_free)


@pytest.mark.parametrize("guard, blocked", [(1, False), (4, True)])
def test_labor_stamp_must_be_blocked_standing(climate, labor, guard, blocked):
    """출근 도장(↓ 모았다 ↑): 앞으로 뛰어올라 주먹으로 내려찍는다(서서만 막힘, 무적 없음)."""
    move = labor.moves["special_stamp_light"]
    assert move.invulnerable is None and move.advance and move.hits[-1].guard == "high"
    game = Match(labor, climate, intro=False)
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB
    left.x = right.x - 30 * SUB
    rise(game, "main_light", hold(guard))
    assert left.move.name == "special_stamp_light"
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
        seen.add(right.state)
    hit = move.hits[-1]
    assert right.health == FULL - (hit.chip if blocked else hit.damage)
    assert ("block_stand" in seen) == blocked


# ── 4단계 3묶음: 국토교통부(돌진형)·산업통상부(빠른 연타형) ──

@pytest.fixture(scope="module")
def land():
    return content.load_edition(DATA).characters["land"]


@pytest.fixture(scope="module")
def industry():
    return content.load_edition(DATA).characters["industry"]


def test_land_heavy_express_rushes_farther_and_knocks_down(climate, land):
    """반나절 생활권(↓↘→): 표지판을 앞세워 길게 달려 나가는 돌진 2타(들이받기 + 휘둘러 치기). 강은 더 멀리 가고 둘째 타가
    넘어뜨린다. 강화판은 3타다."""
    light, heavy, ex = (land.moves[f"special_express_{version}"] for version in ("light", "heavy", "ex"))
    assert (len(light.hits), len(heavy.hits), len(ex.hits)) == (2, 2, 3)
    assert _stride(heavy) > _stride(light) > 0
    assert heavy.hits[-1].knockdown and not light.hits[-1].knockdown
    game = Match(land, climate, intro=False)
    left, right = game.fighters
    place(game, 44)
    _both(game, (hold(2), hold(3), tap(6, "main_heavy")), ())
    assert left.move.name == "special_express_heavy"
    until(game, lambda: right.state == "fall", limit=80)
    assert right.health == FULL - sum(hit.damage for hit in heavy.hits)


@pytest.mark.parametrize("button", ["main_light", "main_heavy"])
def test_land_stop_pushes_far_and_frees_the_attacker_first_when_blocked(climate, land, button):
    """일단 멈춤(↓↙←): 표지판을 앞에 쾅 세우며 밀어내는 1타. 서서 장비 강의 두 배 넘게 밀어내고, 막혀도 공격자가 막은
    쪽보다 늦게 풀리지 않는다."""
    version = "light" if button == "main_light" else "heavy"
    move = land.moves[f"special_stop_{version}"]
    assert len(move.hits) == 1 and move.hits[0].push >= 2 * land.moves["stand_main_heavy"].hits[0].push
    game = Match(land, climate, intro=False)
    attacker, blocker = game.fighters
    blocker.x = (STAGE_W - match_module.WALL) * SUB                 # 막는 쪽은 벽에 등을 댄다(뒤로 걸어 빠지지 않게)
    attacker.x = blocker.x - 24 * SUB
    _command(game, (hold(2), hold(1), tap(4, button)), hold(4))
    assert attacker.move.name == f"special_stop_{version}"
    landed, attacker_free, blocker_free = None, None, None
    for tick in range(90):
        game.step(NEUTRAL, hold(4))
        if landed is None and attacker.move is not None and len(attacker.connected) == 1:
            landed = tick
        if landed is not None:
            if attacker_free is None and attacker.actionable():
                attacker_free = tick
            if blocker_free is None and blocker.actionable():
                blocker_free = tick
    assert landed is not None and blocker.health >= FULL - 1, (landed, blocker.health)
    assert attacker_free is not None and blocker_free is not None and attacker_free <= blocker_free, (
        attacker_free, blocker_free)


def test_land_signal_hits_a_jumping_opponent(climate, land):
    """교통 안전 강 판: 표지판을 머리 위로 크게 휘둘러 올려 점프 정점 근처의 상대에게 닿는다(무적 없음, 넘어뜨림).
    키보드 →↓→ + 강은 올려치기라(콤보 둘째 묶음) 강 판은 '바로 기술'(휴대폰 [기술] + ↓, 컴퓨터)로 낸다."""
    signal = land.moves["special_signal_heavy"]
    assert len(signal.hits) == 1 and signal.invulnerable is None and signal.hits[0].knockdown
    assert not land.moves["special_signal_light"].hits[0].knockdown
    assert signal.hits[0].box[3] > land.stats.hurt_stand[3]                 # 타격 상자가 머리 위까지 올라간다
    game = Match(land, climate, intro=False)
    left, right = game.fighters
    place(game, 14)
    until(game, lambda: right.state == "air", limit=10, right=hold(8))                   # 제자리에서 뛴다
    until(game, lambda: right.y >= 10 * SUB, limit=30)                                   # 오르는 중
    game.step(cpu_module.rise_frames(("main_heavy",))[0], NEUTRAL)
    assert left.move.name == "special_signal_heavy"
    height = right.y
    for _ in range(40):
        height = right.y
        game.step(NEUTRAL, NEUTRAL)
        if right.health < FULL:
            break
    assert right.health == FULL - signal.hits[0].damage
    assert height >= 24 * SUB                                               # 정점(34도트) 가까이에서 맞았다


def test_industry_loosen_hits_five_times_in_place(climate, industry):
    """규제 풀기(↓↘→): 렌치를 빙글 돌리며 제자리에서 빠르게 5타. 강은 6타에 조금 전진, 강화판은 7타. 마지막 타만 밀어낸다."""
    light, heavy, ex = (industry.moves[f"special_loosen_{version}"] for version in ("light", "heavy", "ex"))
    assert (len(light.hits), len(heavy.hits), len(ex.hits)) == (5, 6, 7)
    assert not light.advance and _stride(heavy) > 0
    assert all(hit.push <= 2 for hit in light.hits[:-1]) and light.hits[-1].push >= 8
    game = Match(industry, climate, intro=False)
    left, right = game.fighters
    place(game, 16)
    start = left.x
    _both(game, QCF_LIGHT, ())
    assert left.move.name == "special_loosen_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in light.hits)
    assert left.x == start


@pytest.mark.parametrize("guard", [4, 1])
def test_industry_supply_ends_low(climate, industry, guard):
    """공급망 안정(↓↙←): 렌치를 낮게 두 번 휘두르며 나아간다. 둘째 타는 앉아서만 막힌다(서서 막으면 맞는다). 강은 넘어뜨린다."""
    move = industry.moves["special_supply_light"]
    assert [hit.guard for hit in move.hits] == ["any", "low"] and move.advance
    assert industry.moves["special_supply_heavy"].hits[-1].knockdown and not move.hits[-1].knockdown
    game = Match(industry, climate, intro=False)
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB                   # 막는 쪽은 벽에 등을 댄다(뒤로 걸어 빠지지 않게)
    left.x = right.x - 26 * SUB
    start = left.x
    _both(game, (hold(2), hold(1), tap(4, "main_light")), (hold(guard),) * 3)
    assert left.move.name == "special_supply_light"
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
    first, last = move.hits
    assert right.health == FULL - first.chip - (last.damage if guard == 4 else last.chip)
    assert left.x > start


def test_industry_lift_hits_twice(climate, industry):
    """선적 완료(↓ 모았다 ↑): 렌치로 쳐올리며 솟구치는 대공 2타(0틱부터 무적)."""
    move = industry.moves["special_lift_light"]
    assert len(move.hits) == 2 and move.invulnerable[0] == 0 and move.hits[-1].knockdown
    game = Match(industry, climate, intro=False)
    left, right = game.fighters
    place(game, 14)
    rise(game, "main_light", NEUTRAL)
    assert left.move.name == "special_lift_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


@pytest.mark.parametrize("who, hits", [("land", 6), ("industry", 9)])
def test_land_and_industry_supers_rush_through_every_hit(climate, who, hits):
    """국토 균형 발전(6타)·수출 강국(9타): 무적으로 시작해 전진하며 치는 연타(탄이 아니다)."""
    character = content.load_edition(DATA).characters[who]
    move = character.moves["super"]
    assert move.projectile is None and len(move.hits) == hits and move.advance
    game = Match(character, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 30)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super" and left.meter == 0
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


# ── 4단계 3묶음: 통일부(잡기형)·행정안전부(원거리형) ──

@pytest.fixture(scope="module")
def unification():
    return content.load_edition(DATA).characters["unification"]


@pytest.fixture(scope="module")
def interior():
    return content.load_edition(DATA).characters["interior"]


def _against_right_wall(game: Match, gap: int) -> None:
    """오른쪽 사람은 오른쪽 벽에 등을 대고(뒤로 걸어 빠지지 않게), 왼쪽 사람은 gap 도트 앞에 세운다."""
    left, right = game.fighters
    right.x = (STAGE_W - match_module.WALL) * SUB
    left.x = right.x - gap * SUB


def _hold_from(unification, climate, button: str, gap: int):
    """gap 도트에서 교류 협력(↓↘→ + button)을 막기 자세(←)로 선 상대에게 낸다. 잡았으면 그 대전, 아니면 None."""
    game = Match(unification, climate, intro=False)
    _against_right_wall(game, gap)
    left, right = game.fighters
    _command(game, (hold(2), hold(3), tap(6, button)), hold(4))
    assert left.move.name.startswith("special_hold_")
    for _ in range(40):
        if right.state == "held":
            return game
        game.step(NEUTRAL, hold(4))
    return None


def test_unification_hold_steps_in_and_throws(climate, unification):
    """교류 협력(↓↘→): 한 걸음 다가가 샅바를 잡고 들배지기. 강은 약이 닿지 않는 거리에서도 다가가 잡고 피해가 크다.
    막기 자세로 선 상대도 잡히고, 붙들렸다가 넘어진다."""
    light, heavy = unification.moves["special_hold_light"], unification.moves["special_hold_heavy"]
    assert _stride(heavy) > _stride(light) > 0 and heavy.hits[0].damage > light.hits[0].damage
    light_far = max(gap for gap in range(8, 60) if _hold_from(unification, climate, "main_light", gap))
    game = _hold_from(unification, climate, "main_heavy", light_far + 1)       # 약이 닿지 않는 거리
    assert game is not None
    left, right = game.fighters
    assert (right.health, left.move.name) == (FULL - heavy.hits[0].damage, "special_hold_toss")
    assert _steps_held(game, right, hold(4)) == heavy.hold
    assert right.state == "fall"


@pytest.mark.parametrize("guard", [4, 1])
def test_unification_trip_must_be_blocked_crouching_and_knocks_down(climate, unification, guard):
    """다리 놓기(↓↙←): 낮게 파고들며 다리를 건다. 앉아서만 막히고(서서 막으면 맞는다) 맞으면 넘어진다(약·강·강화판)."""
    move = unification.moves["special_trip_light"]
    assert len(move.hits) == 1 and move.hits[0].guard == "low" and move.advance
    assert all(unification.moves[f"special_trip_{version}"].hits[-1].knockdown for version in ("light", "heavy", "ex"))
    game = Match(unification, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 30)
    _command(game, QCB_LIGHT, hold(guard))
    assert left.move.name == "special_trip_light"
    seen = set()
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
        seen.add(right.state)
    hit = move.hits[0]
    assert right.health == FULL - (hit.damage if guard == 4 else hit.chip)
    assert ("fall" in seen) == (guard == 4)


def test_unification_shoulder_rises_from_tick_zero_invulnerable(climate, unification):
    """어깨동무(↓ 모았다 ↑): 어깨로 받쳐 올리며 솟구치는 대공. 약·강·강화판 모두 0틱부터 무적이고, 붙은 상대를 친다."""
    for version in ("light", "heavy", "ex"):
        move = unification.moves[f"special_shoulder_{version}"]
        assert move.invulnerable is not None and move.invulnerable[0] == 0 and move.hits, version
    move = unification.moves["special_shoulder_light"]
    game = Match(unification, climate, intro=False)
    left, right = game.fighters
    place(game, 14)
    rise(game, "main_light", NEUTRAL)
    assert left.move.name == "special_shoulder_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


def _same_tick_grabs(first, second) -> list:
    """first·second가 14도트에서 각자의 붙잡기 특수기(↓↘→ + 약)를 같은 틱에 닿게 낸다. 틱마다 (두 x, 두 상태)."""
    game = Match(first, second, intro=False)
    place(game, 14, at=STAGE_W // 2 - 7)                                    # 무대 가운데를 두고 좌우 대칭
    starts = [character.moves[character.commands["qcf"]["light"]].hits[0].active[0] for character in (first, second)]
    lead = max(starts)
    lefts = [NEUTRAL] * (lead - starts[0]) + list(QCF_LIGHT)
    rights = [NEUTRAL] * (lead - starts[1]) + list(QCF_LIGHT)
    trace = []
    for index in range(max(len(lefts), len(rights)) + 40):
        game.step(lefts[index] if index < len(lefts) else NEUTRAL, rights[index] if index < len(rights) else NEUTRAL)
        trace.append(((game.fighters[0].x, game.fighters[1].x),
                      (game.fighters[0].state, game.fighters[1].state),
                      (game.fighters[0].health, game.fighters[1].health)))
    return trace


def test_two_command_grabs_on_the_same_tick_break_each_other(foreign, unification):
    """검토 초점 4: 외교부 반갑게 악수와 통일부 교류 협력이 같은 틱에 닿으면 기본 잡기 둘처럼 서로 풀린다. 둘 다 피해가
    없고 붙들린 적이 없다. 좌우를 바꾸면 자리가 거울이다."""
    assert all(character.moves[character.commands["qcf"]["light"]].throw for character in (foreign, unification))
    one, other = _same_tick_grabs(foreign, unification), _same_tick_grabs(unification, foreign)
    for (xs, states, health), (mirror_xs, _states, _health) in zip(one, other):
        assert "held" not in states and health == (FULL, FULL), states
        assert xs == (STAGE_W * SUB - mirror_xs[1], STAGE_W * SUB - mirror_xs[0])
    assert one[-1][0][1] - one[-1][0][0] > 14 * SUB                       # 서로 밀려났다


def test_interior_announce_is_a_short_lived_thick_shot(climate, interior):
    """안내 방송(↓↘→): 짧게 사는 굵은 곧은 소리 탄. 약의 수명은 기후부 바람 탄 약의 절반 이하, 탄 높이는 두 배 이상이고
    강은 조금 빠르고 멀리 간다. 강화판은 큰 소리 탄 2타다. 가까운 상대는 맞고, 멀리 선 상대에게는 닿기 전에 사라진다."""
    breeze = climate.moves["special_breeze_light"].projectile
    light, heavy, ex = (interior.moves[f"special_announce_{version}"].projectile for version in ("light", "heavy", "ex"))
    assert light.effect == heavy.effect == "sound" and (ex.effect, ex.hits) == ("sound_ex", 2)
    assert 2 * light.life <= breeze.life
    assert light.box[3] - light.box[1] >= 2 * (breeze.box[3] - breeze.box[1])
    assert heavy.speed > light.speed and heavy.speed * heavy.life > light.speed * light.life
    for gap, reached in ((40, True), (160, False)):
        game = Match(interior, climate, intro=False)
        left, right = game.fighters
        place(game, gap, at=40)
        _both(game, QCF_LIGHT, ())
        assert left.move.name == "special_announce_light"
        run(game, 120)
        assert (right.health < FULL) == reached, gap
        assert not game.projectiles


@pytest.mark.parametrize("answer", ["stand_block", "crouch_block", "jump"])
def test_interior_evacuate_steps_back_and_sends_a_low_shot(climate, interior, answer):
    """검토 초점 3 · 질서 있는 대피(↓↙←): 한 걸음 물러서며 바닥을 타고 가는 낮은 소리 탄. 서서 막으면 맞고, 앉아 막으면
    막히고, 제자리에서 뛰면 넘는다."""
    move = interior.moves["special_evacuate_light"]
    assert move.advance and all(speed < 0 for _first, _last, speed in move.advance)
    shot = move.projectile
    assert shot.guard == "low"
    game = Match(interior, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 90)
    start = left.x
    other = {"stand_block": hold(4), "crouch_block": hold(1), "jump": NEUTRAL}[answer]
    _command(game, QCB_LIGHT, other)
    assert left.move.name == "special_evacuate_light"
    jumped, seen = False, set()
    for _ in range(160):
        near = any(abs(item.x - right.x) <= 30 * SUB for item in game.projectiles)
        frame = other
        if answer == "jump" and near and not jumped:
            frame, jumped = hold(8), True
        game.step(NEUTRAL, frame)
        seen.add(right.state)
    assert left.x < start                                                   # 처음보다 뒤에 있다
    expected = {"stand_block": FULL - shot.damage, "crouch_block": FULL - shot.chip, "jump": FULL}[answer]
    assert right.health == expected, seen
    assert ("block_crouch" in seen) == (answer == "crouch_block")
    assert jumped == (answer == "jump") and not game.projectiles


def test_interior_evacuate_at_the_wall_stays_inside(climate, interior):
    """검토 초점 2: 벽을 등진 행안부가 질서 있는 대피를 쓰면 벽 밖으로 나가지 않고 탄은 그대로 나온다. 좌우를 바꾸면 사람과
    탄의 자리가 거울이다."""
    low, high = match_module.WALL * SUB, (STAGE_W - match_module.WALL) * SUB
    one, other = Match(interior, climate, intro=False), Match(climate, interior, intro=False)
    one.fighters[0].x, one.fighters[1].x = low, low + 60 * SUB
    other.fighters[1].x, other.fighters[0].x = high, high - 60 * SUB
    most = 0
    for index, frame in enumerate(list(QCB_LIGHT) + [NEUTRAL] * 40):
        one.step(frame, NEUTRAL)
        other.step(NEUTRAL, frame)
        if index == len(QCB_LIGHT) - 1:
            assert one.fighters[0].move.name == other.fighters[1].move.name == "special_evacuate_light"
        assert one.fighters[0].x == low and other.fighters[1].x == high, index
        assert [shot.x for shot in one.projectiles] == [STAGE_W * SUB - shot.x for shot in other.projectiles], index
        most = max(most, len(one.projectiles))
    assert most == 1


def test_interior_alert_hits_a_jumping_opponent(climate, interior):
    """안전 점검 강 판: 확성기를 위로 들어 짧게 외쳐 머리 위를 친다(무적 없음, 강은 넘어뜨림). 키보드 →↓→ + 강은
    올려치기라(콤보 둘째 묶음) 강 판은 '바로 기술'(휴대폰 [기술] + ↓, 컴퓨터)로 낸다."""
    alert = interior.moves["special_alert_heavy"]
    assert len(alert.hits) == 1 and alert.invulnerable is None and alert.hits[0].knockdown
    assert not interior.moves["special_alert_light"].hits[0].knockdown and alert.projectile is None
    assert alert.hits[0].box[3] > interior.stats.hurt_stand[3]              # 타격 상자가 머리 위까지 올라간다
    game = Match(interior, climate, intro=False)
    left, right = game.fighters
    place(game, 14)
    until(game, lambda: right.state == "air", limit=10, right=hold(8))                   # 제자리에서 뛴다
    until(game, lambda: right.y >= 10 * SUB, limit=30)                                   # 오르는 중
    game.step(cpu_module.rise_frames(("main_heavy",))[0], NEUTRAL)
    assert left.move.name == "special_alert_heavy"
    height = right.y
    for _ in range(40):
        height = right.y
        game.step(NEUTRAL, NEUTRAL)
        if right.health < FULL:
            break
    assert right.health == FULL - alert.hits[0].damage
    assert height >= 24 * SUB                                               # 정점(34도트) 가까이에서 맞았다


def test_interior_super_is_a_shot_that_hits_five_times(climate, interior):
    """골든 타임(필살기): 최대 음량의 큰 소리 탄이 다섯 번 맞히고 마지막 타에 넘어뜨린다."""
    move = interior.moves["super"]
    assert not move.hits and move.projectile.hits == 5 and move.projectile.knockdown
    game = Match(interior, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 50)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super" and left.meter == 0
    seen = set()
    for _ in range(200):
        game.step(NEUTRAL, NEUTRAL)
        seen.add(right.state)
    assert right.health == FULL - 5 * move.projectile.damage and "fall" in seen


# ── 진화 보스(진화 보스 계획 과제 6) ──

@pytest.fixture(scope="module")
def middle_boss():
    return content.load_edition(DATA).bosses["boss_finance"]


@pytest.fixture(scope="module")
def last_boss():
    return content.load_edition(DATA).bosses["boss_budget"]


def test_boss_compound_lobs_more_coins_when_heavy(climate, middle_boss):
    """복리 효과(↓↘→): 금화 묶음이 포물선으로 난다. 약 2타·강 3타(더 멀리)·강화판 4타."""
    light, heavy, ex = (middle_boss.moves[f"special_compound_{version}"].projectile
                        for version in ("light", "heavy", "ex"))
    assert all(shot.drop and shot.rise and shot.effect == "coin_ex" for shot in (light, heavy, ex))
    assert (light.hits, heavy.hits, ex.hits) == (2, 3, 4) and heavy.speed > light.speed
    game = Match(middle_boss, climate, intro=False)
    place(game, 150, at=30)
    _both(game, QCF_LIGHT, ())
    until(game, lambda: game.projectiles, limit=30)
    heights = [y for _x, y in _flight(game)]
    assert max(heights) > heights[0] and heights[-1] < max(heights)


def test_boss_vault_pushes_far(climate, middle_boss):
    """튼튼한 곳간(↓↙←): 주판을 방패처럼 세워 밀고 나가는 2타. 둘째 타는 서서 장비 강의 두 배 넘게 밀어내고 강은 넘어뜨린다."""
    move = middle_boss.moves["special_vault_light"]
    assert len(move.hits) == 2 and move.advance and _stride(move) > 0
    assert move.hits[-1].push >= 2 * middle_boss.moves["stand_main_heavy"].hits[0].push
    assert middle_boss.moves["special_vault_heavy"].hits[-1].knockdown and not move.hits[-1].knockdown
    game = Match(middle_boss, climate, intro=False)
    left, right = game.fighters
    place(game, 30)
    _both(game, QCB_LIGHT, ())
    assert left.move.name == "special_vault_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


def test_boss_coin_rain_falls_from_above_and_hits_six_times(climate, middle_boss):
    """안정 성장(필살기): 하늘에서 쏟아지는 금화 비(위에서 떨어지는 큰 탄)가 서 있는 상대를 여섯 번 맞히고 넘어뜨린다."""
    rain = middle_boss.moves["super"].projectile
    assert rain.rise == 0 and rain.drop > 0 and rain.y >= 60 and rain.knockdown
    game = Match(middle_boss, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 40)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super"
    seen = set()
    for _ in range(240):
        game.step(NEUTRAL, NEUTRAL)
        seen.add(right.state)
    assert right.health == FULL - 6 * rain.damage and "fall" in seen


def test_boss_review_ribbon_is_a_straight_shot(climate, last_boss):
    """꼼꼼한 검토(↓↘→): 펜 창 끝에서 체크 리본이 곧게 난다. 강은 빠르고, 강화판은 큰 리본 3타."""
    light, heavy, ex = (last_boss.moves[f"special_review_{version}"].projectile for version in ("light", "heavy", "ex"))
    assert not light.drop and light.effect == heavy.effect == "ribbon" and heavy.speed > light.speed
    assert (ex.effect, ex.hits) == ("ribbon_ex", 3)
    game = Match(last_boss, climate, intro=False)
    left, right = game.fighters
    place(game, 90)
    _both(game, QCF_LIGHT, ())
    assert left.move.name == "special_review_light"
    run(game, 90)
    assert right.health == FULL - light.damage


def test_boss_motion_catches_a_strike_and_answers(climate, last_boss):
    """원안 가결(↓↙← + 약): 계산기 방패로 서서 장비 강을 받아넘기고 펜 창으로 되받아친다(기획처 시험과 같은 방식)."""
    game = Match(climate, last_boss, intro=False)
    left, right = game.fighters
    place(game, 26)
    _both(game, (NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT)
    assert right.move.name == "special_motion_light"
    until(game, lambda: left.state == "held", limit=20)
    damage = last_boss.moves["special_motion_light"].counter.damage
    assert (left.health, right.health, right.move.name) == (FULL - damage, last_boss.stats.health, "special_motion_hit")


def test_boss_super_is_nine_hits_from_tick_zero_invulnerable(climate, last_boss):
    """나라 살림(필살기): 펜 창 연타 뒤 방패로 밀치고 리본이 터지는 9타. 0틱부터 무적, 전진, 탄이 아니다."""
    move = last_boss.moves["super"]
    assert move.projectile is None and len(move.hits) == 9 and move.advance and move.invulnerable[0] == 0
    game = Match(last_boss, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 30)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


# ── 4단계 4묶음: 성평등가족부(기본형)·중소벤처기업부(돌진형) ──

@pytest.fixture(scope="module")
def family():
    return content.load_edition(DATA).characters["family"]


@pytest.fixture(scope="module")
def sme():
    return content.load_edition(DATA).characters["sme"]


def test_family_regards_is_a_slow_heart(climate, family):
    """따뜻한 안부(↓↘→): 하트 불씨를 띄워 보내는 느린 곧은 탄. 약 탄 속도는 기후부 바람 약의 절반이고 수명은 그 이하다.
    탄이 화면에 있는 동안 ↓↘→ + 단추는 특수기가 아니라 기본기로 나간다(검토 초점 5, 지금 규칙)."""
    heart = family.moves["special_regards_light"].projectile
    breeze = climate.moves["special_breeze_light"].projectile
    assert heart.effect == "heart" and not heart.drop
    assert heart.speed * 2 == breeze.speed and heart.life <= breeze.life
    assert family.moves["special_regards_ex"].projectile.effect == "heart_ex"
    assert family.moves["special_regards_ex"].projectile.hits == 2
    game = Match(family, climate, intro=False)
    left, right = game.fighters
    place(game, 160, at=40)
    _command(game, QCF_LIGHT)
    assert left.move.name == "special_regards_light"
    until(game, lambda: len(game.projectiles) == 1 and left.state != "attack", limit=60)
    _command(game, QCF_LIGHT)
    assert len(game.projectiles) == 1 and left.move is not None and left.move.name == "stand_main_light"


def test_family_fence_reaches_behind_while_gliding_forward(climate, family):
    """든든한 울타리(↓↙←): 불꽃 몸을 둥글게 부풀려 감싸며 앞으로 미끄러지는 1타. 판정이 몸 앞에서 몸 뒤 끝까지 넓어 판정이
    켜질 때 몸 바로 뒤에 붙은 상대도 맞는다. 강은 넘어뜨린다. 전진은 5단계 ① 과제 5에서 더했다(손발이 짧고 돌진이 없는
    유일한 캐릭터라 아무 단추 대역에게 65% 안팎으로 졌다)."""
    light, heavy = family.moves["special_fence_light"], family.moves["special_fence_heavy"]
    assert len(light.hits) == 1 and light.advance and heavy.advance
    assert all(last < hit.active[0] + 2 for _first, last, _speed in light.advance for hit in light.hits)
    assert light.hits[0].box[0] <= family.stats.hurt_stand[0]
    assert heavy.hits[0].knockdown and not light.hits[0].knockdown
    game = Match(family, climate, intro=False)
    left, right = game.fighters
    place(game, 60)
    start = left.x
    _command(game, QCB_LIGHT)
    assert left.move.name == "special_fence_light"
    while left.move_tick < light.hits[0].active[0] - 1:                 # 판정이 켜지기 직전까지 미끄러진다
        game.step(NEUTRAL, NEUTRAL)
    assert left.x > start
    right.x = left.x - 14 * SUB                                         # 등 뒤로 바짝 붙는다(몸 폭만큼)
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - light.hits[0].damage


def test_family_balance_rises_from_tick_zero_invulnerable(climate, family):
    """일·가정 양립(↓ 모았다 ↑): 빨강·파랑 두 팔을 차례로 쳐올리는 대공 2타. 0틱부터 무적, 강은 넘어뜨린다."""
    light, heavy = family.moves["special_balance_light"], family.moves["special_balance_heavy"]
    assert len(light.hits) == 2 and light.invulnerable[0] == 0 and heavy.invulnerable[0] == 0
    assert heavy.hits[-1].knockdown and not light.hits[-1].knockdown
    game = Match(family, climate, intro=False)
    left, right = game.fighters
    place(game, 14)
    rise(game, "main_light", NEUTRAL)
    assert left.move.name == "special_balance_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in light.hits)


@pytest.mark.parametrize("guard", [4, 1])
def test_sme_startup_must_be_blocked_crouching(climate, sme, guard):
    """스타트업(↓↘→): 로켓 운동화로 낮게 쏘아 나가는 돌진 1타. 서서 막으면 맞고 앉아 막으면 막힌다. 강은 넘어뜨리고 더 멀리
    간다. 강화판은 2타다."""
    light, heavy, ex = (sme.moves[f"special_startup_{version}"] for version in ("light", "heavy", "ex"))
    assert (len(light.hits), len(heavy.hits), len(ex.hits)) == (1, 1, 2)
    assert all(hit.guard == "low" for move in (light, heavy, ex) for hit in move.hits)
    assert _stride(heavy) > _stride(light) > 0
    assert heavy.hits[-1].knockdown and not light.hits[-1].knockdown
    game = Match(sme, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 40)
    _both(game, QCF_LIGHT, (hold(guard),) * 3)
    assert left.move.name == "special_startup_light"
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
    hit = light.hits[0]
    assert right.health == FULL - (hit.damage if guard == 4 else hit.chip)


@pytest.mark.parametrize("mirrored", [False, True])
def test_sme_startup_stops_at_a_cornered_opponent(climate, sme, mirrored):
    """검토 초점 4: 벽에 몰린 상대에게 스타트업 강을 쓰면 상대를 지나치거나 겹치지 않고 멈춘다. 좌우를 바꾸면 거울이다."""
    low, high = match_module.WALL * SUB, (STAGE_W - match_module.WALL) * SUB
    one, other = Match(sme, climate, intro=False), Match(climate, sme, intro=False)
    one.fighters[1].x, one.fighters[0].x = high, high - 40 * SUB
    other.fighters[0].x, other.fighters[1].x = low, low + 40 * SUB
    frames = [hold(2), hold(3), tap(6, "main_heavy")] + [NEUTRAL] * 60
    for frame in frames:
        one.step(frame, NEUTRAL)
        other.step(NEUTRAL, frame)
    attacker, target = (other.fighters[1], other.fighters[0]) if mirrored else one.fighters
    need = (attacker.stats.width + target.stats.width) * SUB // 2
    assert target.health < FULL                                          # 닿았다
    assert abs(target.x - attacker.x) >= need
    assert (attacker.x < target.x) != mirrored
    assert STAGE_W * SUB - one.fighters[0].x == other.fighters[1].x
    assert STAGE_W * SUB - one.fighters[1].x == other.fighters[0].x


@pytest.mark.parametrize("guard", [1, 4])
def test_sme_market_must_be_blocked_standing(climate, sme, guard):
    """판로 개척(↓↙←): 뛰어올라 노트북을 비스듬히 내리꽂는다(판정은 땅). 앉아 막으면 맞고 서서 막으면 막힌다. 전진한다."""
    move = sme.moves["special_market_light"]
    assert len(move.hits) == 1 and move.hits[0].guard == "high" and move.advance
    game = Match(sme, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 30)
    start = left.x
    _both(game, QCB_LIGHT, (hold(guard),) * 3)
    assert left.move.name == "special_market_light"
    while left.state == "attack":
        game.step(NEUTRAL, hold(guard))
    hit = move.hits[0]
    assert right.health == FULL - (hit.damage if guard == 1 else hit.chip)
    assert left.x > start


def test_sme_invest_rises_from_tick_zero_invulnerable(climate, sme):
    """투자 유치(↓ 모았다 ↑): 로켓으로 솟구치며 노트북을 쳐올리는 대공 2타(0틱부터 무적)."""
    move = sme.moves["special_invest_light"]
    assert len(move.hits) == 2 and move.invulnerable[0] == 0 and move.hits[-1].knockdown
    game = Match(sme, climate, intro=False)
    left, right = game.fighters
    place(game, 14)
    rise(game, "main_light", NEUTRAL)
    assert left.move.name == "special_invest_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


@pytest.mark.parametrize("who, hits", [("family", 7), ("sme", 6)])
def test_family_and_sme_supers_rush_through_every_hit(climate, who, hits):
    """가족 친화(7타)·강소기업(6타): 0틱부터 무적으로 시작해 전진하며 치는 연타(탄이 아니다)."""
    character = content.load_edition(DATA).characters[who]
    move = character.moves["super"]
    assert move.projectile is None and len(move.hits) == hits and move.advance and move.invulnerable[0] == 0
    game = Match(character, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 30)
    _command(game, [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")])
    assert left.move.name == "super" and left.meter == 0
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


# ── 4단계 4묶음: 해양수산부(잡기형, 붙잡기 필살기) ──

@pytest.fixture(scope="module")
def ocean():
    return content.load_edition(DATA).characters["ocean"]


SUPER_INPUT = [hold(direction) for direction in (2, 3, 6, 2, 3)] + [tap(6, "main_heavy")]


def test_ocean_net_throws_a_blocking_opponent(climate, ocean):
    """그물 한가득(↓↘→): 붙잡기 특수기. 막는 중에도 잡히고, 잡힌 쪽은 붙들렸다가 넘어지며 그 타의 피해만큼 준다."""
    move = ocean.moves["special_net_heavy"]
    game = Match(ocean, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 24)
    _command(game, (hold(2), hold(3), tap(6, "main_heavy")), hold(4))
    assert left.move.name == "special_net_heavy"
    until(game, lambda: right.state == "held", limit=30, right=hold(4))
    until(game, lambda: right.state == "fall", limit=60)
    assert right.health == FULL - move.hits[0].damage
    assert left.move.name == "special_net_toss"


def test_ocean_super_grabs_and_throws(climate, ocean):
    """만선 귀항(필살기): 붙잡기 필살기. 기력 100으로 닿는 거리에 선 상대를 잡아 던지고 기력이 0이 된다. 0틱부터 무적이라
    같은 때 들어온 상대 타격을 맞지 않는다."""
    move = ocean.moves["super"]
    assert move.throw and move.toss == "super_toss" and move.invulnerable[0] == 0 and move.cost == 100
    game = Match(ocean, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 22)
    _command(game, SUPER_INPUT[:-1])
    game.step(SUPER_INPUT[-1], tap(5, "main_light"))                      # 같은 틱에 상대가 친다
    assert left.move.name == "super" and left.meter == 0
    until(game, lambda: right.state == "held", limit=70)
    until(game, lambda: right.state == "fall", limit=80)
    assert left.health == ocean.stats.health and right.health == FULL - move.hits[0].damage


@pytest.mark.parametrize("target", ["air", "down", "blockstun"])
def test_ocean_super_misses_an_airborne_or_downed_opponent(climate, ocean, target):
    """검토 초점 2: 뛰는 상대·넘어진 상대·막고 난 경직 중인 상대는 만선 귀항이 잡지 않는다(지금 붙잡기 규칙). 기력은 쓴다.
    넘어뜨리기·막기 경직은 잡는 판정이 켜지기 한 틱 전에 직접 준다."""
    move = ocean.moves["super"]
    game = Match(ocean, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    place(game, 20)
    rise = climate.moves["special_rise_heavy"].hits[0]
    jab = climate.moves["stand_main_light"].hits[0]
    other = hold(8) if target == "air" else NEUTRAL
    _command(game, SUPER_INPUT, other)
    assert left.move.name == "super" and left.meter == 0
    held, given = False, False
    while left.state == "attack":
        if not given and target != "air" and left.move_tick >= move.hits[0].active[0] - 1:
            right.take_hit(rise if target == "down" else jab, blocked=target == "blockstun", toward=1)
            given = True
        game.step(NEUTRAL, other)
        held = held or right.state == "held"
    assert not held and (left.move is None or left.move.name != "super_toss")


@pytest.mark.parametrize("first, second", [("ocean", "unification"), ("unification", "ocean")])
def test_ocean_and_unification_grabs_on_the_same_tick_break_each_other(first, second):
    """검토 초점 3: 해수부 그물 한가득과 통일부 교류 협력이 같은 틱에 닿으면 둘 다 풀린다(피해 0, 붙들린 적 없음). 좌우를 바꾸면
    자리가 거울이다."""
    edition = content.load_edition(DATA)
    one = _same_tick_grabs(edition.characters[first], edition.characters[second])
    other = _same_tick_grabs(edition.characters[second], edition.characters[first])
    for (xs, states, health), (mirror_xs, _states, _health) in zip(one, other):
        assert "held" not in states and health == (FULL, FULL), states
        assert xs == (STAGE_W * SUB - mirror_xs[1], STAGE_W * SUB - mirror_xs[0])


@pytest.mark.parametrize("guard", [4, 1])
def test_ocean_wave_must_be_blocked_crouching_and_dies_short(climate, ocean, interior, guard):
    """깨끗한 바다(↓↙←): 노로 바닥을 쳐 보내는 낮은 파도(짧게 사는 낮은 탄). 서서 막으면 맞고 앉아 막으면 막힌다. 수명은
    행안부 안내 방송 약 이하다."""
    light = ocean.moves["special_wave_light"].projectile
    assert light.effect == "wave" and light.guard == "low" and not light.drop
    assert light.life <= interior.moves["special_announce_light"].projectile.life
    assert ocean.moves["special_wave_ex"].projectile.effect == "wave_ex"
    game = Match(ocean, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 50)
    _both(game, QCB_LIGHT, (hold(guard),) * 3)
    assert left.move.name == "special_wave_light"
    run(game, 60, NEUTRAL, hold(guard))
    assert right.health == FULL - (light.damage if guard == 4 else light.chip)
    assert not game.projectiles


def test_ocean_spin_hits_front_above_and_behind(climate, ocean):
    """뱃길 안전(↓ 모았다 ↑): 노를 머리 위에서 한 바퀴 돌려 앞·위·뒤를 차례로 치는 3타. 무적 없음, 마지막 타가 넘어뜨린다."""
    move = ocean.moves["special_spin_light"]
    assert len(move.hits) == 3 and move.invulnerable is None and move.hits[-1].knockdown
    front, above, behind = (hit.box for hit in move.hits)
    assert front[2] > 0 and above[3] > ocean.stats.hurt_stand[3] and behind[0] < ocean.stats.hurt_stand[0]
    game = Match(ocean, climate, intro=False)
    left, right = game.fighters
    place(game, 16)
    rise(game, "main_light", NEUTRAL)
    assert left.move.name == "special_spin_light"
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health < FULL


# ── 4묶음 최종 검토 I1: 경직이 풀린 직후에는 잡히지 않는다(설계 4절 '맞거나 막은 직후') ──

def _linked_grab(attacker, climate, follow, prefix: str, gap: int, meter: int, defend, after) -> tuple:
    """오른쪽 벽에 선 기후부에게 서서 약을 닿게 한 뒤 붙잡기(follow)를 이어 넣는다. (기술이 나갔나, 잡혔나)."""
    game = Match(attacker, climate, intro=False)
    left, right = game.fighters
    left.meter = meter
    _against_right_wall(game, gap)
    game.step(tap(5, "main_light"), defend)
    for _ in range(12):
        if left.connected:
            break
        game.step(NEUTRAL, defend)
    assert left.connected and right.state in ("block_stand", "hit_high"), right.state
    frames, started, held = list(follow), False, False
    for _ in range(120):
        game.step(frames.pop(0) if frames else NEUTRAL, after if started else defend)
        started = started or (left.move is not None and left.move.name.startswith(prefix))
        held = held or right.state == "held"
        if started and left.state != "attack":
            break
    return started, held


QCF_HEAVY = (hold(2), hold(3), tap(6, "main_heavy"))


@pytest.mark.parametrize("who, follow, prefix, gap, meter", [
    ("ocean", SUPER_INPUT, "super", 20, 100), ("ocean", QCF_HEAVY, "special_net_heavy", 20, 0),
    ("unification", QCF_HEAVY, "special_hold_heavy", 16, 0)])
@pytest.mark.parametrize("defend, after", [(hold(4), hold(4)), (hold(4), hold(7)), (NEUTRAL, hold(8))],
                         ids=["block-keep", "block-jump", "hit-jump"])
def test_a_grab_linked_after_a_normal_does_not_catch_as_stun_ends(climate, who, follow, prefix, gap, meter, defend,
                                                                    after):
    """최종 검토 I1: 막히거나 맞은 약 기본기에서 이어 넣은 붙잡기(만선 귀항·그물 한가득 강·교류 협력 강)는 경직이 풀리는
    첫 틱에 잡지 못한다. 경직이 끝난 뒤 잠깐(GRAB_GUARD_TICKS) 잡히지 않아, 막고 있든 뛰어 빠지든 잡히지 않는다."""
    character = content.load_edition(DATA).characters[who]
    started, held = _linked_grab(character, climate, follow, prefix, gap, meter, defend, after)
    assert started and not held


def test_a_standing_blocker_is_still_grabbed_after_the_guard(climate, ocean):
    """설계 4절 그대로: 경직 없이 막기 자세로 서 있기만 한 상대는 붙잡기 특수기에 잡힌다(보호는 경직 직후에만)."""
    game = Match(ocean, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 20)
    run(game, 20, NEUTRAL, hold(4))
    _command(game, QCF_HEAVY, hold(4))
    until(game, lambda: right.state == "held", limit=30, right=hold(4))


# ── 4단계 5묶음: 농림축산식품부(기본형)·보건복지부(빠른 연타형) ──

@pytest.fixture(scope="module")
def agriculture():
    return content.load_edition(DATA).characters["agriculture"]


@pytest.fixture(scope="module")
def welfare():
    return content.load_edition(DATA).characters["welfare"]


def _harvest_against(attacker, defender, *, stand_up: bool, mirrored: bool) -> tuple:
    """제철 수확 약을 벽에 등을 댄 상대에게 낸다. 상대는 앉아 막다가 stand_up이면 첫 타를 막은 뒤 서서 막는다.
    (막은 피해 합, 끝난 뒤 상대 x)를 돌려준다."""
    game = Match(defender, attacker, intro=False) if mirrored else Match(attacker, defender, intro=False)
    me, target = (game.fighters[1], game.fighters[0]) if mirrored else game.fighters
    low, high = match_module.WALL * SUB, (STAGE_W - match_module.WALL) * SUB
    if mirrored:
        target.x, me.x = low, low + 20 * SUB
    else:
        target.x, me.x = high, high - 20 * SUB
    guard = hold(1)
    frames = list(QCF_LIGHT)
    blocked_first = False
    for tick in range(120):
        mine = frames.pop(0) if frames else NEUTRAL
        game.step(*((guard, mine) if mirrored else (mine, guard)))
        if target.state == "block_crouch":
            blocked_first = True
        if stand_up and blocked_first:
            guard = hold(4)
        if tick > 10 and me.state != "attack":
            break
    return FULL - target.health, target.x


@pytest.mark.parametrize("mirrored", [False, True])
def test_a_mixed_special_can_be_blocked_by_standing_up_in_time(climate, agriculture, mirrored):
    """검토 초점 3: 제철 수확 첫 타를 앉아 막고 둘째 타 전에 서면 둘 다 막혀 깎임뿐이고, 끝까지 앉아 있으면 둘째 타를 맞는다.
    좌우를 바꾸면 거울이다."""
    first, second = agriculture.moves["special_harvest_light"].hits
    stood, x_stood = _harvest_against(agriculture, climate, stand_up=True, mirrored=mirrored)
    stayed, _x = _harvest_against(agriculture, climate, stand_up=False, mirrored=mirrored)
    assert stood == first.chip + second.chip
    assert stayed == first.chip + second.damage
    other, x_other = _harvest_against(agriculture, climate, stand_up=True, mirrored=not mirrored)
    assert other == stood and x_stood == STAGE_W * SUB - x_other


@pytest.mark.parametrize("move_name", ["special_vigor_light", "super"])
def test_agriculture_vigor_and_super_rise_from_tick_zero_invulnerable(climate, agriculture, move_name):
    """농촌 활력(↓ 모았다 ↑)·밥심(필살기)은 0틱부터 무적이고 모든 타가 맞는다."""
    move = agriculture.moves[move_name]
    assert move.invulnerable[0] == 0
    game = Match(agriculture, climate, intro=False)
    left, right = game.fighters
    if move_name == "super":
        left.meter = 100
        place(game, 30)
        _command(game, SUPER_INPUT)
    else:
        place(game, 14)
        rise(game, "main_light", NEUTRAL)
    assert left.move.name == move_name
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
    assert right.health == FULL - sum(hit.damage for hit in move.hits)


@pytest.mark.parametrize("version, button", [("light", "main_light"), ("heavy", "main_heavy")])
def test_welfare_visit_leaves_welfare_free_first_on_block(climate, welfare, version, button):
    """찾아가는 복지(↓↙←): 종종걸음으로 다가가 치는 2타. 서서 막은 상대보다 복지부가 먼저 움직일 수 있다."""
    game = Match(welfare, climate, intro=False)
    left, right = game.fighters
    _against_right_wall(game, 34)
    _both(game, (hold(2), hold(1), tap(4, button)), (hold(4),) * 3)
    assert left.move.name == f"special_visit_{version}"
    blocked = False
    for _ in range(120):
        game.step(NEUTRAL, hold(4))
        blocked = blocked or right.state == "block_stand"
        if left.actionable():
            break
    assert blocked and left.actionable() and not right.actionable()
    assert right.health == FULL - sum(hit.chip for hit in welfare.moves[f"special_visit_{version}"].hits)


def _super_damage(welfare, climate, gap: int, cornered: bool) -> tuple:
    """국민 건강을 gap 도트에서 낸다. (첫 타가 닿았나, 준 피해)."""
    game = Match(welfare, climate, intro=False)
    left, right = game.fighters
    left.meter = 100
    if cornered:
        _against_right_wall(game, gap)
    else:
        place(game, gap)
    _command(game, SUPER_INPUT)
    move = welfare.moves["super"]
    first_drop = None                                    # 처음 체력이 깎인 틱(그 틱까지 돈 동작 틱)
    while left.state == "attack":
        game.step(NEUTRAL, NEUTRAL)
        if first_drop is None and right.health < FULL:
            first_drop = left.move_tick
    return first_drop is not None and first_drop <= move.hits[0].active[1], FULL - right.health


@pytest.mark.parametrize("cornered", [False, True])
def test_welfare_super_lands_all_twelve_hits(climate, welfare, cornered):
    """검토 초점 4: 국민 건강은 첫 타가 닿는 가장 먼 거리에서 맞혀도, 벽에 몰린 상대에게 맞혀도 열두 타가 모두 맞는다."""
    move = welfare.moves["super"]
    assert len(move.hits) == 12
    farthest = next(gap for gap in range(80, 10, -1) if _super_damage(welfare, climate, gap, cornered)[0])
    assert _super_damage(welfare, climate, farthest, cornered)[1] == sum(hit.damage for hit in move.hits), farthest


def test_welfare_never_heals(climate, welfare):
    """설계 5절 '초안에서 바꾼 씨앗': 복지부는 체력을 회복하지 않는다. 모든 특수기·필살기를 써도 체력이 오르지 않는다."""
    for motion, versions in welfare.commands.items():
        for name in set(versions.values()):
            game = Match(welfare, climate, intro=False)
            left, right = game.fighters
            left.health, left.meter = 200, 100
            place(game, 24)
            left.begin_toss(name)
            seen = [left.health]
            for _ in range(200):
                game.step(NEUTRAL, NEUTRAL)
                seen.append(left.health)
            assert all(later <= earlier for earlier, later in zip(seen, seen[1:])), (name, seen)


# ── 4단계 5묶음: 법무부(받아넘기기형, 받아넘기기 필살기) ──

@pytest.fixture(scope="module")
def justice():
    return content.load_edition(DATA).characters["justice"]


def _justice_super_then(justice, other, frames, gap: int, *, mirrored: bool = False, ticks: int = 150,
                        at: int = 150, health: int | None = None, hold_frame=None, target_meter: int = 0) -> dict:
    """기력 100의 법무부가 gap 도트에서 필살기를 넣고 화면 멈춤이 끝난 뒤 상대가 frames를 차례로 낸다. 결과 사전.

    hold_frame은 frames 밖(필살기 입력·멈춤 동안과 frames가 끝난 뒤)에 상대가 누르고 있을 입력, health·target_meter는 상대
    체력·기력을 미리 맞출 때. 결과의 caught는 받아넘김이 있었는지(match.caught), late_catch는 법무부 타격이 닿은
    뒤에도 받는 창이 열려 있던 틱이 있었는지, airborne은 맞은 틱에 상대가 공중이었는지, xs_seen은 지난 모든 틱의 두 x.
    """
    game = Match(other, justice, intro=False) if mirrored else Match(justice, other, intro=False)
    me, target = (game.fighters[1], game.fighters[0]) if mirrored else game.fighters
    place(game, gap, at)
    me.meter = 100
    if health is not None:
        target.health = health
    target.meter = target_meter
    rest = hold_frame or NEUTRAL
    for frame in SUPER_INPUT:
        game.step(*((rest, frame) if mirrored else (frame, rest)))
    started = me.move is not None and me.move.name == "super"
    spent = me.meter
    until(game, lambda: game.freeze == 0, limit=70, **({"left": rest} if mirrored else {"right": rest}))
    queue, tossed, late_catch, airborne, xs_seen = list(frames), False, False, False, []
    for _ in range(ticks):
        before = target.health
        mine = queue.pop(0) if queue else rest
        game.step(*((mine, NEUTRAL) if mirrored else (NEUTRAL, mine)))
        tossed = tossed or (me.move is not None and me.move.name == "super_toss")
        late_catch = late_catch or (me.move is not None and me.move.name == "super" and bool(me.connected)
                                    and me.catching())
        airborne = airborne or (target.health < before and target.y > 0)
        xs_seen.append((game.fighters[0].x, game.fighters[1].x))
    return {"started": started, "spent": spent, "tossed": tossed, "me": me.health, "target": target.health,
            "xs": (game.fighters[0].x, game.fighters[1].x), "caught": game.caught, "late_catch": late_catch,
            "airborne": airborne, "xs_seen": xs_seen, "game": game, "target_fighter": target}


# ── 2026-11-22 치면서 받기: 저울을 내밀며 나가 맞히면 받아넘김과 같은 마무리, 그 사이 닿는 타격은 받는다 ──

def test_justice_super_strike_tosses_an_idle_opponent(climate, justice):
    result = _justice_super_then(justice, climate, [], 40)
    assert result["started"] and result["tossed"] and result["caught"] is None     # 받은 것이 아니라 친 것이다
    assert (result["me"], result["target"]) == (FULL, FULL - 30)


def test_justice_super_blocked_costs_only_chip(climate, justice):
    """벽에 붙어 뒤로 막는 상대: 깎는 피해 1만 들고 넘기지 않는다. 막힌 뒤에는 받는 창이 닫힌다."""
    wall = STAGE_W - match_module.WALL - 40
    result = _justice_super_then(justice, climate, [], 40, at=wall, hold_frame=hold(4))
    assert result["target"] == FULL - 1 and not result["tossed"] and not result["late_catch"]


def test_justice_super_strike_is_scaled_in_a_combo(climate, justice):
    """서서 약 → 사슬 서서 강 → 이어 넣은 법 앞에 평등: 콤보 세 번째 동작이라 30이 보정(85%)으로 준다(검토 중요 4: 두 번째
    동작은 보정이 100%라 가려내지 못했다). 받아넘긴 30은 콤보 첫 타격이라 줄지 않는다."""
    assert match_module.combo_damage(30, 3) < 30
    game = Match(justice, climate, intro=False)
    me, target = game.fighters
    place(game, 14)
    me.meter = 100
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: bool(me.connected), limit=20)
    game.step(tap(5, "main_heavy"), NEUTRAL)
    until(game, lambda: me.move.name == "stand_main_heavy" and bool(me.connected), limit=30)
    for frame in SUPER_INPUT:
        game.step(frame, NEUTRAL)
    assert me.move.name == "super"
    until(game, lambda: me.move is not None and me.move.name == "super_toss", limit=120)
    light = justice.moves["stand_main_light"].hits[0].damage
    heavy = justice.moves["stand_main_heavy"].hits[0].damage
    dealt = (match_module.combo_damage(light, 1) + match_module.combo_damage(heavy, 2)
             + match_module.combo_damage(30, 3))
    assert target.health == FULL - dealt


def test_justice_super_strike_can_ko(climate, justice):
    result = _justice_super_then(justice, climate, [], 40, health=10, ticks=60)
    assert result["target"] == 0
    assert result["game"].super_finish is not None         # 초필살기 마무리 연출(검토 사소: 전에는 단언하지 않았다)
    until(result["game"], lambda: result["game"].phase != "fight", limit=400)


def test_justice_super_strike_at_the_wall_stays_on_stage(climate, justice):
    wall = STAGE_W - match_module.WALL - 40
    result = _justice_super_then(justice, climate, [], 40, at=wall, ticks=200)
    assert result["tossed"] and result["target"] == FULL - 30
    low, high = match_module.WALL * SUB, (STAGE_W - match_module.WALL) * SUB
    assert all(low <= x <= high for pair in result["xs_seen"] for x in pair)
    # 무대 안은 _keep_apart가 늘 지키므로, 넘기는 쪽을 따로 본다(검토 사소): 상대는 법무부를 넘어 반대편으로 가지 않고
    # 벽 쪽(법무부가 보는 쪽)에 떨어진다. 붙든 동안은 법무부 손 앞으로 끌려온다(잡기가 진짜 붙잡아 던지게 2026-11-27)
    assert all(left < right for left, right in result["xs_seen"])
    assert result["xs_seen"][-1][1] == high


def test_justice_super_strike_on_a_jumper_lands_them(climate, justice):
    """앞으로 뛰어드는 상대를 저울이 공중에서 맞힌다: 붙들렸다 떨어져 땅에서 다시 움직인다."""
    result = _justice_super_then(justice, climate, [NEUTRAL] * JUMPER_DELAY + [hold(9)] * 6, JUMPER_GAP, ticks=200)
    target = result["target_fighter"]
    assert result["airborne"] and result["target"] == FULL - 30
    assert target.grounded() and target.actionable()


def _trade_before_the_window(justice, climate, justice_left: bool) -> tuple:
    """저울이 켜진 첫 틱(받는 창 전, 무적 없음)에 상대 강과 서로 닿는다. (법무부 체력, 상대 체력, 법무부 상태, 상대 상태, 법무부 동작)."""
    game = Match(justice, climate, intro=False) if justice_left else Match(climate, justice, intro=False)
    me, target = (game.fighters[0], game.fighters[1]) if justice_left else (game.fighters[1], game.fighters[0])
    place(game, 20)
    final, heavy = justice.moves["super"], climate.moves["stand_main_heavy"]
    me.state, me.move, me.move_tick, me.connected = "attack", final, final.hits[0].active[0], set()
    target.state, target.move, target.move_tick, target.connected = "attack", heavy, heavy.hits[0].active[0], set()
    assert not me.catching() and me.active_hits() and target.active_hits()
    game._resolve_hits()
    return me.health, target.health, me.state, target.state, me.move.name if me.move is not None else None


def test_justice_super_trade_before_the_window_is_mirrored(climate, justice):
    """검토 중요 1: 받는 창 전(10~12틱)에 서로 때리면 좌우와 상관없이 둘 다 보통 타격으로 맞는다(붙들어 넘기지 않는다)."""
    left, right = _trade_before_the_window(justice, climate, True), _trade_before_the_window(justice, climate, False)
    assert left == right
    heavy = climate.moves["stand_main_heavy"].hits[0].damage
    assert left[:2] == (FULL - heavy, FULL - 30) and "held" not in left[2:4] and left[4] != "super_toss"


def test_a_catching_special_strike_is_not_a_super_finish(climate):
    """검토 사소(2026-11-23): 받는 창과 타격을 함께 가진 동작이 초필살기가 아니면, 맞혀 넘겨도 초필살기 마무리(큰 별·
    super_finish·'crash' 소리)가 아니다. 지금은 법 앞에 평등뿐이지만 특수기에 같은 짜임을 두는 날을 위해 지킨다."""
    heavy = climate.moves["stand_main_heavy"]
    catching = replace(heavy, name="special_catching", counter=content.Counter((0, heavy.total - 1), 12, "throw_toss", 0))
    variant = replace(climate, moves={**climate.moves, "special_catching": catching})
    game = Match(variant, climate, intro=False)
    me, target = game.fighters
    place(game, 20)
    me.state, me.move, me.move_tick, me.connected = "attack", catching, catching.hits[0].active[0], set()
    assert me.active_hits() and target.hurtbox() is not None
    game._resolve_hits()
    assert target.state == "held" and me.move.name == "throw_toss"          # 맞혀 넘기기는 그대로
    assert game.super_finish is None and "crash" not in game.sounds
    assert [effect.name for effect in game.effects] == ["hit_star"]


def test_justice_supers_catching_each_other_both_let_go(justice):
    """검토 중요 2: 법무부끼리 같은 틱에 서로의 받는 창에 저울이 닿으면 서로 잡기처럼 둘 다 풀린다(오류로 멈추지 않는다)."""
    game = Match(justice, justice, intro=False)
    place(game, 20)
    final = justice.moves["super"]
    for fighter in game.fighters:
        fighter.state, fighter.move, fighter.move_tick, fighter.connected = "attack", final, final.counter.window[0] + 2, set()
    assert all(fighter.catching() and fighter.active_hits() for fighter in game.fighters)
    game._resolve_hits()
    assert game.caught is None
    for fighter in game.fighters:
        assert fighter.health == FULL and fighter.state != "held" and fighter.move.name == "super"
        assert not fighter.catching()


def test_justice_super_strike_and_a_caught_strike_on_one_tick_deal_once(climate, justice):
    """같은 틱에 법무부 저울과 상대 강이 서로 닿으면 받아넘김 하나만 일어난다(30이 두 번 들지 않는다, 받음이 먼저다)."""
    game = Match(justice, climate, intro=False)
    me, target = game.fighters
    place(game, 20)
    final, heavy = justice.moves["super"], climate.moves["stand_main_heavy"]
    me.state, me.move, me.move_tick, me.connected = "attack", final, final.counter.window[0] + 2, set()
    target.state, target.move, target.move_tick, target.connected = "attack", heavy, heavy.hits[0].active[0], set()
    assert me.catching() and me.active_hits() and target.active_hits()
    game._resolve_hits()
    assert game.caught is not None and me.move.name == "super_toss"
    assert (me.health, target.health) == (FULL, FULL - 30)


# 받는 창에 상대 강이 닿게 하는 자리·때(법무부 저울보다 상대 강이 먼저 닿는다. 시험을 쓸 때 맞췄다)
CATCH_GAP, CATCH_DELAY = 64, 4
JUMPER_GAP, JUMPER_DELAY = 56, 2       # 멈춤 뒤 앞으로 뛰어드는 상대가 저울 타격 틱에 공중에 있게
DEFENSE_GAP, DEFENSE_DELAY = 24, 0     # 국방부 필살기 첫 타가 받는 창에 닿게


def _catch_in_window(justice, climate, mirrored: bool) -> tuple:
    """멈춤이 끝나고 CATCH_DELAY틱 뒤 상대가 강을 누른다. (받았나, 법무부 체력, 상대 체력, 끝난 뒤 둘 사이)."""
    result = _justice_super_then(justice, climate, [NEUTRAL] * CATCH_DELAY + [tap(5, "main_heavy")], CATCH_GAP,
                                 mirrored=mirrored)
    left, right = result["xs"]
    return result["caught"] is not None, result["me"], result["target"], abs(left - right)


def test_justice_super_catches_a_strike_in_the_window(climate, justice):
    """나가는 동안 상대 강이 닿으면 받아넘긴다: 상대만 30 줄고 법무부는 그대로. 좌우를 바꾸어도 결과(체력·둘 사이)가 같다."""
    left, right = _catch_in_window(justice, climate, False), _catch_in_window(justice, climate, True)
    assert left == right
    assert left[:3] == (True, FULL, FULL - justice.moves["super"].counter.damage)


def test_justice_super_stops_the_rest_of_a_caught_super(justice):
    """검토 초점 2: 받는 창에 국방부 필살기 첫 타가 닿으면 받아 되받아치고, 국방부의 나머지 타는 나오지 않는다."""
    defense = content.load_edition(DATA).characters["defense"]
    result = _justice_super_then(justice, defense, [NEUTRAL] * DEFENSE_DELAY + SUPER_INPUT, DEFENSE_GAP, ticks=200,
                                 target_meter=100)
    assert result["caught"] is not None and result["me"] == FULL
    assert result["target"] == FULL - justice.moves["super"].counter.damage



@pytest.mark.parametrize("kind", ["throw", "ocean_super", "breeze"])
def test_justice_super_does_not_catch_grabs_or_shots(climate, justice, kind):
    """검토 초점 1: 기본 잡기·해수부 만선 귀항(붙잡기 필살기)·기후부 바람(탄)은 받아넘기지 않는다(설계 4절). 탄은 법무부가
    맞는다. 잡기는 저울이 닿는 거리라 같은 틱이면 타격이 이긴다(받아넘김은 아니다)."""
    edition = content.load_edition(DATA)
    if kind == "throw":
        result = _justice_super_then(justice, climate, [hold(6)] * 4 + [tap(6, "main_heavy")], 12)
    elif kind == "ocean_super":
        result = _justice_super_then(justice, edition.characters["ocean"], SUPER_INPUT, 20, target_meter=100)
    else:
        result = _justice_super_then(justice, climate, list(QCF_LIGHT), 90)
    assert result["started"] and result["spent"] == 0 and result["caught"] is None
    if kind == "breeze":
        assert result["me"] < FULL


def test_justice_super_whiffs_with_a_long_recovery(climate, justice):
    """아무도 닿지 않으면 상대는 그대로이고, 받는 창은 타격 끝에 닫히며 그 뒤 빈틈이 16틱 이상이다."""
    final = justice.moves["super"]
    assert final.counter.window[1] == final.hits[-1].active[1]
    assert final.total - 1 - final.counter.window[1] >= 16
    result = _justice_super_then(justice, climate, [], 120)
    assert result["target"] == FULL and not result["tossed"] and result["caught"] is None


@pytest.mark.parametrize("button, cornered", [("main_light", False), ("main_heavy", False), ("main_light", True),
                                              ("main_heavy", True)])
def test_repeated_visits_do_not_lock_a_blocker(climate, welfare, button, cornered):
    """5묶음 최종 검토 I1: 찾아가는 복지를 막힐 때마다 곧바로 다시 넣어도, 막는 상대가 그 사이에 한 번은 움직일 수 있게
    풀린다(막혀도 유리한 틱이 제 시동보다 짧다). 예전 값(막기 경직 24·26)은 3,600틱 동안 한 번도 풀리지 않았다."""
    game = Match(welfare, climate, intro=False)
    left, right = game.fighters
    if cornered:
        _against_right_wall(game, 30)
    else:
        place(game, 30)
    command = [hold(2), hold(1), tap(4, button)]
    queue, blocked, freed = [], False, False
    for _ in range(600):
        ending = left.state == "attack" and left.move is not None and sum(left.move.ticks) - left.move_tick <= 3
        if not queue and (left.actionable() or ending):             # 회복이 끝나기 전에 미리 넣는다(단추 선입력)
            queue = list(command)
        game.step(queue.pop(0) if queue else NEUTRAL, hold(4))
        blocked = blocked or right.state == "block_stand"
        if blocked and right.actionable():
            freed = True
            break
    assert blocked and freed


# ── 5단계 ① 과제 3: 넘어진 상대와 겹친 몸은 천천히 떨어진다(4묶음 사소 ①) ──

@pytest.mark.parametrize("who, motion, gap", [("veterans", "charge_up", 26), ("veterans", "qcf", 26),
                                              ("unification", "qcb", 26)])
def test_a_fallen_fighter_does_not_snap_off_an_overlapping_attacker(who, motion, gap):
    """벽 앞에서 넘어뜨린 상대가 넘어지는 동안 겹친 공격자는, 상대가 땅에 닿은 틱부터 한 틱에 SETTLE_STEP 도트까지만
    밀려나며 30틱 안에 떨어진다(예전에는 땅에 닿는 틱에 7~13도트를 한 번에 튕겼다)."""
    from ministry_fighter import cpu
    edition = content.load_edition(content.data_folder())
    game = Match(edition.characters[who], edition.characters["climate"], intro=False)
    right = STAGE_W - match_module.WALL - 2
    game.fighters[0].x, game.fighters[1].x = (right - gap) * SUB, right * SUB
    frames = cpu.motion_frames(motion, ("main_heavy",))
    attacker, target = game.fighters
    landed, steps = None, []
    for tick in range(200):
        before, falling = attacker.x, target.state == "fall"
        game.step(frames.pop(0) if frames else NEUTRAL, NEUTRAL)
        if falling and target.state != "fall":
            landed = tick
        if landed is not None and tick - landed < 30 and attacker.state == "idle":
            steps.append(abs(attacker.x - before))
    need = (attacker.stats.width + target.stats.width) * SUB // 2
    assert landed is not None and steps
    assert max(steps) <= match_module.SETTLE_STEP * SUB, (max(steps) / SUB, steps)
    assert abs(target.x - attacker.x) >= need


def test_match_remembers_intro_and_the_tick_it_ended(climate):
    """손질 1묶음 과제 2: 상태 표시가 READY·FIGHT!(등장이 있던 판만)와 도장(끝난 뒤 지난 틱)을 정한다."""
    assert Match(climate, climate).has_intro
    assert Match(climate, climate, intro=(False, True)).has_intro
    assert not Match(climate, climate, intro=False).has_intro
    match = Match(climate, climate, intro=False)
    assert match.over_tick is None
    match.step(InputFrame(), InputFrame())
    assert match.over_tick is None
    match.fighters[1].health = 0
    match.step(InputFrame(), InputFrame())
    assert match.phase == "over" and match.over_tick == match.tick
    ended = match.over_tick
    match.step(InputFrame(), InputFrame())
    assert match.over_tick == ended


# ── 초필살기 컷인·마무리 기록(2026-11-18 컷인 설계): 그리기만 쓰는 값 ──
def _super_match(left, right, gap: int = 40) -> Match:
    """왼쪽이 기력 가득으로 초필살기를 넣은 판(멈춤이 막 시작한 틱)."""
    game = Match(left, right, intro=False)
    place(game, gap)
    game.fighters[0].meter = 100
    for frame in SUPER_INPUT:
        game.step(frame, NEUTRAL)
    return game


def _effect_names(game: Match, ticks: int) -> list:
    seen, names = [], []
    for _ in range(ticks):
        game.step(NEUTRAL, NEUTRAL)
        for effect in game.effects:
            if not any(effect is old for old in seen):
                seen.append(effect)
                names.append(effect.name)
    return names


def test_a_super_records_who_started_it_and_its_finish(defense, climate):
    game = _super_match(defense, climate)
    assert game.super_from == (0, game.tick, 36) and game.super_finish is None
    names = _effect_names(game, 150)
    assert names.count("super_star") >= 3 and "hit_star" not in names          # 초필살기 타격은 모두 큰 별
    tick, x, y = game.super_finish
    assert game.fighters[1].state in ("fall", "down", "getup", "idle") and 0 < tick <= game.tick
    assert 0 < x < 400 and 0 <= y < 60


def test_normal_hits_stay_small_stars(game):
    place(game, 20)
    game.step(tap(5, "main_heavy"), NEUTRAL)
    names = _effect_names(game, 30)
    assert "hit_star" in names and "super_star" not in names and game.super_from is None and game.super_finish is None


def test_a_blocked_super_has_no_finish(defense, climate):
    game = _super_match(defense, climate)
    until(game, lambda: game.freeze == 0, limit=70)
    seen, names = [], []
    for _ in range(120):
        game.step(NEUTRAL, hold(4))                               # 끝까지 서서 막는다
        names += [effect.name for effect in game.effects if not any(effect is old for old in seen)]
        seen += [effect for effect in game.effects if not any(effect is old for old in seen)]
    assert names.count("block_puff") >= 3 and "super_star" not in names and game.super_finish is None


def test_a_projectile_super_finishes_on_its_last_hit(climate, defense):
    game = _super_match(climate, defense, gap=60)
    assert game.super_from is not None
    names = _effect_names(game, 200)
    assert "super_star" in names and game.super_finish is not None and game.fighters[1].health < game.fighters[1].stats.health


def test_justice_and_ocean_supers_also_finish(justice, ocean, climate):
    caught = _super_match(justice, climate, gap=30)
    until(caught, lambda: caught.freeze == 0, limit=70)
    for frame in [hold(6)] * 4 + [tap(6, "main_heavy")]:
        caught.step(NEUTRAL, frame)                                # 상대가 들어와 치면 받아넘긴다
    _effect_names(caught, 60)
    assert caught.super_finish is not None
    grabbed = _super_match(ocean, climate, gap=14)
    _effect_names(grabbed, 120)
    assert grabbed.super_finish is not None


def test_a_super_from_the_right_side_records_index_one(defense, climate):
    game = Match(climate, defense, intro=False)
    place(game, 40)
    game.fighters[1].meter = 100
    for frame in SUPER_INPUT:
        game.step(NEUTRAL, frame)
    assert game.super_from == (1, game.tick, 36)


def test_a_knockout_before_the_last_hit_is_the_finish(defense, climate):
    """마지막 타격 전에 KO가 나도 KO시킨 초필살기 타격이 마무리다(검토 2026-11-18)."""
    game = _super_match(defense, climate)
    game.fighters[1].health = 3
    _effect_names(game, 120)
    assert game.phase == "over" and game.super_finish is not None


def test_the_cutin_part_of_a_super_freeze_is_cinematic_and_the_rest_is_the_old_freeze(defense, climate):
    """멈춤 36틱 가운데 앞 16틱은 연출 시간(입력을 기억하지 않는다), 끝 20틱(SUPER_LIVE)은 예전 멈춤처럼 기억한다.
    그래서 멈춤 길이가 컴퓨터끼리의 승률을 바꾸지 않는다(2026-11-18 승률 시험)."""
    from ministry_fighter.cpu import Cpu
    from tools.dev_ministry_fighter_balance import SeededDice
    game = _super_match(defense, climate)
    other = game.fighters[1]
    cpu = Cpu("hard", SeededDice(3))
    marks, lengths = [], []
    for _ in range(36):
        marks.append(game.cinematic)
        before = len(other.history._frames)
        frame = cpu.frame(game, 1)
        if game.cinematic:
            assert not frame.pressed                                    # 연출 시간에 컴퓨터는 누르지 않는다
        game.step(NEUTRAL, frame)
        lengths.append(len(other.history._frames) - before)
    assert marks == [True] * 16 + [False] * match_module.SUPER_LIVE and game.freeze == 0
    assert lengths == [0] * 16 + [1] * 20                              # 기록이 아직 가득 차지 않았다(판 시작 직후)


# ── 효과음 사건(효과음 설계 4.4절): 판은 틱마다 소리 이름만 적는다(규칙·snapshot은 그대로) ──
HEARD: set = set()                       # 이 구역 시험에서 나온 이름(모두 sfx.NAMES 안이어야 한다)


def _heard(game: Match, ticks: int, left: InputFrame = NEUTRAL, right: InputFrame = NEUTRAL) -> list:
    """ticks틱 동안 틱마다 적힌 소리를 차례로 모은다."""
    out = []
    for _ in range(ticks):
        game.step(left, right)
        out += game.sounds
    HEARD.update(out)
    return out


def _press_heard(game: Match, frames, right: InputFrame = NEUTRAL) -> list:
    out = []
    for frame in frames:
        game.step(frame, right)
        out += game.sounds
    HEARD.update(out)
    return out


def test_sounds_are_cleared_every_tick(game):
    place(game, 20)
    game.step(tap(5, "main_light"), NEUTRAL)
    game.sounds.append("stale")
    game.step(NEUTRAL, NEUTRAL)
    assert "stale" not in game.sounds


def test_light_and_heavy_hits_sound(game):
    place(game, 20)
    light = _press_heard(game, [tap(5, "main_light")]) + _heard(game, 30)
    assert light.count("hit_light") == 1 and "hit_heavy" not in light
    run(game, 60)
    place(game, 20)
    heavy = _press_heard(game, [tap(5, "main_heavy")]) + _heard(game, 40)
    assert heavy.count("hit_heavy") == 1 and "hit_light" not in heavy
    assert match_module.HEAVY_DAMAGE == 9


def test_blocked_hit_sounds_block(game):
    place(game, 20)
    heard = _press_heard(game, [tap(5, "main_light")], right=hold(4)) + _heard(game, 30, right=hold(4))
    assert heard.count("block") == 1 and not {"hit_light", "hit_heavy"} & set(heard)


def test_throw_sounds_throw_then_down(game):
    place(game, 14)
    heard = _press_heard(game, [tap(6, "main_heavy")], right=hold(4)) + _heard(game, 120)
    assert heard.count("throw") == 1 and heard.count("down") == 1
    assert heard.index("throw") < heard.index("down") and not {"hit_light", "hit_heavy"} & set(heard)


def test_counter_sounds_counter(climate):
    game = _counter_game(climate, climate)
    out = []
    for left, right in zip((NEUTRAL, NEUTRAL, tap(5, "main_heavy")), QCB_LIGHT):
        game.step(left, right)
        out += game.sounds
    out += _heard(game, 20)
    HEARD.update(out)
    assert out.count("counter") == 1 and not {"hit_light", "hit_heavy", "crash"} & set(out)


def test_shot_sounds_when_it_leaves(game):
    heard = _press_heard(game, (hold(2), hold(3), tap(6, "main_light")))
    for _ in range(40):
        if game.projectiles:
            break
        heard += _heard(game, 1)
    assert game.projectiles and heard.count("shot") == 1 and heard[-1] == "shot"      # 나가는 틱에 슝


def test_super_sounds_special_then_crash(defense, climate):
    game = Match(defense, climate, intro=False)
    place(game, 40)
    game.fighters[0].meter = 100
    heard = _press_heard(game, SUPER_INPUT) + _heard(game, 160)
    assert heard[0] == "special" and heard.count("special") == 1 and "crash" in heard
    assert "hit_light" not in heard and "hit_heavy" not in heard       # 초필살기 타격은 모두 큰 소리


def test_knockout_sounds_crash(game):
    place(game, 20)
    game.fighters[1].health = 4
    heard = _press_heard(game, [tap(5, "main_light")]) + _heard(game, 30)
    assert game.phase == "over" and heard.count("crash") == 1 and "hit_light" in heard


def test_time_up_sounds_bell(climate):
    game = Match(climate, climate, intro=False, round_ticks=5)
    heard = _heard(game, 8)
    assert game.reason == "time" and heard == ["bell"]


def test_practice_never_sounds_an_ending(climate):
    game = Match(climate, climate, intro=False, practice=True, round_ticks=5)
    assert _heard(game, 30) == []


def test_sounds_do_not_change_the_snapshot(climate):
    """같은 입력이면 소리가 있든 없든 틱마다 같은 판이다(소리는 적기만 한다)."""
    first, second = Match(climate, climate, intro=False), Match(climate, climate, intro=False)
    for game in (first, second):
        place(game, 20)
    frames = [tap(5, "main_light")] + [NEUTRAL] * 20 + [tap(5, "main_heavy")] + [NEUTRAL] * 40
    for frame in frames:
        first.step(frame, NEUTRAL)
        second.step(frame, NEUTRAL)
        second.sounds.clear()
        assert first.snapshot() == second.snapshot()


def test_every_sound_name_is_known():
    """판이 적는 소리 이름(sounds.append와 _hit_sound의 글)은 모두 효과음 목록 안이다. 위 시험에서 나온 이름도 그렇다."""
    from ministry_fighter import sfx
    tree = ast.parse(Path(match_module.__file__).read_text(encoding="utf-8"))

    def said(node) -> set:
        """node가 내는 글(비교 안의 글은 빼고: `reason == "ko"`는 소리 이름이 아니다)."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, ast.Compare):
            return set()
        return set().union(*(said(child) for child in ast.iter_child_nodes(node)))
    written = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append"
                and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "sounds"):
            written |= set().union(*(said(arg) for arg in node.args))
        if isinstance(node, ast.FunctionDef) and node.name == "_hit_sound":
            written |= set().union(*(said(leaf.value) for leaf in ast.walk(node) if isinstance(leaf, ast.Return)))
    assert {"throw", "counter", "shot", "special", "down", "block", "crash", "bell", "hit_light", "hit_heavy"} <= written
    assert written <= set(sfx.NAMES) and HEARD <= set(sfx.NAMES)


# ── 콤보 수·피해 보정·뜬 상대(콤보 설계 4.3~4.5절, 2026-11-20) ──

def test_combo_damage_table():
    assert [match_module.combo_damage(20, nth) for nth in range(1, 10)] == [20, 20, 17, 15, 13, 11, 9, 8, 8]
    assert match_module.combo_damage(1, 7) == 1


def _launcher(game, side=0):
    """side 쪽이 →↓→ + 강을 넣는다(5틱)."""
    for frame in (hold(6), hold(6), hold(2), hold(2), tap(6, "main_heavy")):
        game.step(*((frame, NEUTRAL) if side == 0 else (NEUTRAL, frame)))


def _launched(game, gap=14, side=0):
    """side 쪽이 올려치기를 맞혀 상대가 막 뜬 판."""
    place(game, gap)
    _launcher(game, side)
    until(game, lambda: game.fighters[1 - side].state == "launched")


def _reachable(game, side=0):
    """뜬 상대가 내려와, 지금 누른 서서 약이 닿을 높이인가(공격자는 움직일 수 있다)."""
    me, other = game.fighters[side], game.fighters[1 - side]
    return me.actionable() and other.state == "launched" and other._vy < 0 and other.y < 28 * SUB


def test_chained_hits_count_as_one_combo(game):
    place(game, 20)
    left, right = game.fighters
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: right.state == "hit_high")
    assert game.combos == [1, 0] and game.combo_marks[0][0] == 1
    until(game, lambda: left.move is not None and left.move.name == "stand_main_heavy", left=tap(5, "main_heavy"))
    until(game, lambda: game.combos[0] == 2)
    assert game.combo_marks[0] == (2, game.tick)
    assert right.health == FULL - 4 - 14          # 둘째까지는 100%


def test_third_move_of_a_combo_is_scaled(game):
    place(game, 15)                                # 서서 몸 약(낮은 발차기)은 짧다
    left, right = game.fighters
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 1)
    until(game, lambda: left.move.name == "stand_sub_light", left=tap(5, "sub_light"))
    until(game, lambda: game.combos[0] == 2)
    until(game, lambda: left.move.name == "stand_main_heavy", left=tap(5, "main_heavy"))
    until(game, lambda: game.combos[0] == 3)
    assert right.health == FULL - 4 - 3 - match_module.combo_damage(14, 3)


def test_combo_ends_when_the_rival_can_move_again(game):
    place(game, 20)
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 1)
    until(game, lambda: game.fighters[1].actionable())
    assert game.combos[0] == 0
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 1)       # 다시 1부터
    assert game.fighters[1].health == FULL - 4 - 4


def test_blocked_hit_breaks_the_count(game):
    place(game, 20)
    game.step(tap(5, "main_light"), hold(4))
    run(game, 12, right=hold(4))
    assert game.fighters[1].health == FULL
    assert game.combos[0] == 0 and game.combo_marks[0] is None


def test_launcher_then_juggle_counts_and_scales(game):
    _launched(game)
    left, right = game.fighters
    assert game.combos[0] == 1 and right.health == FULL - 8
    until(game, lambda: _reachable(game))
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 2)
    assert right.state == "launched" and right.juggles == 1 and right._vy > 0
    until(game, lambda: right.state == "down")
    assert right.health == FULL - 8 - 4


def test_meter_comes_from_the_scaled_damage(game):
    place(game, 15)
    left, right = game.fighters
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: game.combos[0] == 1)
    until(game, lambda: left.move.name == "stand_sub_light", left=tap(5, "sub_light"))
    until(game, lambda: game.combos[0] == 2)
    until(game, lambda: left.move.name == "stand_main_heavy", left=tap(5, "main_heavy"))
    until(game, lambda: game.combos[0] == 3)
    dealt = 4 + 3 + match_module.combo_damage(14, 3)
    assert right.meter == dealt * 100 // FULL and left.meter == dealt * 150 // FULL


def test_launched_body_is_not_solid_and_cannot_be_thrown(game):
    _launched(game)
    left, right = game.fighters
    until(game, lambda: abs(right.x - left.x) < 8 * SUB, left=hold(6), limit=45)
    assert right.state == "launched"                 # 뜬 몸 밑으로 들어갔다
    assert not game._throwable(left, right)
    spot = left.x
    while right.state == "launched":                 # 낮게 내려온 뜬 몸도 나를 밀어내지 않는다
        game.step(NEUTRAL, NEUTRAL)
        assert left.x == spot or right.state != "launched"


def test_ko_while_launched_falls_then_sits(game):
    left, right = game.fighters
    right.health = 5
    _launched(game)
    assert game.phase == "over" and (game.result, game.reason) == ("left", "ko")
    until(game, lambda: right.state == "exhausted", limit=200)
    assert right.y == 0


def test_time_runs_out_while_launched(climate):
    game = Match(climate, climate, intro=False, round_ticks=30)
    _launched(game)
    right = game.fighters[1]
    until(game, lambda: game.phase == "over", limit=60)
    assert right.state == "launched" and game.result == "left"
    until(game, lambda: right.state == "exhausted", limit=200)
    assert right.y == 0


def test_juggle_at_the_wall_ends_and_bodies_settle(game):
    left, right = game.fighters
    wall = (STAGE_W - match_module.WALL) * SUB
    left.x, right.x = wall - 16 * SUB, wall
    _launcher(game)
    until(game, lambda: right.state == "launched")
    moved = []
    for _ in range(400):
        before = (left.x, right.x)
        game.step(tap(5, "sub_light") if game.tick % 2 else NEUTRAL, NEUTRAL)
        moved.append(max(abs(left.x - before[0]), abs(right.x - before[1])))
        if right.state == "getup":
            break
    assert right.state == "getup"                      # 무한이 아니다
    assert game.combo_marks[0][0] >= 2                 # 벽에서 받아치기가 들어갔다
    assert max(moved) <= 8 * SUB                       # 누운 뒤 두 몸이 한 번에 튕기지 않는다


def test_both_launched_on_the_same_tick(game):
    place(game, 18)
    for frame in (hold(6), hold(6), hold(2), hold(2), tap(6, "main_heavy")):      # 둘 다 →↓→ + 강
        game.step(frame, frame)
    until(game, lambda: all(fighter.state == "launched" for fighter in game.fighters))
    assert game.combos == [1, 1]
    until(game, lambda: all(fighter.state == "down" for fighter in game.fighters), limit=200)
    assert [fighter.health for fighter in game.fighters] == [FULL - 8, FULL - 8]


def test_multi_hit_shot_is_one_juggle(game, climate):
    _launched(game)
    left, right = game.fighters
    spec = replace(climate.moves["special_breeze_heavy"].projectile, hits=3, gap=2, speed=1, knockdown=False)
    game.projectiles.append(match_module.Shot(0, spec, right.x, right.y + 16 * SUB, 1, spec.hits, serial=7))
    until(game, lambda: not game.projectiles, limit=60)
    assert right.juggles == 1 and game.combos[0] == 4      # 올려치기 + 탄 세 번
    assert right.state == "launched"
    assert right.health == FULL - 8 - 3 * spec.damage      # 한 탄의 세 타격은 콤보의 같은(둘째) 동작이다: 보정 없음


def test_full_juggle_lets_no_new_move_in(game):
    _launched(game)
    left, right = game.fighters
    right.juggles = 5                                      # 상한을 채우고 그 동작의 남은 타격만 기다리는 중
    right._juggle_source = ("move", 0, -1)
    until(game, lambda: _reachable(game))
    health = right.health
    game.step(tap(5, "main_light"), NEUTRAL)
    until(game, lambda: right.state == "down")
    assert right.health == health


def test_combo_mirrors_when_sides_swap(climate):
    def play(side):
        game = Match(climate, climate, intro=False)
        _launched(game, side=side)
        until(game, lambda: _reachable(game, side))
        frame = tap(5, "main_light")
        game.step(*((frame, NEUTRAL) if side == 0 else (NEUTRAL, frame)))
        run(game, 150)
        me, other = game.fighters[side], game.fighters[1 - side]
        return other.health, game.combo_marks[side][0], abs(other.x - me.x), other.state
    assert play(0) == play(1)
    assert play(0)[1] == 2


def test_throw_starts_a_combo_at_one(game):
    place(game, 14)
    game.step(tap(6, "main_heavy"), NEUTRAL)
    until(game, lambda: game.fighters[1].state == "held")
    assert game.combos[0] == 1 and game.combo_marks[0][0] == 1
    until(game, lambda: game.fighters[1].state == "fall")
    run(game, 1)
    assert game.combos[0] == 0


def test_bodies_overlapping_under_a_launched_rival_part_slowly_at_the_wall(game):
    """검토(2026-11-20): 벽의 뜬 몸 밑으로 걸어 들어가 겹친 채 눕혀도 두 몸이 한 번에 튕기지 않는다."""
    left, right = game.fighters
    wall = (STAGE_W - match_module.WALL) * SUB
    left.x, right.x = wall - 16 * SUB, wall
    _launcher(game)
    until(game, lambda: right.state == "launched")
    until(game, lambda: right.state == "down", left=hold(6))       # 뜬 몸 밑으로 벽까지 걸어 들어간다
    need = (left.stats.width + right.stats.width) * SUB // 2
    assert abs(right.x - left.x) < need                            # 누운 순간 두 몸이 겹쳐 있다
    steps = []
    for _ in range(40):
        before = (left.x, right.x)
        game.step(NEUTRAL, NEUTRAL)
        steps.append(abs(left.x - before[0]) + abs(right.x - before[1]))
    assert 0 < max(steps) <= match_module.SETTLE_STEP * SUB
    assert abs(right.x - left.x) >= need


# ── 겨루기 앞 연출(손질 다섯 설계 5절, 2026-11-25) ──
from ministry_fighter import prelude as prelude_module  # noqa: E402

_PUNCH = inputs.tap(5, "main_heavy")           # 강 단추를 이 틱에 누름
_NEUTRAL_FRAME = InputFrame()


def _rival_show(first_side: int = 0):
    return prelude_module.rival(((first_side, "가나다"), (1 - first_side, "라마바")))


def test_prelude_keeps_clock_and_untouchable(climate):
    """앞 연출 동안 판 시계는 가지 않고 누구도 움직이거나 맞지 않는다. 150틱 뒤 등장 차례로 넘어간다."""
    game = Match(climate, climate, prelude=_rival_show())
    assert game.phase == "prelude"
    places = [fighter.x for fighter in game.fighters]
    for _ in range(prelude_module.RIVAL_TICKS - 1):
        game.step(_PUNCH, _PUNCH)
        assert game.phase == "prelude"
    assert game.clock == 0 and [f.health for f in game.fighters] == [FULL, FULL]
    assert [fighter.x for fighter in game.fighters] == places
    game.step(_PUNCH, _PUNCH)
    assert game.phase == "intro" and game.prelude_end == game.tick
    assert all(fighter.look is None and fighter.pose is None for fighter in game.fighters)


def test_prelude_then_intro_then_fight(climate):
    plain, shown = Match(climate, climate), Match(climate, climate, prelude=_rival_show())
    for _ in range(prelude_module.RIVAL_TICKS):
        shown.step(_NEUTRAL_FRAME, _NEUTRAL_FRAME)
    intro = 0
    while plain.phase == "intro":
        plain.step(_NEUTRAL_FRAME, _NEUTRAL_FRAME)
        intro += 1
    for _ in range(intro):
        assert shown.phase == "intro"
        shown.step(_NEUTRAL_FRAME, _NEUTRAL_FRAME)
    assert shown.phase == "fight"


def test_prelude_without_intro_goes_straight_to_the_fight(climate):
    game = Match(climate, climate, intro=False, prelude=_rival_show())
    for _ in range(prelude_module.RIVAL_TICKS):
        game.step(_NEUTRAL_FRAME, _NEUTRAL_FRAME)
    assert game.phase == "fight" and game.clock == 0


def test_prelude_sets_pose_and_sounds(climate):
    game = Match(climate, climate, prelude=_rival_show(first_side=1))
    for _ in range(prelude_module.FIRST_FROM):
        game.step(_NEUTRAL_FRAME, _NEUTRAL_FRAME)
    assert game.sounds == ["taunt"]
    assert game.fighters[1].pose[0] == "win" and game.fighters[0].pose[0] == "idle"
    assert game.fighters[1].anim == "win" and game.fighters[0].anim == "idle"


def test_prelude_is_mirror_symmetric(climate):
    one = Match(climate, climate, prelude=_rival_show(first_side=0))
    other = Match(climate, climate, prelude=_rival_show(first_side=1))
    for tick in range(prelude_module.RIVAL_TICKS + 60):
        one.step(_PUNCH, _NEUTRAL_FRAME)
        other.step(_NEUTRAL_FRAME, _PUNCH)
        assert (one.fighters[0].pose, one.fighters[0].anim) == (other.fighters[1].pose, other.fighters[1].anim), tick
        assert _seen(one.fighters[0], False) == _seen(other.fighters[1], True), tick
        assert one.phase == other.phase, tick


def test_the_fight_after_a_prelude_matches_a_fight_without_one(climate):
    """앞 연출은 연출뿐: 끝난 뒤 같은 입력을 넣으면 연출 없는 판과 틱마다 같다(체력·자리·상태)."""
    plain, shown = Match(climate, climate), Match(climate, climate, prelude=_rival_show())
    for _ in range(prelude_module.RIVAL_TICKS):
        shown.step(_PUNCH, _PUNCH)
    first, second = _varied(7), _varied(99)
    for tick in range(600):
        a, b = next(first), next(second)
        plain.step(a, b)
        shown.step(a, b)
        for left, right in zip(plain.fighters, shown.fighters):
            assert _seen(left, False) == _seen(right, False), tick
        assert (plain.phase, plain.clock) == (shown.phase, shown.clock), tick


# ── 잡기가 진짜 붙잡아 던지게(2026-11-27): 붙든 동안 손 앞에 끌려와 들리고, 놓으면 높이 날아가 지금 자리에 떨어진다 ──

from ministry_fighter import fighter as fighter_module, throws  # noqa: E402
from ministry_fighter.match import WALL  # noqa: E402


def _grab(game: Match) -> None:
    """왼쪽이 붙어서 → + 장비 강으로 잡는다(오른쪽은 막고 서 있다)."""
    game.step(tap(6, "main_heavy"), hold(4))
    until(game, lambda: game.fighters[1].state == "held", limit=20, right=hold(4))


def _moving(game: Match, ticks: int) -> list:
    """화면이 멈추지 않은 틱을 ticks번 지나간다(맞은 순간 멈춘 틱은 세지 않는다). 지날 때마다 오른쪽 사람 x를 모은다."""
    xs = []
    while ticks:
        ticks -= game.freeze == 0
        game.step(NEUTRAL, NEUTRAL)
        xs.append(game.fighters[1].x)
    return xs


def _landing(x0: int, toward: int) -> int:
    x = x0 + toward * fighter_module.FALL_TICKS * fighter_module.FALL_SPEED
    return min(max(x, WALL * SUB), (STAGE_W - WALL) * SUB)


def test_thrown_fighter_is_pulled_to_the_grip_and_lifted(game):
    left, right = game.fighters
    place(game, 16)
    _grab(game)
    grip = left.x + left.facing * throws.grip_distance(left.stats.width, right.stats.width)
    xs = [right.x] + _moving(game, throws.CARRY_PULL)
    assert abs(right.x - grip) <= SUB and right.y == throws.CARRY_LIFT
    assert all(abs(b - a) <= 10 * SUB for a, b in zip(xs, xs[1:]))


@pytest.mark.parametrize("ident", sorted(content.load_edition(DATA).fighters))
@pytest.mark.parametrize("mirrored", [False, True])
def test_thrown_fighter_lands_where_it_did_before(climate, ident, mirrored):
    """22명 일반 잡기: 떨어지는 x와 땅에 닿는 틱이 지금과 같다(잡힌 순간 자리 x0에서 FALL_TICKS × FALL_SPEED 앞)."""
    thrower = content.load_edition(DATA).fighters[ident]
    game = Match(climate, thrower, intro=False) if mirrored else Match(thrower, climate, intro=False)
    attacker, defender = (game.fighters[1], game.fighters[0]) if mirrored else game.fighters
    place(game, 14)
    if mirrored:
        game.step(hold(6), tap(6, "main_heavy"))
        until(game, lambda: defender.state == "held", limit=20, left=hold(6))
    else:
        _grab(game)
    x0, toward = defender.thrown_from, attacker.facing
    moving = 0                                            # 화면이 멈춘 틱(맞은 순간 멈춤)은 세지 않는다
    for _ in range(120):
        if defender.state not in ("held", "fall"):
            break
        moving += game.freeze == 0
        game.step(NEUTRAL, NEUTRAL)
    assert defender.x == _landing(x0, toward) and defender.y == 0
    assert moving == fighter_module.HELD_TICKS + fighter_module.FALL_TICKS


def test_carry_stays_inside_the_walls(game):
    left, right = game.fighters
    place(game, 14, at=STAGE_W - WALL - 14)                 # 오른쪽 사람이 벽에 붙어 있다
    _grab(game)
    for _ in range(fighter_module.HELD_TICKS):
        assert WALL * SUB <= right.x <= (STAGE_W - WALL) * SUB
        game.step(NEUTRAL, NEUTRAL)


def test_carry_stops_when_the_thrower_is_hit(game, climate):
    left, right = game.fighters
    place(game, 16)
    _grab(game)
    game.step(NEUTRAL, NEUTRAL)
    left.take_hit(climate.moves["stand_main_light"].hits[0], blocked=False, toward=-1)
    stopped, x0 = right.x, right.thrown_from
    while right.state == "held":
        game.step(NEUTRAL, NEUTRAL)
        if right.state == "held":
            assert right.x == stopped                                  # 더 끌려가지 않는다
    until(game, lambda: right.state not in ("held", "fall"), limit=60)
    assert right.x == _landing(x0, 1)                                  # 떨어지는 자리는 그대로


def test_airborne_catch_comes_down_slowly(game):
    """공중에서 받힌 쪽(받아넘기기): 붙든 동안 한 틱에 CARRY_DROP보다 내려가지 않는다."""
    left, right = game.fighters
    place(game, 16)
    right.y = 30 * SUB
    right.take_throw(5, toward=1, hold=16)
    left.begin_toss("throw_toss")
    game._begin_carry(left, right, 16)
    heights = [right.y]
    while right.state == "held":
        game.step(NEUTRAL, NEUTRAL)
        if right.state == "held":
            heights.append(right.y)
    assert all(0 <= a - b <= throws.CARRY_DROP for a, b in zip(heights, heights[1:]))
    assert heights[-1] < heights[0]


def test_counter_from_behind_carries_in_front_after_turning(climate, defense):
    game, keeper, striker = _from_behind(climate, defense)
    until(game, lambda: striker.state == "held", limit=20)
    for _ in range(throws.CARRY_PULL):
        while game.freeze:
            game.step(NEUTRAL, NEUTRAL)
        game.step(NEUTRAL, NEUTRAL)
    grip = keeper.x + keeper.facing * throws.grip_distance(keeper.stats.width, striker.stats.width)
    assert keeper.facing == -1 and abs(striker.x - grip) <= SUB


def test_ko_during_a_carried_throw_still_ends_the_round(game):
    left, right = game.fighters
    place(game, 16)
    right.health = 1
    _grab(game)
    assert right.health == 0
    until(game, lambda: right.state == "exhausted", limit=120)
    until(game, lambda: game.phase == "over", limit=300)
    assert game.phase == "over"


def test_a_round_ending_throw_still_carries(game):
    """최종 검토 I1: 잡기 피해로 KO가 나 판이 끝난 틱 뒤에도 잡힌 쪽은 손 앞으로 끌려와 들린다(예전처럼 튕기지 않는다)."""
    left, right = game.fighters
    place(game, 16)
    right.health = 1
    _grab(game)
    assert game.phase == "over"
    grip = left.x + left.facing * throws.grip_distance(left.stats.width, right.stats.width)
    _moving(game, throws.CARRY_PULL)
    assert abs(right.x - grip) <= SUB and right.y == throws.CARRY_LIFT


def test_foreign_handshake_swings_over_the_head_and_slams_in_front(climate, foreign):
    game = Match(foreign, climate, intro=False)
    left, right = game.fighters
    place(game, 16)
    _command(game, QCF_HEAVY, hold(4))
    until(game, lambda: right.state == "held", limit=20, right=hold(4))
    x0 = right.thrown_from
    head = left.stats.hurt_stand[3] * SUB
    lofted, last = [], None
    while right.state == "held":
        game.step(NEUTRAL, NEUTRAL)
        if right.state == "held":
            lofted.append(right.lofted and right.y > head)
            last = right.x
    assert any(lofted)
    assert (last - left.x) * left.facing > 0                           # 앞에서 놓였다(자리 바뀜 없음)
    until(game, lambda: right.state not in ("held", "fall"), limit=60)
    assert right.x == _landing(x0, left.facing)


def test_run_jump_ghosts_stay_behind_a_body_pushed_back_by_the_opponent():
    """최종 검토 I2: 상대 앞에 내려앉는 달리기 점프에서 밀려난 틱에도 잔상은 몸 뒤(진행 반대쪽)에만 있다.
    trail은 match가 자리를 고친(_carry·_keep_apart) 뒤의 최종 자리여야 한다."""
    from ministry_fighter import hud
    from ministry_fighter.inputs import hold
    climate = content.load_edition(DATA).characters["climate"]
    game = Match(climate, climate, intro=False)
    me = game.fighters[0]
    seen = 0
    for direction in (6, 5) + (6,) * 20 + (9,) * 5 + (5,) * 40:     # 20틱 달리면 상대에 막혀 밀려나는 틱이 생긴다
        game.step(hold(direction), InputFrame())
        if me.run_jumping():
            assert me.trail[-1][:2] == (me.x, me.y)
            for ghost in hud.run_jump_ghosts(me):
                seen += 1
                assert ghost.x <= me.x, (game.tick, ghost.x, me.x)
    assert seen > 0
