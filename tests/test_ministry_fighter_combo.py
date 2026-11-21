"""「정부대전」 콤보·공중 콤보(콤보 설계 2026-11-20): 보기 콤보가 실제 규칙에서 들어가는지 고정한다.

숫자(띄우는 속도·중력·다시 뜨는 표·올려치기 틱)를 바꾸면 tools/dev_ministry_fighter_combo.py의 표를 다시 보고 여기를 맞춘다.
"""
from pathlib import Path

import pytest

from ministry_fighter import content, cpu_combo, fighter as fighter_module
from ministry_fighter.inputs import InputFrame, tap
from ministry_fighter.view_math import SUB
from tools import dev_ministry_fighter_combo as combo

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
NEUTRAL = InputFrame()
WHO = list(combo.WHO)                                     # 명단 20명 + 진화 보스 둘(둘째 묶음)


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


FULL = content.load_edition(DATA).characters["climate"].stats.health


@pytest.mark.parametrize("who", WHO)
def test_every_step_of_the_example_combo_has_room(who):
    """약 → 약 → 올려치기 → (뜸) → 약 → 강 → 특수기: 단계마다 누를 수 있는 틱이 4틱 이상이다(설계 7절).
    combo.SHORT의 넷은 강을 뺀 꼴이다(뜬 상대에게 강 뒤로는 특수기가 닿지 않는다)."""
    room = combo.windows(who)
    assert len(room) == len(combo.example(who)) - 1 and min(room) >= combo.ROOM, room


@pytest.mark.parametrize("who", WHO)
def test_example_combo_also_lands_with_the_tapped_launcher(who):
    """앞 단계가 맞은 뒤에야 →↓→(→ 톡, ↓, → + 강)를 모두 넣어도 보기 콤보가 들어간다. 앞 동작이 나오자마자 → 톡, ↓ 를
    미리 넣는 꼴(7틱, combo.EARLY)보다 바쁘다(3틱). 서서 바로 내거나 강 기본기에서 이으면 넉넉하다."""
    room = combo.windows(who, combo.TAPS)
    assert len(room) == len(combo.example(who)) - 1 and min(room) >= 3, room


@pytest.mark.parametrize("who", WHO)
def test_example_combo_lands_as_one_combo(edition, who):
    character = edition.fighters[who]
    game = combo.start(character)
    for frame in combo.script(who):
        game.step(frame, NEUTRAL)
    special = character.moves[character.commands[combo.SPECIAL[who]]["heavy"]]
    normals = len(combo.example(who)) - 1                      # 약·약·올려치기·약(·강), 하나씩 맞는다
    # 특수기는 한 대 이상 콤보로 맞는다. 탄 특수기는 동작 타격이 없다. 여러 번 치는 특수기는 낮게 치는 뒤 타격이 붙들려
    # 떠 있는 상대에게 닿지 않을 수 있다(산업부 6타 중 2타, 2026-11-21. 막 뜬 상대에게는 모두 맞는다)
    assert normals + 1 <= game.combo_marks[0][0] <= normals + max(1, len(special.hits))
    full = character.stats.health                              # 진화 보스는 체력이 크다
    lost = full - game.fighters[1].health
    assert 20 <= lost <= full // 2                              # 값어치는 있고, 한 콤보가 체력 절반을 넘지 않는다


@pytest.mark.parametrize("who", WHO)
def test_example_combo_is_a_true_combo(edition, who):
    """보기 콤보의 첫 타격부터 끝 타격까지 맞는 쪽은 한 번도 움직일 수 없다(콤보 수가 거짓이 아니다).
    콤보 수가 아니라 맞는 쪽 상태를 직접 본다(검토 2026-11-20: 수는 풀리는 틱에 0이 돼 그것으로는 볼 수 없다)."""
    character = edition.fighters[who]
    game = combo.start(character)
    right = game.fighters[1]
    states, hits = [], []
    for frame in combo.script(who):
        game.step(frame, NEUTRAL)
        states.append(right.state)
        mark = game.combo_marks[0]
        if mark is not None and mark[1] == game.tick:
            hits.append(len(states) - 1)
    assert len(hits) >= len(combo.example(who))
    between = set(states[hits[0]:hits[-1]])                    # 마지막 타격은 넘어뜨릴 수 있다(fall)
    assert between <= {"hit_high", "hit_low", "launched"}, between


@pytest.mark.parametrize("who", WHO)
def test_mashing_the_fastest_light_cannot_keep_a_rival_up(edition, who):
    assert combo.mash_ticks(edition.fighters[who]) is not None


@pytest.mark.parametrize("who", WHO)
def test_meter_full_best_combo_stays_under_half_health(edition, who):
    character = edition.fighters[who]
    assert combo.best_damage(character) <= character.stats.health // 2


# 2026-11-21 search_strongest가 찾은, 최대 체력 절반(72)을 넘는 길. 사용자: "마지막 균형 때 한 번에"(작업 기록 '둘째 묶음').
# 복지부는 올려치기·사슬 없이 서서 강 → 특수기 다섯(이어 넣기·이음만)인데, 셋째 단계가 솟구치는 기술 강 판이라 휴대폰
# [기술] + ↓ 로만 낸다(키보드 →↓→ + 강은 올려치기). 성평등부는 올려치기 + 강화판 둘이다(키보드로 낸다)
OVER_HALF = {"welfare": 84, "family": 76}


@pytest.mark.parametrize("who", [pytest.param(who, marks=pytest.mark.xfail(
    strict=True, raises=AssertionError, reason=f"한 콤보 {OVER_HALF[who]} > 72: 마지막 균형 때 고친다"))
    if who in OVER_HALF else who for who in WHO])
def test_strongest_known_combos_stay_under_half_health(edition, who):
    """찾아 둔 가장 센 콤보(기력 가득, 국방부는 뛰어들어 친 뒤)도 최대 체력의 절반을 넘지 않는다(설계 2절·7절).
    기후부·국방부는 검토(2026-11-20)의 빔 탐색, 나머지는 combo.search_strongest(2026-11-21)가 찾은 길이다.
    숫자를 바꿔 길이 끊기면 ValueError가 난다: 다시 찾아(--strongest) STRONGEST를 고친다."""
    worst = combo.strongest_damage(who)
    assert 40 <= worst <= edition.fighters[who].stats.health // 2, worst


def test_known_overshoot_is_the_only_failure_the_xfail_accepts():
    """알려진 초과(OVER_HALF)의 xfail은 한도 넘김(AssertionError)만 받는다. 고정한 길이 끊기는 ValueError는 실패로 드러나야
    한다(검토 2026-11-21: raises가 없으면 끊긴 길도 '여전히 넘는다'처럼 xfailed로 남는다)."""
    marks = {param.values[0]: param.marks for param in
             test_strongest_known_combos_stay_under_half_health.pytestmark[0].args[1] if hasattr(param, "marks")}
    assert set(marks) == set(OVER_HALF)
    for who, found in marks.items():
        (xfail,) = [mark for mark in found if mark.name == "xfail"]
        assert xfail.kwargs.get("strict") is True and xfail.kwargs.get("raises") is AssertionError, who


@pytest.mark.parametrize("who", sorted(OVER_HALF))
def test_known_overshoot_stays_as_recorded(who):
    """마지막 균형 전까지 알려진 초과가 더 커지거나 길이 끊기지 않는다(고치면 이 값과 OVER_HALF를 함께 지운다)."""
    assert combo.strongest_damage(who) == OVER_HALF[who]


def test_search_finds_at_least_the_example_combo(edition):
    """빔 탐색(좁게)이 찾은 콤보가 보기 콤보 앞 세 단계(약 → 약 → 올려치기)보다 약하지 않다."""
    climate = edition.fighters["climate"]
    steps = combo.example("climate")[:3]
    _room, delays = combo._search(climate, steps, meter=100)
    plain = combo.play(climate, steps, delays, meter=100, tail=150).damage
    (lead, found, found_delays), damage = combo.search_strongest(climate, width=2, depth=3)
    assert lead is None and len(found) == len(found_delays) <= 3
    assert damage >= plain > 0
    assert combo.play(climate, found, found_delays, meter=100, tail=150).damage == damage      # 같은 길을 다시 넣으면 같다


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
    """잡은 값(2026-11-20 계산 도구): 올려치기 속도 56, 중력 3, 다시 뜨는 표 45·40·35·30·25, 붙드는 8틱. 22명 같다."""
    assert (fighter_module.LAUNCH_GRAVITY, fighter_module.LAUNCH_DRIFT) == (3, 2)
    assert fighter_module.JUGGLE_POP == (45, 40, 35, 30, 25) and fighter_module.JUGGLE_HOLD == 8
    for who in WHO:
        hit = edition.fighters[who].moves[content.LAUNCH].hits[0]
        assert (hit.launch, hit.active[0], edition.fighters[who].moves[content.LAUNCH].total) == (56, 7, 30)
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


# ── 컴퓨터 콤보 순서표(콤보 설계 14절, 셋째 묶음) ──

def test_cpu_tables_cover_every_fighter(edition):
    """표(ministry_fighter/cpu_combo.py)가 도구와 같은 22명을 담고, 도구는 표를 읽는다(같은 값이 두 곳에 있지 않게)."""
    assert set(cpu_combo.ENDER) == set(cpu_combo.ROUTE_DELAYS) == set(edition.fighters) == set(combo.WHO)
    assert set(cpu_combo.ROUTE_GAP) == set(cpu_combo.CHAIN_GAP) == set(combo.WHO)
    for who in combo.WHO:
        assert len(cpu_combo.ROUTE_DELAYS[who]) == len(cpu_combo.route(who)) and cpu_combo.ROUTE_DELAYS[who][0] == 0
    assert combo.SPECIAL is cpu_combo.ENDER and combo.SHORT is cpu_combo.SHORT
    assert combo.example("climate") == cpu_combo.route("climate") and combo.EARLY_TAP == cpu_combo.EARLY_TAP


@pytest.mark.parametrize("who", WHO)
def test_cpu_route_delays_land_the_whole_route(edition, who):
    """어려움 컴퓨터가 쓰는 단계별 틱(도구 _search의 가운데 값)으로 보기 콤보가 끝까지 맞는다. 숫자를 바꿔 끊기면
    도구 --table로 다시 찍어 ROUTE_DELAYS를 고친다."""
    run = combo.play(edition.fighters[who], cpu_combo.route(who), cpu_combo.ROUTE_DELAYS[who])
    assert run.landed == len(cpu_combo.route(who))


@pytest.mark.parametrize("who", WHO)
def test_cpu_chain_lands_for_everyone(edition, who):
    """보통 컴퓨터의 사슬: 약 → (맞은 뒤 2틱) 강 → (맞은 뒤 0틱) 끝 특수기가 22명 모두 맞는다(공통 틱 하나)."""
    run = combo.play(edition.fighters[who], cpu_combo.chain(who), cpu_combo.CHAIN_DELAYS)
    assert run.landed == 3


@pytest.mark.parametrize("who", WHO)
def test_cpu_route_lands_from_every_gap_up_to_its_limit(edition, who):
    """어려움이 보기 콤보를 시작하는 가장 먼 거리(ROUTE_GAP): 맞닿은 14도트부터 그 거리까지 모두 끝까지 맞고, 한 도트 더
    멀면 끊긴다(표가 그 캐릭터의 끝이다. 코드 검토 2026-11-21: 약이 닿기만 하면 시작해 실제 판의 60%가 둘째 단계에서 빗나갔다)."""
    character, steps, delays = edition.fighters[who], cpu_combo.route(who), cpu_combo.ROUTE_DELAYS[who]
    limit = cpu_combo.ROUTE_GAP[who]
    assert all(combo.play(character, steps, delays, gap=gap).landed == len(steps) for gap in range(combo.GAP, limit + 1))
    assert combo.play(character, steps, delays, gap=limit + 1).landed < len(steps)


@pytest.mark.parametrize("who", WHO)
def test_cpu_chain_lands_from_every_gap_up_to_its_limit(edition, who):
    character, steps = edition.fighters[who], cpu_combo.chain(who)
    limit = cpu_combo.CHAIN_GAP[who]
    assert all(combo.play(character, steps, cpu_combo.CHAIN_DELAYS, gap=gap).landed == 3
               for gap in range(combo.GAP, limit + 1))
    assert combo.play(character, steps, cpu_combo.CHAIN_DELAYS, gap=limit + 1).landed < 3
