"""「정부대전」 콤보·공중 콤보(콤보 설계 2026-11-20): 보기 콤보가 실제 규칙에서 들어가는지 고정한다.

숫자(띄우는 속도·중력·다시 뜨는 표·올려치기 틱)를 바꾸면 tools/dev_ministry_fighter_combo.py의 표를 다시 보고 여기를 맞춘다.
"""
from pathlib import Path

import pytest

from ministry_fighter import content, fighter as fighter_module
from ministry_fighter.inputs import InputFrame, tap
from ministry_fighter.view_math import SUB
from tools import dev_ministry_fighter_combo as combo

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
NEUTRAL = InputFrame()
WHO = ["climate", "defense"]


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


FULL = content.load_edition(DATA).characters["climate"].stats.health


@pytest.mark.parametrize("who", WHO)
def test_every_step_of_the_example_combo_has_room(who):
    """약 → 약 → 올려치기 → (뜸) → 약 → 강 → 특수기: 단계마다 누를 수 있는 틱이 4틱 이상이다(설계 7절)."""
    room = combo.windows(who)
    assert len(room) == 5 and min(room) >= combo.ROOM, room


@pytest.mark.parametrize("who", WHO)
def test_example_combo_also_lands_with_the_tapped_launcher(who):
    """앞 단계가 맞은 뒤에야 →↓→(→ 톡, ↓, → + 강)를 모두 넣어도 보기 콤보가 들어간다. 앞 동작이 나오자마자 → 톡, ↓ 를
    미리 넣는 꼴(7틱, combo.EARLY)보다 바쁘다(3틱). 서서 바로 내거나 강 기본기에서 이으면 넉넉하다."""
    room = combo.windows(who, combo.TAPS)
    assert len(room) == 5 and min(room) >= 3, room


@pytest.mark.parametrize("who", WHO)
def test_example_combo_lands_as_one_combo(edition, who):
    character = edition.characters[who]
    game = combo.start(character)
    for frame in combo.script(who):
        game.step(frame, NEUTRAL)
    special = character.moves[character.commands[combo.SPECIAL[who]]["heavy"]]
    assert game.combo_marks[0][0] == 5 + len(special.hits)      # 약·약·올려치기·약·강 + 특수기의 타격 수
    lost = FULL - game.fighters[1].health
    assert 25 <= lost <= FULL // 2                              # 값어치는 있고, 한 콤보가 체력 절반을 넘지 않는다


@pytest.mark.parametrize("who", WHO)
def test_example_combo_is_a_true_combo(edition, who):
    """보기 콤보의 첫 타격부터 끝 타격까지 맞는 쪽은 한 번도 움직일 수 없다(콤보 수가 거짓이 아니다).
    콤보 수가 아니라 맞는 쪽 상태를 직접 본다(검토 2026-11-20: 수는 풀리는 틱에 0이 돼 그것으로는 볼 수 없다)."""
    character = edition.characters[who]
    game = combo.start(character)
    right = game.fighters[1]
    states, hits = [], []
    for frame in combo.script(who):
        game.step(frame, NEUTRAL)
        states.append(right.state)
        mark = game.combo_marks[0]
        if mark is not None and mark[1] == game.tick:
            hits.append(len(states) - 1)
    assert len(hits) >= 6
    between = set(states[hits[0]:hits[-1] + 1])
    assert between <= {"hit_high", "hit_low", "launched"}, between


@pytest.mark.parametrize("who", WHO)
def test_mashing_the_fastest_light_cannot_keep_a_rival_up(edition, who):
    assert combo.mash_ticks(edition.characters[who]) is not None


@pytest.mark.parametrize("who", WHO)
def test_meter_full_best_combo_stays_under_half_health(edition, who):
    assert combo.best_damage(edition.characters[who]) <= FULL // 2


@pytest.mark.parametrize("who", WHO)
def test_strongest_known_combos_stay_under_half_health(who):
    """찾아 둔 가장 센 콤보(기력 가득, 국방부는 뛰어들어 친 뒤)도 최대 체력의 절반을 넘지 않는다(설계 2절·7절).
    검토(2026-11-20)의 빔 탐색이 찾은 길이다. 숫자를 바꿔 길이 끊기면 ValueError가 난다: 다시 찾아 STRONGEST를 고친다."""
    worst = combo.strongest_damage(who)
    assert 60 <= worst <= FULL // 2, worst


def test_defense_super_lands_every_hit_on_a_launched_rival(edition):
    """여러 번 치며 달려드는 초필살기: 뜬 상대를 붙들고 가며 다섯 타격이 모두 맞는다(설계 4.4절)."""
    defense = edition.characters["defense"]
    assert combo.juggle_with(defense, ("command", "super", ("main_heavy",))) == len(defense.moves["super"].hits) == 5


def test_a_rushing_multi_hit_move_carries_the_floating_rival_in_front(edition):
    defense = edition.characters["defense"]
    for delay in range(combo.DELAYS):
        game = combo.launched(defense, meter=100)
        left, right = game.fighters
        for _ in range(delay):
            game.step(NEUTRAL, NEUTRAL)
        for frame in combo._frames(("command", "super", ("main_heavy",))):
            game.step(frame, NEUTRAL)
        gaps = []
        for _ in range(120):
            game.step(NEUTRAL, NEUTRAL)
            if right.state == "launched" and right.juggles == 1 and left.move is not None and left.move.name == "super":
                gaps.append((right.x - left.x) * left.facing)
        if gaps:
            break
    assert gaps and min(gaps[3:]) > 0            # 붙든 뒤로는 늘 공격자 앞에 있다(밑으로 지나쳐 뒤에 남지 않는다)


def test_launcher_numbers_are_the_tuned_ones(edition):
    """잡은 값(2026-11-20 계산 도구): 올려치기 속도 56, 중력 3, 다시 뜨는 표 45·40·35·30·25, 붙드는 8틱."""
    assert (fighter_module.LAUNCH_GRAVITY, fighter_module.LAUNCH_DRIFT) == (3, 2)
    assert fighter_module.JUGGLE_POP == (45, 40, 35, 30, 25) and fighter_module.JUGGLE_HOLD == 8
    for who in WHO:
        hit = edition.characters[who].moves[content.LAUNCH].hits[0]
        assert (hit.launch, hit.active[0], edition.characters[who].moves[content.LAUNCH].total) == (56, 7, 30)
        assert hit.blockstun - (30 - hit.active[0]) == -13      # 막히면 13틱 불리


def test_tool_covers_every_fighter(edition):
    """둘째 묶음(콤보 설계 7절): 도구가 명단 20명과 진화 보스 둘을 모두 잰다. 보스도 연습에서 사람이 고른다."""
    assert set(combo.WHO) == set(edition.fighters)
    assert set(combo.SPECIAL) == set(combo.WHO)
    assert combo.SPECIAL["climate"] == "qcb" and combo.SPECIAL["defense"] == "qcf"


def test_tool_start_puts_the_two_bodies_touching(edition):
    game = combo.start(edition.characters["climate"])
    assert (game.fighters[1].x - game.fighters[0].x) // SUB == combo.GAP
    assert tap(5, "main_light") in combo.script("climate")
