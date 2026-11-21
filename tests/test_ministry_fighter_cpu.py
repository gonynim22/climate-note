"""「정부대전」 컴퓨터 상대: 사람처럼 키를 눌러 싸우고, 난이도에 따라 늦게 보고 덜 막는다."""
import ast
from dataclasses import replace
import os
from pathlib import Path

import pytest

from ministry_fighter import content, cpu
from ministry_fighter import match as match_module
from ministry_fighter.controllers import Dummy
from ministry_fighter.cpu import Cpu
from ministry_fighter.inputs import InputFrame, hold, tap
from ministry_fighter.match import Match
from ministry_fighter.view_math import SUB
from tools.dev_ministry_fighter_balance import SeededDice

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


@pytest.fixture(scope="module")
def climate(edition):
    return edition.characters["climate"]


@pytest.fixture(scope="module")
def defense(edition):
    return edition.characters["defense"]


class Script:
    """정해 둔 입력을 차례로 내고, 다 쓰면 가만히 있는 상대."""

    def __init__(self, frames):
        self.frames = list(frames)

    def frame(self, match, side):
        return self.frames.pop(0) if self.frames else InputFrame()


def step(game: Match, left, right) -> None:
    game.step(left.frame(game, 0), right.frame(game, 1))


def place(game: Match, left_at: int, gap: int) -> None:
    game.fighters[0].x, game.fighters[1].x = left_at * SUB, (left_at + gap) * SUB


# ── 같은 주사위면 같은 판 ──

def test_same_dice_gives_the_same_match(climate):
    def run(seed):
        game = Match(climate, climate, intro=False)
        player, dummy = Cpu("normal", SeededDice(seed)), Dummy("stand")
        seen = []
        for _ in range(1200):
            step(game, player, dummy)
            seen.append(game.snapshot())
        return seen
    assert run(5) == run(5)
    assert run(5) != run(6)                                   # 주사위를 실제로 쓴다


# ── 보고 움직이기 ──

@pytest.mark.parametrize("side", [0, 1])
def test_cpu_walks_in_and_hits_a_standing_dummy(defense, climate, side):
    game = Match(defense, climate, intro=False) if side == 0 else Match(climate, defense, intro=False)
    player, dummy = Cpu("normal", SeededDice(3)), Dummy("stand")
    controllers = (player, dummy) if side == 0 else (dummy, player)
    target = game.fighters[1 - side]
    for _ in range(600):
        step(game, *controllers)
        if target.health < target.stats.health:
            break
    assert target.health < target.stats.health


def _hit_by_a_shot(defense, climate, level: str, seed: int) -> bool:
    """오른쪽 기후부가 110도트 밖에서 바람도 출근한다(약)를 한 번 쏜다. 왼쪽 컴퓨터가 그 탄에 맞았는가."""
    game = Match(defense, climate, intro=False)
    place(game, 40, 110)
    player, shooter = Cpu(level, SeededDice(seed)), Script([hold(2), hold(3), tap(6, "main_light")])
    for _ in range(140):
        step(game, player, shooter)
    return game.fighters[0].health < defense.stats.health - 1             # 막으면 깎임 피해 1뿐


def test_hard_blocks_most_shots_and_easy_few(defense, climate):
    hard = sum(_hit_by_a_shot(defense, climate, "hard", seed) for seed in range(20))
    easy = sum(_hit_by_a_shot(defense, climate, "easy", seed) for seed in range(20))
    assert hard <= 6 and easy >= 12, (hard, easy)


@pytest.fixture
def always_blocks(monkeypatch):
    """어려움을 '보는 즉시 늘 막는' 값으로 바꾼다."""
    monkeypatch.setitem(cpu.LEVELS, "hard", replace(cpu.LEVELS["hard"], block=100, reaction=0))


def test_cpu_blocks_low_attacks_crouching(always_blocks, defense, climate):
    game = Match(defense, climate, intro=False)
    place(game, 100, 18)
    game.step(InputFrame(), tap(2, "sub_light"))              # 상대가 앉아 발 약을 시작한 뒤부터 컴퓨터가 본다
    player, kicker = Cpu("hard", SeededDice(1)), Script([hold(2)] * 30)
    assert player.frame(game, 0) == hold(1)
    states = []
    for _ in range(30):
        step(game, player, kicker)
        states.append(game.fighters[0].state)
    assert "block_crouch" in states and "hit_low" not in states


def test_cpu_blocks_jump_ins_standing(always_blocks, defense, climate):
    game = Match(defense, climate, intro=False)
    place(game, 100, 40)
    jumper = Script([hold(9)] + [hold(5)] * 18 + [tap(5, "main_heavy")] + [hold(5)] * 40)
    while game.fighters[1].y == 0:                            # 상대가 뜬 뒤부터 컴퓨터가 본다
        game.step(InputFrame(), jumper.frame(game, 1))
    player = Cpu("hard", SeededDice(1))
    states = []
    for _ in range(60):
        step(game, player, jumper)
        states.append(game.fighters[0].state)
    assert "block_stand" in states and "hit_high" not in states


def test_cpu_throws_when_close(defense, climate):
    def thrown(seed):
        game = Match(defense, climate, intro=False)
        place(game, 100, 15)
        player, dummy = Cpu("hard", SeededDice(seed)), Dummy("stand")
        for _ in range(120):
            step(game, player, dummy)
            if game.fighters[1].state == "held":
                return True
        return False
    assert any(thrown(seed) for seed in range(20))


@pytest.mark.parametrize("seed", range(10))
def test_cpu_backed_against_the_wall_still_fights(defense, climate, seed):
    game = Match(defense, climate, intro=False)
    place(game, match_module.WALL, 16)
    player, attacker = Cpu("normal", SeededDice(seed)), Dummy("attack")
    states = set()
    for _ in range(300):
        step(game, player, attacker)
        states.add(game.fighters[0].state)
    assert states & {"attack", "air"}


# ── 판 밖에서는 조용하다, 다시 시작하면 잊는다 ──

def test_cpu_is_quiet_during_intro_and_after_the_match(climate):
    game = Match(climate, climate)                            # 등장 장면부터
    player, dummy = Cpu("hard", SeededDice(2)), Dummy("stand")
    while game.phase == "intro":
        assert player.frame(game, 0) == InputFrame() and not player.busy
        game.step(InputFrame(), InputFrame())
    game.fighters[1].health = 0
    step(game, player, dummy)
    assert game.phase == "over"
    for _ in range(20):
        assert player.frame(game, 0) == InputFrame() and not player.busy
        game.step(InputFrame(), InputFrame())


def test_reset_forgets_a_half_entered_plan(climate):
    game = Match(climate, climate, intro=False)
    player, dummy = Cpu("normal", SeededDice(4)), Dummy("stand")
    for _ in range(400):
        step(game, player, dummy)
        if player.busy:
            break
    assert player.busy
    player.reset()
    assert not player.busy


def test_unknown_level_is_refused():
    with pytest.raises(ValueError):
        Cpu("nightmare")
    player = Cpu("easy")
    with pytest.raises(ValueError):
        player.level = "x"
    player.level = "hard"
    assert player.level == "hard"


def test_levels_are_easy_normal_hard_in_that_order():
    assert list(cpu.LEVELS) == ["easy", "normal", "hard"]
    easy, normal, hard = cpu.LEVELS.values()
    assert easy.reaction > normal.reaction > hard.reaction
    assert easy.block < normal.block < hard.block


def test_cpu_module_does_not_use_qt_clock_or_random():
    tree = ast.parse(Path(cpu.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not names & {"PySide6", "random", "time"}


# ── 특수기·이어 넣기·기력 ──

VERSION_BUTTONS = {"light": ("main_light",), "heavy": ("main_heavy",), "ex": ("main_light", "main_heavy")}


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_motion_frames_make_each_command(edition, climate, who):
    """만든 입력 목록을 실제 입력 판정에 넣으면 그 판의 기술이 나간다(↓↙←의 끝 ←이 막기·뒤로 빠지기가 되지 않는다)."""
    character = edition.characters[who]
    for motion, versions in character.commands.items():
        if motion == content.LAUNCH:             # 컴퓨터는 올려치기를 넣지 않는다(입력 목록도 만들지 않는다)
            continue
        for version, target in versions.items():
            game = Match(character, climate, intro=False)
            place(game, 60, 120)
            me = game.fighters[0]
            me.meter = 100 if motion == "super" else (50 if version == "ex" else 0)
            for frame in cpu.motion_frames(motion, VERSION_BUTTONS[version]):
                game.step(frame, InputFrame())
            assert (me.state, me.move.name if me.move else None) == ("attack", target), (who, motion, version)


def test_roles_read_the_move_data(climate, defense):
    assert cpu.roles(climate) == {"qcf": "shot", "qcb": "rush", "charge_up": "rise"}
    assert cpu.roles(defense) == {"qcf": "rush", "qcb": "strike", "charge_up": "rise"}


def _cancels(edition, who: str, level: str, seed: int) -> int:
    """닿은 기본기에서 중립을 거치지 않고 특수기로 바뀐 횟수."""
    character = edition.characters[who]
    specials = {name for versions in character.commands.values() for name in versions.values()}
    game = Match(character, edition.characters["climate"], intro=False)
    player, dummy = Cpu(level, SeededDice(seed)), Dummy("stand")
    me, count, before = game.fighters[0], 0, None
    for _ in range(1200):
        step(game, player, dummy)
        now = me.move.name if me.state == "attack" and me.move is not None else None
        if before is not None and before[0] in content.NORMALS and before[1] and now in specials:
            count += 1
        before = (now, bool(me.connected)) if now is not None else None
        game.fighters[1].health = 100                         # 판이 끝나지 않게
    return count


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_hard_cancels_a_landed_normal_into_a_special_and_easy_never_does(edition, who):
    hard = sum(_cancels(edition, who, "hard", seed) for seed in range(10))
    easy = sum(_cancels(edition, who, "easy", seed) for seed in range(10))
    assert hard >= 3 and easy == 0, (hard, easy)


def _spent(edition, who: str, level: str, seed: int) -> set:
    """기력 100으로 시작해 1,800틱 동안 낸 기력 쓰는 동작."""
    character = edition.characters[who]
    game = Match(character, edition.characters["climate"], intro=False)
    game.fighters[0].meter = 100
    player, dummy = Cpu(level, SeededDice(seed)), Dummy("stand")
    me, used = game.fighters[0], set()
    for _ in range(1800):
        step(game, player, dummy)
        if me.state == "attack" and me.move is not None and me.move.cost:
            used.add(me.move.name)
        game.fighters[1].health = 100
    return used


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_easy_never_spends_meter_and_hard_uses_the_super(edition, who):
    assert all(not _spent(edition, who, "easy", seed) for seed in range(5))
    assert sum("super" in _spent(edition, who, "hard", seed) for seed in range(5)) >= 3


class JumpIn:
    """뛰어드는 사람: wait틱 뒤 45~70도트에서 앞으로 한 번 뛰어 내려오며 강하게 친다. 가까우면 물러나고 멀면 다가간다."""

    def __init__(self, wait: int = 0):
        self.wait, self.after = wait, None                    # after: 뛴 뒤 지난 틱

    def frame(self, match, side):
        me, other = match.fighters[side], match.fighters[1 - side]
        if self.after is not None:
            self.after += 1
            return tap(5, "main_heavy") if self.after == 22 else hold(5)
        if self.wait > 0:
            self.wait -= 1
            return InputFrame()
        if not me.actionable():
            return InputFrame()
        gap = abs(other.x - me.x) // SUB
        if gap < 45:
            return hold(4)
        if gap > 70:
            return hold(6)
        self.after = 0
        return hold(9)


def _jump_in(edition, who: str, level: str, seed: int, wait: int = 0):
    """뛰어드는 상대 한 번: (컴퓨터가 뛰어든 공격에 맞지 않았는가, 낸 동작 이름들, 상대가 공중에서 떨어졌는가)."""
    game = Match(edition.characters[who], edition.characters["climate"], intro=False)
    place(game, 60, 60)
    jumper, player = JumpIn(wait), Cpu(level, SeededDice(seed))
    me, other = game.fighters
    moves, dropped, health, before = set(), False, None, None
    for _ in range(600):
        if jumper.after == 0:
            health = me.health                                # 뛰는 순간의 체력
        step(game, player, jumper)
        if me.move is not None:
            moves.add(me.move.name)
        if other.state == "fall" and before is not None and before > 0:
            dropped = True
        before = other.y
        if jumper.after is not None and jumper.after > 50:
            break
    return health is not None and me.health >= health - 1, moves, dropped


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_hard_answers_jump_ins_more_than_easy(edition, who):
    """뛰어든 공격을 막거나 떨어뜨린 판: 어려움은 대부분, 쉬움은 드물게."""
    hard = sum(_jump_in(edition, who, "hard", seed, wait=60)[0] for seed in range(10))
    easy = sum(_jump_in(edition, who, "easy", seed, wait=60)[0] for seed in range(10))
    assert hard >= 6 and easy <= 4 and hard - easy >= 3, (hard, easy)


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_charged_cpu_meets_a_jump_in_with_its_rising_move(edition, who, monkeypatch):
    """모아 둔 솟구치기 기술(무적으로 시작)이 있으면 뛰어드는 상대를 그것으로 맞받는다."""
    monkeypatch.setitem(cpu.LEVELS, "hard", replace(cpu.LEVELS["hard"], anti_air=100, reaction=0, rest=(300, 300)))
    rising = set(edition.characters[who].commands["charge_up"].values())
    results = [_jump_in(edition, who, "hard", seed, wait=150) for seed in range(6)]
    assert all(moves & rising for _clean, moves, _dropped in results)
    assert sum(dropped for _clean, _moves, dropped in results) >= 3


# ── 난이도와 균형(고정 씨앗, tools/dev_ministry_fighter_balance.py와 같은 계산) ──

from tools import dev_ministry_fighter_balance as balance  # noqa: E402


SEEDS = range(8)        # 스무 명은 씨앗 여덟(캐릭터마다 80판, 짝마다 48판)으로 잰다(사용자 결정 2026-11-17)
# 균형을 맞춘 캐릭터: 명단 스무 명 모두(5단계 ① 과제 5, 사용자 결정 2026-11-14 '20명이 다 들어온 뒤 한 번')
TUNED = tuple(content.load_edition(DATA).characters)
# 씨앗 × 판(짝) 번호 범위로 나눠 돌린다(결과는 한 프로세스와 같다, test_ministry_fighter_tools가 지킨다). 스무 명이면
# 씨앗 넷으로만 나눠도 짝 승률 표가 하네스의 시험당 120초를 넘는다
JOBS = balance.default_jobs()           # 코어 수, Windows 일꾼 상한 61 안


@pytest.fixture(scope="module")
def masher_wins():
    """난이도 → 컴퓨터 캐릭터 → Masher가 이긴 판(씨앗 4개, 컴퓨터 캐릭터마다 40판). easy_final은 쉬움 결승."""
    return {key: balance.masher_table(level, 10 * len(TUNED), tuple(SEEDS), final=final, ids=TUNED, jobs=JOBS)
            for key, level, final in (("easy", "easy", False), ("easy_final", "easy", True),
                                      ("normal", "normal", False), ("hard", "hard", False))}


def test_a_masher_gets_past_both_bosses_on_easy():
    """설계 4절: 쉬움은 처음 하는 사람이 끝까지. 아무 단추 대역이 쉬움 중간·최종 보스 3:1 겨루기 각각 절반(80번 중 40번)
    이상 이긴다(5단계 ① 과제 5)."""
    for boss in ("boss_finance", "boss_budget"):
        wins = balance.boss_table("masher", 10, tuple(SEEDS), boss=boss, level="easy", jobs=JOBS)
        assert wins >= 40, (boss, wins)


def test_bosses_sit_in_the_normal_band():
    """보통: 보통 컴퓨터 대역이 중간 보스를 40~70%(80번 중 32~56), 최종 보스를 30~60%(24~48) 이기고, 아무 단추 대역은
    중간·최종 보스를 각각 35%(28번) 넘게 이기지 못한다(5단계 ① 과제 5, 특수기를 익힌 사람이 몇 번 안에 넘는 벽. 보스는
    아무 단추에 특히 강해 아래 한계는 두지 않는다: 체력 620에서 중간 8·최종 2/80. 처음 하는 사람은 쉬움으로 넘고, 보스에게
    지면 난이도를 낮추라는 안내를 띄운다. 사용자 결정 2026-11-17 '안내 넣기').

    임시(2026-11-21 컴퓨터 콤보, 콤보 설계 14.4절 사용자 결정 '넘으면 임시로 넓히기'): 보스도 보통 사슬 콤보를 써서
    보통 대역이 최종 보스를 이기는 판이 20/80으로 하한 24 밑이다(중간 보스 45, 아무 단추 2·0). 승률 묶음까지 최종 보스
    하한을 FINAL_BOSS_LOW(20)로 둔다. 되돌릴 자리: FINAL_BOSS_LOW를 24로.
    """
    middle = balance.boss_table("normal", 10, tuple(SEEDS), boss="boss_finance", jobs=JOBS)
    final = balance.boss_table("normal", 10, tuple(SEEDS), boss="boss_budget", jobs=JOBS)
    masher_middle = balance.boss_table("masher", 10, tuple(SEEDS), boss="boss_finance", jobs=JOBS)
    masher = balance.boss_table("masher", 10, tuple(SEEDS), boss="boss_budget", jobs=JOBS)
    assert 32 <= middle <= 56 and FINAL_BOSS_LOW <= final <= 48 and masher_middle <= 28 and masher <= 28, (
        middle, final, masher_middle, masher)


FINAL_BOSS_LOW = 20                     # 임시(2026-11-21 컴퓨터 콤보): 사용자 기준은 24(30%). 위 시험의 '임시' 설명
NORMAL_LOW, NORMAL_HIGH, HARD_LIMIT = 10, 48, 10    # 보통 아래·어려움 한계는 임시(사용자 기준 16·8). 보통 위는 사용자 기준


@pytest.mark.timeout(400)        # 대역 고정물(난이도 넷 × 스무 명 × 80판)이 약 100초다
def test_a_button_masher_beats_easy_and_loses_to_hard(masher_wins):
    """설계 4절·사용자 결정(2026-11-13, 3단계 첫 과제): 컴퓨터 캐릭터마다 기후부 컴퓨터 수준.

    아무 단추나 누르는 사람(처음 하는 사람의 대역)이 이기는 판: 쉬움 85% 이상, 쉬움 결승 60% 이상, 보통 20~60%,
    어려움 10% 이하(80판 기준 68·48·16~48·8). 보통은 스무 명을 맞춘 뒤 25~55%에서 넓혔다(사용자 결정 2026-11-17).

    임시(2026-11-20 콤보 첫 묶음): 기본기 사슬이 생겨 아무 단추 대역도 약 → 강이 이어진다. 1600판 중 이긴 판이
    보통 566 → 699(35% → 44%, 법무부 한 명이 53판으로 48판을 넘음), 어려움 49 → 86(3% → 5%, 다섯 캐릭터가 8판을 넘음:
    통일 11·국방 10·보훈 9·성평등 9·중기 15), 쉬움은 그대로다. 사슬 창을 2~4틱으로 좁혀도 같았다(진짜 콤보에서 오는
    이득이다). 컴퓨터가 콤보를 배우는 묶음과 맨 마지막 승률 맞추기 전까지 보통 위 한계를 54판, 어려움 한계를 16판으로
    둔다. 사용자 기준(보통 48·어려움 8)을 되돌릴 자리다: NORMAL_HIGH·HARD_LIMIT를 48·8로 돌리면 된다.

    2026-11-21 컴퓨터 콤보(콤보 설계 14절): 컴퓨터도 사슬·공중 콤보를 쓰자(시작 거리 ROUTE_GAP·CHAIN_GAP 안에서만) 1600판 중
    이긴 판이 보통 699 → 518(32%, 캐릭터마다 10~40), 어려움 86 → 62(0~10)로 내렸다. 보통 위 한계는 사용자 기준 48을 다시
    지킨다(임시 54를 되돌렸다). 보통 컴퓨터가 센 산업 10·행안 15가 아래 한계 16 밑이고 어려움 한 캐릭터가 10판이라, 승률
    묶음까지 NORMAL_LOW 10·HARD_LIMIT 10으로 둔다(사용자 결정 '넘으면 임시로 넓히기'). 되돌릴 자리: 16·8로.
    """
    for character in TUNED:
        assert masher_wins["easy"][character] >= 68, masher_wins
        assert masher_wins["easy_final"][character] >= 48, masher_wins
        assert NORMAL_LOW <= masher_wins["normal"][character] <= NORMAL_HIGH, masher_wins
        assert masher_wins["hard"][character] <= HARD_LIMIT, masher_wins


def test_masher_wins_fall_as_the_level_rises(masher_wins):
    """난이도가 오를수록 대역이 이기는 판이 줄어든다. 80판에서 두 판까지의 뒤집힘은 흔들림으로 본다(쉬움·쉬움 결승은
    둘 다 80판 가까이라 한 판으로 뒤집혔다, 5단계 ① 과제 5)."""
    order = ("easy", "easy_final", "normal", "hard")
    for character in TUNED:
        for easier, harder in zip(order, order[1:]):
            assert masher_wins[easier][character] + 2 >= masher_wins[harder][character], (character, masher_wins)


TOTAL_SHARE = (0.34, 0.64)              # 임시(2026-11-21 컴퓨터 콤보): 사용자 기준은 (0.4, 0.6). 아래 시험의 '임시' 설명


@pytest.mark.timeout(400)        # 짝 190개 × 48판이 약 200초다
def test_every_character_is_even_at_normal():
    """설계 12절: 한쪽으로 크게 기운 캐릭터가 없다(보통 컴퓨터끼리 짝마다 씨앗 8개 × 6판, 자리 반씩).

    캐릭터마다 다른 모두에 대한 합계가 40~60%(스무 명이면 912판 중 365~547승), 어느 짝도 15~85%(48판 중 8~40승)다.
    짝은 스무 명을 맞춘 뒤 25~75%에서 넓혔다(사용자 결정 2026-11-17: 190짝 가운데 상성 14개가 남았다).

    임시(2026-11-21 컴퓨터 콤보, 사용자 결정 '넘으면 임시로 넓히기'): 보통 컴퓨터가 사슬 콤보를 쓰자 합계가 319~577로
    벌어졌다(센 쪽 산업 577·기획처 555, 약한 쪽 문체 319·외교 321·국방 350. 손발이 짧은 셋은 맞닿아야 콤보를 시작한다).
    짝은 8~40으로 그대로다. 승률 묶음까지 합계를 TOTAL_SHARE(34~64%)로 둔다. 되돌릴 자리: TOTAL_SHARE를 (0.4, 0.6)으로.
    """
    table = balance.win_tables("normal", 6, tuple(SEEDS), ids=TUNED, jobs=JOBS)
    pair_games = 6 * len(SEEDS)
    games = pair_games * (len(TUNED) - 1)
    for character in TUNED:
        total = sum(table[(character, other)] for other in TUNED if other != character)
        assert TOTAL_SHARE[0] * games <= total <= TOTAL_SHARE[1] * games, (character, total, table)
    for pair, wins in table.items():
        assert 0.15 * pair_games <= wins <= 0.85 * pair_games, (pair, wins, table)


@pytest.mark.parametrize("character", ["defense", "culture"])
def test_a_normal_computer_is_not_swept_by_a_masher_with_the_same_reach(character):
    """손발 길이가 같은 상대(4단계 첫 묶음 진단): 사거리가 긴 쪽처럼 물러나며 재다가 아무 단추 대역에게 40판 중
    35~40판을 졌다. 길이가 같으면 짧은 쪽처럼 막으며 기다리고 헛친 틈에 파고든다."""
    masher_wins = 0
    for index in range(40):
        masher, computer = balance.Masher(SeededDice(index)), Cpu("normal", SeededDice(index + 500))
        if index % 2 == 0:
            masher_wins += balance.play(masher, computer, character, character) == "left"
        else:
            masher_wins += balance.play(computer, masher, character, character) == "right"
    assert masher_wins <= 28, masher_wins


# ── 검토 지적: 제자리 점프 공격, 넘어지는 상대, 공중의 컴퓨터 ──

class JumpAttack:
    """제자리에서 계속 뛰고 내려오며 강하게 치는 사람(검토에서 찾은 허점)."""

    def frame(self, match, side):
        me = match.fighters[side]
        if me.state == "air" and me.y > 0 and me._air_tick > me.stats.air_ticks // 2 and me.move is None:
            return tap(8, "main_heavy")
        return hold(8)


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_jumping_in_place_with_a_heavy_does_not_beat_hard(edition, who):
    wins = 0
    for seed in range(10):
        game = Match(edition.characters[("climate", "defense")[seed % 2]], edition.characters[who], intro=False)
        player, jumper = Cpu("hard", SeededDice(seed)), JumpAttack()
        while game.phase != "over":
            step(game, jumper, player)
        wins += game.result == "left"
    assert wins <= 1, wins                                   # 3단계: 두 캐릭터 모두 10판 중 1판 이하


def test_a_falling_opponent_is_not_a_jump_in(always_blocks, defense, climate):
    """넘어져 떠 있는 상대(fall)를 뛰어든 상대로 읽고 막거나 물러나지 않는다."""
    game = Match(defense, climate, intro=False)
    place(game, 100, 30)
    falling = game.fighters[1]
    falling.take_hit(climate.moves["special_rise_light"].hits[0], blocked=False, toward=1)
    game.step(InputFrame(), InputFrame())
    assert falling.state == "fall" and falling.y > 0
    player = Cpu("hard", SeededDice(1))
    for _ in range(8):
        player.frame(game, 0)
        assert player._guard is None and not player._anti_air       # 막기·맞받아치기로 정하지 않는다
        game.step(InputFrame(), InputFrame())


def test_cpu_in_the_air_does_not_give_up_its_jump_to_block(always_blocks, defense, climate):
    """공중에서는 막을 수 없다: 새 위협이 보여도 막기로 정하지 않고 하던 것을 이어 간다."""
    game = Match(defense, climate, intro=False)
    place(game, 100, 20)
    for frame in [hold(8)] + [hold(5)] * 6:                   # 컴퓨터 쪽 사람이 먼저 제자리에서 뛰어 공중에 있다
        game.step(frame, InputFrame())
    assert game.fighters[0].state == "air"
    game.step(InputFrame(), tap(5, "main_heavy"))            # 상대가 치기 시작했다
    player = Cpu("hard", SeededDice(1))
    assert player.frame(game, 0) not in (hold(1), hold(4))


# ── 결승 보정(3단계): 같은 난이도에서 더 잘 싸운다. 능력치는 그대로 ──

@pytest.mark.parametrize("name", ["easy", "normal", "hard"])
def test_boosted_blocks_and_attacks_a_little_more_often(name):
    """사용자 결정(2026-11-14): 결승 보정은 막기·치기·특수기·맞받아치기 +5%p(최대 95)뿐이다. 늦음·쉬는 틱은 그대로다.
    콤보 확률(chain·route, 콤보 설계 14.4절)도 같이 올리되 쓰지 않는 콤보(0)는 0으로 둔다."""
    level = cpu.LEVELS[name]
    boosted = cpu.boosted(level)
    for field in ("block", "attack", "special", "anti_air"):
        assert getattr(boosted, field) == min(95, getattr(level, field) + 5), field
    for field in ("chain", "route"):
        assert getattr(boosted, field) == (min(95, getattr(level, field) + 5) if getattr(level, field) else 0), field
    assert ((boosted.reaction, boosted.rest, boosted.combo, boosted.meter)
            == (level.reaction, level.rest, level.combo, level.meter))


def test_the_final_is_a_little_stronger_not_a_wall():
    """설계 4절 '조금 더 세다'(사용자 결정 2026-11-14): 보통 컴퓨터가 대신 치면 3대3 결승을 보통 상대보다 덜 이기되 25% 이상
    이긴다(씨앗 40개). 늦음 3/4·확률 +10%p·쉬는 틱 3/4이던 보정은 벽이었다(씨앗 40개에서 0번, 보통 상대 23번).

    임시(2026-11-21 컴퓨터 콤보, 사용자 결정 '넘으면 임시로 넓히기'): 보통 대역도 사슬 콤보를 쓰자 40번에서 보통 23·결승 23으로
    같아졌다. 승률 묶음까지 '결승이 더 이기지는 않는다'만 본다. 되돌릴 자리: final <= plain을 final < plain으로."""
    plain, final = balance.bout_wins("normal", 40), balance.bout_wins("normal", 40, final=True)
    assert 10 <= final <= plain, (plain, final)               # 40번(4단계 최종 검토 뒤 20번에서 늘림: 흔들림이 컸다)


def test_a_final_computer_keeps_its_boost_when_the_level_changes():
    player = Cpu("easy", SeededDice(1), final=True)
    assert player.final and player._level == cpu.boosted(cpu.LEVELS["easy"])
    player.level = "hard"
    assert player.final and player.level == "hard" and player._level == cpu.boosted(cpu.LEVELS["hard"])
    assert not Cpu("hard", SeededDice(1)).final


# ── 판 길이(5단계 ① 과제 4: 판 45초·체력 240, 한 판 약 42초) ──

REFERENCE = ("climate", "defense")           # 3단계에서 판 길이를 맞춘 짝. 판 길이는 이 짝으로 지킨다


def test_draws_stay_rare_at_normal():
    """판 시간을 45초로 줄여 시간 끝 판정이 늘어도 보통 컴퓨터끼리 스무 명 40판에서 비긴 판은 2판(5%) 이하다(5단계 ① 과제 4)."""
    _seconds, _timeouts, draws = balance.round_lengths("normal", 40, 0)
    assert draws <= 2, draws


ROUND_LOW = 18                          # 임시(2026-11-21 컴퓨터 콤보): 사용자 기준은 20초. 아래 시험의 '임시' 설명


def test_rounds_mostly_end_by_ko_at_normal():
    """기준 짝의 판 길이(손질 2묶음, 사용자 2026-11-17 '에너지가 너무 많다' → 체력 0.6배·강 1.5배): 12판 평균 20~32초,
    시간 끝 3판 이하. 체력 144에서 22.5초·0판을 쟀다(체력 240 때는 43.1초·5판).

    임시(2026-11-21 컴퓨터 콤보, 사용자 결정 '넘으면 임시로 넓히기'): 보통 컴퓨터가 사슬 콤보를 쓰자 18.3초·0판으로
    줄었다(스무 명 40판은 26.4초·0판). 승률 묶음까지 아래 한계를 ROUND_LOW(18)초로 둔다. 되돌릴 자리: ROUND_LOW를 20으로."""
    seconds, timeouts, _draws = balance.round_lengths("normal", 12, 0, ids=REFERENCE)
    assert ROUND_LOW <= seconds <= 32 and timeouts <= 3, (seconds, timeouts)


def test_few_rounds_reach_the_time_limit():
    """보통 컴퓨터끼리 스무 명 40판에서 시간 끝은 10판 이하(손질 2묶음 설계 4절). 체력 144에서 평균 28.9초·1판, 체력
    240 때는 44.6초·36판이었다(판이 거의 모두 시간 끝으로 끝나 사용자가 '에너지가 너무 많다'고 했다)."""
    _seconds, timeouts, _draws = balance.round_lengths("normal", 40, 0)
    assert timeouts <= 10, timeouts


# ── 모으며 기다리기(3단계 진단: 보통·어려움 컴퓨터가 맞은 순간의 절반이 '아래만 쥐고 앉아 있던' 때였다) ──

@pytest.mark.parametrize("poke", ["sub_light", "main_light"])
def test_a_computer_charging_while_it_waits_holds_down_back_and_blocks(climate, defense, poke, monkeypatch):
    """솟구치기 기술을 모으며 기다리는 컴퓨터는 아래·뒤(↙)를 쥔다: 공격을 보기 전에도 낮은 공격·서서 치기가 막힌다.

    늦음 60틱이면 공격을 보고 막기로 정할 틈이 없다(막힌 것은 기다리는 자세 덕분이다).
    """
    monkeypatch.setitem(cpu.LEVELS, "normal", replace(cpu.LEVELS["normal"], block=100, reaction=60))
    for who in (climate, defense):
        game = Match(climate, who, intro=False)
        place(game, 150, 18)
        player = Cpu("normal", SeededDice(3))
        player._rest = 300                                    # 결정 사이에 쉬는 중(기다리며 모은다)
        attacker = Script([hold(5)] * 30 + [tap(2 if poke == "sub_light" else 5, poke)] + [hold(5)] * 40)
        states = set()
        for _ in range(70):
            step(game, attacker, player)
            states.add(game.fighters[1].state)
        assert "block_crouch" in states and game.fighters[1].health == who.stats.health, (who.id, states)


@pytest.mark.parametrize("block, expected", [(0, {2}), (100, {1})])
def test_waiting_crouch_blocks_as_often_as_the_level_blocks(climate, defense, block, expected, monkeypatch):
    """기다리는 동안 앉아 막을지(↙)·그냥 모을지(↓)도 난이도의 막기 확률로 정한다(보통은 반쯤, 어려움은 거의 늘)."""
    monkeypatch.setitem(cpu.LEVELS, "normal", replace(cpu.LEVELS["normal"], block=block))
    seen = set()
    for seed in range(6):
        game = Match(climate, defense, intro=False)
        place(game, 100, 120)
        player = Cpu("normal", SeededDice(seed))
        player._rest = 40
        seen |= {player.frame(game, 1).direction for _ in range(40)}
    assert seen == expected, seen


# ── 손발이 짧은 쪽(3단계 진단: 국방부가 상대 사거리 안에서 기다리거나 걸어 들어가다 맞았다) ──

def _whiff_punished(defense, climate, level: str, seed: int) -> bool:
    """멀리서 헛친 기후부의 길게 찌르기를 국방부 컴퓨터가 그 회복 구간에 파고들어 맞혔는가."""
    game = Match(climate, defense, intro=False)
    place(game, 120, 44)                                  # 길게 찌르기(29 + 몸 반 폭)가 닿지 않는 거리
    player = Cpu(level, SeededDice(seed))
    player._rest = 60                                     # 처음엔 기다리고 있다
    whiff = Script([hold(5)] * 20 + [tap(5, "main_heavy")] + [hold(5)] * 60)
    start = climate.stats.health
    for _ in range(80):
        step(game, whiff, player)
        if game.fighters[0].health < start:
            return True
    return False


def test_an_outranged_hard_computer_punishes_a_whiff(defense, climate):
    """손발이 짧은 캐릭터는 상대가 헛친 회복 구간에 돌진 특수기나 달리기로 파고든다(어려움은 대부분)."""
    hard = sum(_whiff_punished(defense, climate, "hard", seed) for seed in range(10))
    assert hard >= 7, hard


def test_a_computer_without_a_rush_punishes_a_whiff_with_its_other_special(defense, climate, monkeypatch):
    """손발이 짧은 쪽은 헛친 틈에 돌진 특수기뿐 아니라 닿는 거리의 다른 특수기로도 파고든다(전에는 돌진이 없으면
    달리기만 했다. 4단계 첫 묶음 진단). 국방부 5분 대기에서 전진을 뺀 사본(돌진 기술이 없다)으로 본다.
    치기·특수기·막기 확률을 0으로 두어 틈 보기만 남긴다.
    """
    monkeypatch.setitem(cpu.LEVELS, "normal", replace(cpu.LEVELS["normal"], attack=0, special=0, block=0))
    no_rush = variants.with_move(defense, replace(defense.moves["special_rush_light"], advance=()))
    assert "rush" not in cpu.roles(no_rush).values()
    game = Match(climate, no_rush, intro=False)
    place(game, 120, 24)                                  # 앉아 보조 강(15 + 몸 반 폭, 전진 없음)은 헛치고 특수기는 닿는 거리
    player = Cpu("normal", SeededDice(0))
    player._rest = 60                                     # 처음엔 기다리고 있다
    whiff = Script([hold(5)] * 20 + [tap(2, "sub_heavy")] + [hold(5)] * 60)
    struck = False
    for _ in range(90):
        step(game, whiff, player)
        move = game.fighters[1].move
        struck = struck or (move is not None and move.name.startswith("special_"))
    assert struck


class LateJumper:
    """wait틱 동안 가만히 있다가 제자리에서 뛰며 내려치는 사람(그동안 컴퓨터가 실제로 모은다)."""

    def __init__(self, wait: int = 50):
        self.wait, self.jumper = wait, JumpAttack()

    def frame(self, match, side):
        if self.wait > 0:
            self.wait -= 1
            return InputFrame()
        return self.jumper.frame(match, side)


def _knocked_down_by_the_rise(game, player, jumper) -> str | None:
    """뛰는 상대가 넘어졌으면 그때 컴퓨터가 낸 솟구치기 동작 이름(다른 것에 넘어졌으면 그 이름)."""
    rising = None
    for _ in range(260):
        step(game, jumper, player)
        move = game.fighters[1].move
        if move is not None and move.name.startswith("special_knee"):
            rising = move.name
        if game.fighters[0].state == "fall":
            return rising or (move.name if move is not None else "?")
    return None


@pytest.mark.parametrize("seed", range(6))
def test_a_charged_computer_knocks_down_a_jumper_hopping_just_out_of_reach(defense, seed):
    """모아 둔 솟구치기 기술이 닿는 곳에 떠 있는 상대는 위협으로 보고 맞받는다(3단계 진단: 제자리에서 뛰는 상대와
    둘 다 손을 못 댄 채 시간 끝까지 갔다)."""
    game = Match(defense, defense, intro=False)
    place(game, 120, 25)
    player = Cpu("hard", SeededDice(seed))
    player._rest = 400                                       # 앉아 모으며 기다리는 중
    assert _knocked_down_by_the_rise(game, player, LateJumper()) in ("special_knee_light", "special_knee_heavy",
                                                                     "special_knee_ex")


@pytest.mark.parametrize("seed", range(6))
def test_a_charged_computer_picks_its_farther_rising_version_for_a_distant_jumper(defense, climate, seed):
    """약 판이 닿지 않는 거리에서 뛰는 상대에게는 더 멀리 솟는 강 판을 낸다(기후부의 점프 강 공격이 닿지 않는 거리에서)."""
    game = Match(climate, defense, intro=False)
    place(game, 120, 30)
    player = Cpu("hard", SeededDice(seed))
    player._rest = 400
    assert _knocked_down_by_the_rise(game, player, LateJumper()) in ("special_knee_heavy", "special_knee_ex")


def test_cpu_forgets_the_last_round_when_a_new_match_begins(climate):
    """3대3에서 컴퓨터 하나가 여러 판을 맡는다: 새 판이면 모은 틱·본 기록·계획을 잊는다(모으지 않은 새 사람이
    모았다고 믿고 ↑ + 단추를 누르지 않게)."""
    old = Match(climate, climate, intro=False)
    player = Cpu("normal", SeededDice(4))
    for _ in range(30):
        player.frame(old, 0)
    player._down, player._plan = 50, [hold(2)] * 5
    fresh = Match(climate, climate, intro=False)
    player.frame(fresh, 0)
    assert player._down <= 1 and len(player._seen) == 1


# ── 4단계: 붙잡기·받아넘기기·포물선 탄을 쓰고, 받는 자세를 피한다 ──

import ministry_fighter_variants as variants  # noqa: E402  (시험용 합성 캐릭터)
from ministry_fighter.fighter import Fighter  # noqa: E402


def test_roles_read_grab_and_counter(climate, defense):
    assert cpu.roles(variants.grabber(defense)) == {"qcf": "grab", "qcb": "strike", "charge_up": "rise"}
    assert cpu.roles(variants.counterer(climate)) == {"qcf": "shot", "qcb": "counter", "charge_up": "rise"}


def _grabs(defense, climate, level: str, seed: int) -> bool:
    """왼쪽 붙잡기 컴퓨터가 20도트 앞에서 앉아 막는 상대를 붙잡기로 잡았는가(기본 잡기 12와 피해로 가른다)."""
    game = Match(variants.grabber(defense), climate, intro=False)
    place(game, 100, 20)
    player, blocker = Cpu(level, SeededDice(seed)), Dummy("block")
    target = game.fighters[1]
    for _ in range(300):
        before = target.health
        step(game, player, blocker)
        if target.state == "held" and before - target.health == variants.GRAB_DAMAGE:
            return True
    return False


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_cpu_grabs_an_opponent_holding_block(defense, climate, level):
    """붙잡기 규칙이 없으면 0번(_special은 grab을 고르지 않는다), 있으면 10번 모두 잡았다."""
    assert sum(_grabs(defense, climate, level, seed) for seed in range(10)) >= 8


class Lucky:
    """늘 0을 내는 주사위: 확률 판단은 모두 '예'이고 고르기는 늘 첫째다(판단 하나만 보려는 시험용)."""

    def randbelow(self, n: int) -> int:
        return 0


def _counters(climate, attacker, frames, level: str) -> bool:
    """쉬고 있는 받아넘기기 컴퓨터 앞에서 왼쪽이 frames를 한 번 낸다. 받아넘겼는가."""
    game = Match(attacker, variants.counterer(climate), intro=False)
    place(game, 100, 22)
    player = Cpu(level, Lucky())
    player._rest = 400                                        # 먼저 치지 않고 기다리게 한다(위협은 그래도 본다)
    striker = Script([InputFrame()] * 40 + list(frames))
    left = game.fighters[0]
    for _ in range(160):
        before = left.health
        step(game, striker, player)
        if left.state == "held" and before - left.health == variants.COUNTER_DAMAGE:
            return True
    return False


AXE_HEAVY = (hold(2), hold(1), tap(4, "main_heavy"))          # 국방부 철통 경계(강): 시동이 길다
QUICK_HEAVY = (tap(5, "main_heavy"),)                         # 기후부 서서 장비 강: 9틱에 닿는다


def test_cpu_counters_a_slow_strike_it_sees_in_time(climate, defense):
    """어려움(4틱 늦게 본다)은 시동이 긴 기술에 받는 창을 맞춘다. 쉬움(30틱)은 이미 늦다. 빠른 기본기는 어려움도
    늦게 보는 만큼 받지 못하고 막는다(설계 4절: 컴퓨터도 사람처럼 늦게 본다)."""
    assert _counters(climate, defense, AXE_HEAVY, "hard")
    assert not _counters(climate, defense, AXE_HEAVY, "easy")
    assert not _counters(climate, climate, QUICK_HEAVY, "hard")


class LastPick:
    """확률 판단은 모두 '예'(100에서 0)이고 고르기는 늘 마지막을 내는 주사위(돌진과 다른 특수기가 함께 닿을 때 보려고)."""

    def randbelow(self, n: int) -> int:
        return 0 if n == 100 else n - 1


def test_a_whiff_is_punished_with_the_rush_when_one_reaches(defense, climate, monkeypatch):
    """돌진 기술이 닿으면 헛친 틈은 돌진으로 친다(시동 18틱인 철통 경계 같은 느린 기술을 섞지 않는다). 최종 검토 뒤
    균형 진단: 돌진·다른 특수기를 주사위로 고르자 국방부가 틈마다 철통 경계를 섞어 아무 단추 대역에게 더 졌다."""
    monkeypatch.setitem(cpu.LEVELS, "normal", replace(cpu.LEVELS["normal"], attack=0, special=0, block=0))
    game = Match(climate, defense, intro=False)
    place(game, 120, 24)
    player = Cpu("normal", LastPick())
    player._rest = 60
    whiff = Script([hold(5)] * 20 + [tap(2, "sub_heavy")] + [hold(5)] * 60)
    started = []
    for _ in range(90):
        step(game, whiff, player)
        move = game.fighters[1].move
        if move is not None and move.name.startswith("special_") and (not started or started[-1] != move.name):
            started.append(move.name)
    assert started and started[0].startswith("special_rush"), started


def test_a_wary_computer_guards_unless_the_opponent_is_in_its_stance(edition, climate):
    """받는 자세를 본 뒤 조심하는 동안: 상대가 받는 자세면(치기가 없다) 다가가 잡고, 아니면 막으며 기다린다.
    최종 검토 M5·C1: 막지 않고 늘 걸어 들어가서, 받는 자세를 섞는 기획처에게 다른 컴퓨터가 거의 다 졌다."""
    budget = edition.characters["budget"]
    game = Match(climate, budget, intro=False)
    place(game, 100, 40)
    me, other = game.fighters
    player = Cpu("normal", Lucky())
    player._wary = 30
    idle = cpu._Seen(other.x, 0, "idle", None, 0, ())
    stance = cpu._Seen(other.x, 0, "attack", budget.moves["special_review_light"], 3, ())
    assert {frame.direction for frame in player._decide(me, other, stance, False)} == {6}
    assert 6 not in {frame.direction for frame in player._decide(me, other, idle, False)}


def _budget_usage(edition, level: str, seeds=range(4)) -> dict:
    """기획처 컴퓨터(level)가 균형을 맞춘 다른 캐릭터(TUNED)의 보통 컴퓨터와 겨룬 판에서 시작한 받는 자세·받음·재정 운용의 수."""
    counts = {"stance": 0, "caught": 0, "leap": 0}
    for other in [identity for identity in TUNED if identity != "budget"]:
        for seed in seeds:
            game = Match(edition.characters["budget"], edition.characters[other], intro=False)
            player, rival, previous = Cpu(level, SeededDice(seed)), Cpu("normal", SeededDice(seed + 500)), None
            while game.phase != "over":
                step(game, player, rival)
                move = game.fighters[0].move
                name = move.name if move is not None else None
                if name is not None and name != previous:
                    if name == "special_review_hit":
                        counts["caught"] += 1
                    elif name.startswith("special_review_"):
                        counts["stance"] += 1
                    elif name.startswith("special_leap_"):
                        counts["leap"] += 1
                previous = name
    return counts


def test_a_normal_budget_computer_counters_and_leaps_in_real_matches(edition):
    """최종 검토 C1: 보통 기획처 컴퓨터는 받아넘기기를 한 번도 쓰지 않았다(보는 늦음 16틱 + 커맨드 5장 + 첫 타격 틱으로는
    제때 받을 기술이 명단에 없다). 최근 친 상대가 손 닿는 거리에 있으면 미리 받는 자세를 낸다. 모으는 돌진인 재정 운용도
    모아서 쓴다(모으기가 솟구치기 캐릭터에만 열려 있었다)."""
    counts = _budget_usage(edition, "normal")
    assert counts["caught"] >= 5 and counts["stance"] > counts["caught"] and counts["leap"] >= 3, counts


class JumpInOnce:
    """wait틱 뒤 앞으로 한 번 뛰어들고, 내려오는 길에 강 공격을 내는 사람."""

    def __init__(self, wait: int = 20):
        self.wait, self.jumped = wait, False

    def frame(self, match, side):
        me = match.fighters[side]
        if self.wait > 0:
            self.wait -= 1
            return InputFrame()
        if not self.jumped:
            self.jumped = me.state == "prejump" or me.state == "air"
            return hold(9)
        if me.state == "air" and me._air_tick > me.stats.air_ticks // 2 and me.move is None:
            return tap(5, "main_heavy")
        return InputFrame()


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_a_budget_computer_counters_a_jump_in(edition, climate, level, monkeypatch):
    """설계 초안: 받아넘기기형 기획예산처는 솟구치기 대신 받아넘기기로 뛰어드는 상대를 받는다(최종 검토 C1: 어느 난이도도
    받지 않았다). 내려오며 치는 때가 받는 창 안에 들게 낸다. 받으려는 확률(맞받아치기 확률의 1/2)은 균형 값이라
    100으로 두고 때 맞추기만 본다(보통은 16틱, 어려움은 4틱 늦게 본다)."""
    monkeypatch.setitem(cpu.LEVELS, level, replace(cpu.LEVELS[level], anti_air=100 * cpu.AIR_COUNTER_SHARE))
    caught = hit = 0                                          # 받음 / 뛰어든 공격에 맞음(머리 위로 넘어가 닿지 않은 판은 뺀다)
    for seed in range(10):
        game = Match(climate, edition.characters["budget"], intro=False)
        place(game, 100, 60)
        player, jumper = Cpu(level, SeededDice(seed)), JumpInOnce()
        budget = game.fighters[1]
        for _ in range(160):
            step(game, jumper, player)
            if budget.move is not None and budget.move.name == "special_review_hit":
                caught += 1
                break
            if budget.state in ("hit_high", "hit_low"):
                hit += 1
                break
    assert caught >= 6 and hit <= 2, (caught, hit)


@pytest.mark.parametrize("state", ["fall", "down", "getup", "held", "hit_high", "hit_low", "block_stand", "block_crouch"])
def test_a_grabber_does_not_reach_for_an_opponent_who_cannot_be_grabbed(edition, defense, state):
    """넘어졌거나 일어서는 중이거나 경직인 상대에게는 붙잡기를 시작하지 않는다(판정이 잡지 않는다). 최종 검토 M1:
    악수를 시작한 순간 상대가 그런 상태였던 것이 보통 351번 중 41번이었고 대부분 헛잡기였다."""
    foreign = edition.characters["foreign"]
    game = Match(foreign, defense, intro=False)
    place(game, 100, 18)
    me, other = game.fighters
    player = Cpu("normal", Lucky())
    kit = player._kit_for(foreign)
    standing = cpu._Seen(other.x, 0, "idle", None, 0, ())
    assert player._grab_input(me, kit, standing, 18) is not None             # 서 있으면 잡는다(주사위는 늘 '예')
    assert player._grab_input(me, kit, replace(standing, state=state), 18) is None


def test_a_planned_counter_catches_the_strike_it_was_planned_for(edition, climate):
    """받아넘기기를 내기로 한 판단과 실제 판정이 맞는다(최종 검토 I2: 창 계산이 한 틱 일러, 첫 타격이 창 바로 앞에
    오는 때도 받는 자세를 내고 맞았다). 기후부 서서 장비 강의 동작 틱마다, 판단이 내기로 하면 실제로 받아야 한다."""
    budget = edition.characters["budget"]
    first = min(hit.active[0] for hit in climate.moves["stand_main_heavy"].hits)
    player = Cpu("hard", Lucky())
    planned = 0
    for now in range(first + 1):                              # 판단하는 틱의 상대 동작 틱
        game = Match(climate, budget, intro=False)
        place(game, 100, 24)
        left, right = game.fighters
        game.step(tap(5, "main_heavy"), InputFrame())          # 왼쪽 동작 0틱
        for _ in range(now):
            game.step(InputFrame(), InputFrame())
        seen = cpu._Seen(left.x, left.y, "attack", left.move, now - player._level.reaction, ())
        plan = player._counter_input(right, seen)
        if plan is None:
            continue
        planned += 1
        for frame in plan:
            game.step(InputFrame(), frame)
        for _ in range(40):
            if left.state == "held" or right.health < right.stats.health:
                break
            game.step(InputFrame(), InputFrame())
        assert (left.state, right.health) == ("held", right.stats.health), now
    assert planned >= 3, planned


class CounterStance:
    """받는 자세를 내고 끝날 때까지 기다리기를 되풀이하는 상대(↓↙← + 약)."""

    def __init__(self):
        self.frames = []

    def frame(self, match, side):
        if not self.frames:
            self.frames = [hold(2), hold(1), tap(4, "main_light")] + [InputFrame()] * 26
        return self.frames.pop(0)


def _struck_into_stance(attacker, climate, seed: int) -> int:
    """1,200틱 동안 어려움 컴퓨터가 받는 자세를 거듭하는 상대에게 받힌 횟수."""
    game = Match(attacker, variants.counterer(climate), intro=False)
    place(game, 100, 30)
    player, stance = Cpu("hard", SeededDice(seed)), CounterStance()
    me, caught = game.fighters[0], 0
    for _ in range(1200):
        was = me.state
        step(game, player, stance)
        caught += me.state == "held" and was != "held"
    return caught


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_cpu_does_not_keep_striking_into_a_counter_stance(edition, climate, who):
    """검토 초점 4: 받는 자세의 상대를 거듭 치다가 연달아 받히지 않는다(알아보기 전에는 씨앗마다 2~6번 받혔다)."""
    caught = [_struck_into_stance(edition.characters[who], climate, seed) for seed in range(6)]
    assert sum(caught) <= 9, caught                           # 알아보기 전 21·32번(처음 마주친 한 번은 피하기 어렵다)


def test_cpu_lobs_only_from_where_the_coin_comes_down(climate):
    """포물선 탄은 동전이 몸 높이로 떨어지는 거리에서만, 그 거리에 맞는 판(약·강)으로 던진다(본 자리가 늦어 4도트 여유)."""
    lobber = variants.lobber(climate)
    ranges = {name: cpu.shot_range(lobber.moves[name]) for name in ("special_breeze_light", "special_breeze_heavy")}
    assert all(0 < near < far for near, far in ranges.values())
    shots = []
    for seed in range(5):
        game = Match(lobber, climate, intro=False)
        place(game, 30, 120)
        player, dummy = Cpu("hard", SeededDice(seed)), Dummy("stand")
        me, other = game.fighters
        for _ in range(900):
            was = me.move.name if me.move is not None else None
            step(game, player, dummy)
            name = me.move.name if me.move is not None else None
            if name != was and name in ranges:
                shots.append((name, abs(other.x - me.x) // SUB))
    assert shots and all(ranges[name][0] - 4 <= gap <= ranges[name][1] + 4 for name, gap in shots), (ranges, shots)


@pytest.mark.parametrize("make, motion, expected", [
    (lambda c, d: variants.grabber(d), "qcf", "special_rush_light"),
    (lambda c, d: variants.counterer(c), "qcb", "special_spin_light"),
])
def test_cpu_inputs_for_grab_and_counter_read_back_as_those_moves(climate, defense, make, motion, expected):
    fighter = Fighter(make(climate, defense), 100 * SUB, 1)
    for frame in cpu.motion_frames(motion, ("main_light",)):
        fighter.step(frame)
    assert fighter.move is not None and fighter.move.name == expected


# ── 4단계 2묶음: 국가보훈부(둘째 받아넘기기형) ──

def test_a_normal_veterans_computer_counters_in_real_matches(edition):
    """2묶음 계획 과제 6: 보통 보훈부 컴퓨터가 다른 캐릭터의 보통 컴퓨터와 겨룬 실제 20판에서 받아넘기기를 한 번 이상
    성공한다(첫 묶음 기획예산처는 한 번도 쓰지 않은 적이 있다, 최종 검토 C1)."""
    others = [identity for identity in TUNED if identity != "veterans"]
    caught = 0
    for index in range(20):
        game = Match(edition.characters["veterans"], edition.characters[others[index % len(others)]], intro=False)
        player, rival, previous = Cpu("normal", SeededDice(index)), Cpu("normal", SeededDice(index + 500)), None
        while game.phase != "over":
            step(game, player, rival)
            move = game.fighters[0].move
            name = move.name if move is not None else None
            if name == "special_courtesy_toss" and name != previous:
                caught += 1
            previous = name
    assert caught >= 1, caught


# ── 4단계 3묶음: 행정안전부(짧게 사는 곧은 탄)·통일부(둘째 잡기형) ──

def test_cpu_fires_a_short_lived_shot_only_where_it_reaches(edition, climate):
    """3묶음 과제 5: 행안부 안내 방송은 짧게 살아 화면 끝까지 가지 않는다. 컴퓨터는 그 탄이 닿는 거리에서만, 그 거리에
    맞는 판(약이 닿으면 약, 아니면 강)으로 쏜다. 화면 폭보다 멀리 가는 곧은 탄(기후부·과기정통부)은 그대로 어디서든이다."""
    interior = edition.characters["interior"]
    ranges = {name: cpu.shot_range(interior.moves[name]) for name in ("special_announce_light", "special_announce_heavy")}
    assert ranges["special_announce_light"][1] < ranges["special_announce_heavy"][1] < match_module.MAX_SPREAD
    for who, name in (("climate", "special_breeze_light"), ("climate", "special_breeze_heavy"),
                      ("science", "special_drone_light"), ("science", "special_drone_heavy")):
        assert cpu.shot_range(edition.characters[who].moves[name]) == (cpu.SHOT_GAP + 1, 10_000), name
    # 질서 있는 대피는 뒤로 물러서며 쏜다. 닿는 거리는 물러선 만큼 짧다(4묶음 계획 과제 1, 3묶음 미룬 사소 1). 아래 실제
    # 대전에서는 보지 않는다: 막기(↙)→물러서기(←)→기본기 단추가 우연히 ↓↙←+단추로 읽혀 거리와 무관하게 나간다(5단계 균형)
    for name in ("special_evacuate_light", "special_evacuate_heavy"):
        move = interior.moves[name]
        far, standing_far = cpu.shot_range(move)[1], cpu.shot_range(replace(move, advance=()))[1]
        assert cpu._advance(move) < 0 and far == standing_far + cpu._advance(move) < match_module.MAX_SPREAD, name
    shots = []
    for seed in range(5):
        game = Match(interior, climate, intro=False)
        place(game, 30, 170)                                       # 멀리서 시작한다
        player, dummy = Cpu("hard", SeededDice(seed)), Dummy("stand")
        me, other = game.fighters
        for _ in range(900):
            was = me.move.name if me.move is not None else None
            in_combo = player._combo is not None      # 콤보 끝 특수기(콤보 설계 14절)는 맞닿아 이어 넣는다: 고른 탄이 아니다
            step(game, player, dummy)
            name = me.move.name if me.move is not None else None
            if name != was and name in ranges and not in_combo:
                shots.append((name, abs(other.x - me.x) // SUB))
    assert shots and all(ranges[name][0] - 4 <= gap <= ranges[name][1] + 4 for name, gap in shots), (ranges, shots)




def test_cpu_guards_a_low_shot_crouching(edition):
    """3묶음 최종 검토 중요 1: 행안부 질서 있는 대피의 낮은 소리 탄(앉아서만 막힘)을 어려움 컴퓨터가 앉아서 막는다. 탄을
    보면 늘 서서 막아(타격만 guard를 봤다) 막기로 정한 판이 거의 다 맞았다(12번 중 0번 막음)."""
    interior, labor = edition.characters["interior"], edition.characters["labor"]
    blocked = 0
    for seed in range(12):
        game = Match(labor, interior, intro=False)
        place(game, 60, 110)
        player, shooter = Cpu("hard", SeededDice(seed)), Script([hold(2), hold(1), tap(4, "main_light")])
        me, seen = game.fighters[0], set()
        for _ in range(140):
            step(game, player, shooter)
            seen.add(me.state)
        chip = interior.moves[interior.commands["qcb"]["light"]].projectile.chip
        blocked += "block_crouch" in seen and me.health >= me.stats.health - chip   # 막으면 깎임만(5단계 ① 과제 5: 깎임 3)
    assert blocked >= 8, blocked


def test_a_normal_unification_computer_grabs_in_real_matches(edition):
    """3묶음 계획 과제 5: 보통 통일부 컴퓨터가 균형을 맞춘 캐릭터(TUNED)의 보통 컴퓨터와 겨룬 실제 20판에서 교류 협력으로
    한 번 이상 잡는다(보훈부 시험과 같은 방식)."""
    others = [identity for identity in TUNED if identity != "unification"]
    grabbed = 0
    for index in range(20):
        game = Match(edition.characters["unification"], edition.characters[others[index % len(others)]], intro=False)
        player, rival, previous = Cpu("normal", SeededDice(index)), Cpu("normal", SeededDice(index + 500)), None
        while game.phase != "over":
            step(game, player, rival)
            move = game.fighters[0].move
            name = move.name if move is not None else None
            if name == "special_hold_toss" and name != previous:
                grabbed += 1
            previous = name
    assert grabbed >= 1, grabbed


def test_two_counter_fighters_do_not_stall():
    """2묶음 검토 초점 5: 받아넘기기형 둘(기획처·보훈부)의 보통 컴퓨터끼리 12판(자리 반씩)에서 서로 받는 자세로 기다리기만
    하지 않는다: 판마다 두 사람이 준 피해의 합이 한 사람 체력 이상이다(컴퓨터는 받는 자세의 상대를 치지 않고 기다리므로 둘 다
    기다리면 피해가 거의 없다). KO 판 수로는 보지 않는다: 보통 컴퓨터끼리는 열 명 전체 판의 80% 남짓이 시간 끝이고(기획처가 낀
    짝은 97%, 몸 다양화 과제 8에서 잼) 이 짝도 판마다 둘이 합쳐 383~530를 깎았다."""
    for index in range(12):
        first, second = ("budget", "veterans") if index % 2 == 0 else ("veterans", "budget")
        match = balance.play_match(Cpu("normal", SeededDice(index)), Cpu("normal", SeededDice(index + 500)),
                                   first, second)
        dealt = sum(fighter.stats.health - fighter.health for fighter in match.fighters)
        assert dealt * 10 >= match.fighters[0].stats.health * 9, (index, dealt)   # 판 45초·체력 240(5단계 ① 과제 4): 0.9배


def test_reaches_within_a_few_dots_count_as_the_same_length(edition):
    """몸 다양화 과제 8: 키 차이로 같은 기본기의 범위가 1~3도트(SAME_REACH) 달라도 같은 길이다. 짧은 손발끼리는 짧은 쪽
    규칙(막으며 기다리다 헛친 틈에 파고듦), 긴 봉끼리는 긴 쪽 규칙이다. 그보다 많이 다르면 짧은 쪽만 짧은 쪽 규칙을 탄다.
    (지금 땅 기본기 범위: 노동부 18·문체부 17·국방부 15, 기후부 29·교육부 28)"""
    from types import SimpleNamespace
    player = Cpu("normal", SeededDice(1))
    fighters = {ident: SimpleNamespace(character=character) for ident, character in edition.characters.items()}
    assert cpu.SAME_REACH == 3
    assert player._outranged(fighters["labor"], fighters["culture"])          # 짧은 손발끼리 1도트 차이
    assert player._outranged(fighters["culture"], fighters["labor"])
    assert player._outranged(fighters["labor"], fighters["defense"])          # 3도트 차이도 같은 길이
    assert not player._outranged(fighters["education"], fighters["climate"])  # 긴 봉끼리 1도트 차이
    assert not player._outranged(fighters["climate"], fighters["education"])
    assert player._outranged(fighters["defense"], fighters["climate"])        # 맨몸 대 긴 봉
    assert not player._outranged(fighters["climate"], fighters["defense"])


class Always:
    """늘 같은 값을 내는 주사위(확률 문턱 하나만 보려는 시험용)."""

    def __init__(self, value: int):
        self.value = value

    def randbelow(self, n: int) -> int:
        return min(self.value, n - 1)


@pytest.mark.parametrize("level, value, grabs", [("easy", 20, False), ("normal", 45, True)])
def test_a_calm_blocker_is_grabbed_more_often_only_from_normal_up(defense, level, value, grabs):
    """최종 검토(몸 다양화): 한동안 치지 않는 상대에게 붙잡기를 치기 확률로 내는 규칙은 보통·어려움에만 건다. 쉬움에도 걸려
    막기만 하는 초보가 쉬움에서 더 자주 잡혔다(10% → 30%). 주사위 20은 쉬움의 special(10)과 attack(30) 사이, 45는 보통의
    special(30)과 attack(60) 사이다."""
    from ministry_fighter.cpu import CALM_TICKS, LEVELS, _Seen
    assert LEVELS["easy"].special < 20 < LEVELS["easy"].attack
    assert LEVELS["normal"].special < 45 < LEVELS["normal"].attack
    grabber = variants.grabber(defense)
    game = Match(grabber, defense, intro=False)
    me = game.fighters[0]
    player = Cpu(level, Always(value))
    player._calm = CALM_TICKS
    seen = _Seen(x=me.x + 20 * SUB, y=0, state="idle", move=None, move_tick=0, shots=())
    plan = player._grab_input(me, player._kit_for(grabber), seen, 20)
    assert (plan is not None) == grabs


# ── 진화 보스(진화 보스 계획 과제 6) ──

def _boss_moves_in_real_matches(edition, boss: str, wanted: str) -> int:
    """보통 boss 컴퓨터가 TUNED 상대의 보통 컴퓨터와 겨룬 20판에서 wanted로 시작하는 동작을 시작한 수."""
    count = 0
    for index in range(20):
        game = Match(edition.bosses[boss], edition.characters[TUNED[index % len(TUNED)]], intro=False)
        player, rival, previous = Cpu("normal", SeededDice(index)), Cpu("normal", SeededDice(index + 500)), None
        while game.phase != "over":
            step(game, player, rival)
            move = game.fighters[0].move
            name = move.name if move is not None else None
            if name is not None and name.startswith(wanted) and name != previous:
                count += 1
            previous = name
    return count


def test_a_normal_last_boss_computer_counters_in_real_matches(edition):
    assert _boss_moves_in_real_matches(edition, "boss_budget", "special_motion_hit") >= 1


def test_a_normal_middle_boss_computer_lobs_coins(edition):
    assert _boss_moves_in_real_matches(edition, "boss_finance", "special_compound") >= 1


# ── 4단계 4묶음: 해양수산부 ──

def test_a_normal_ocean_computer_grabs_in_real_matches(edition):
    """4묶음 계획 과제 4: 보통 해수부 컴퓨터가 균형을 맞춘 캐릭터(TUNED)의 보통 컴퓨터와 겨룬 실제 20판에서 그물 한가득으로
    한 번 이상 잡는다(통일부 시험과 같은 방식)."""
    grabbed = 0
    for index in range(20):
        game = Match(edition.characters["ocean"], edition.characters[TUNED[index % len(TUNED)]], intro=False)
        player, rival, previous = Cpu("normal", SeededDice(index)), Cpu("normal", SeededDice(index + 500)), None
        while game.phase != "over":
            step(game, player, rival)
            move = game.fighters[0].move
            name = move.name if move is not None else None
            if name == "special_net_toss" and name != previous:
                grabbed += 1
            previous = name
    assert grabbed >= 1, grabbed


@pytest.mark.parametrize("kind", ["stand", "jump", "crouch"])
def test_cpu_saves_a_grab_super_for_a_grabbable_opponent(edition, kind):
    """검토 초점 2(4묶음): 기력이 가득한 보통 해수부 컴퓨터는 붙잡기 필살기를 잡을 수 있을 때만 쓴다. 필살기를 낸 틱에 상대가
    땅에 서 있고(뛰거나 넘어지거나 경직이 아니다) 잡는 상자가 닿는 거리다. 서 있는 상대에게는 한 번 이상 쓴다."""
    ocean = edition.characters["ocean"]
    reach = max(hit.box[2] for hit in ocean.moves["super"].hits) + cpu.HALF_BODY
    starts = []
    for seed in range(4):
        game = Match(ocean, edition.characters["climate"], intro=False)
        place(game, 40, 90)
        player, dummy = Cpu("normal", SeededDice(seed)), Dummy(kind)
        me, other = game.fighters
        for _ in range(600):
            if me.move is None or me.move.name != "super":
                me.meter = 100
            was = me.move.name if me.move is not None else None
            seen = (abs(other.x - me.x) // SUB, other.y, other.state)
            step(game, player, dummy)
            if me.move is not None and me.move.name == "super" and was != "super":
                starts.append(seen)
    for gap, height, state in starts:
        assert gap <= reach + 2 and height == 0 and state not in ("air", "prejump", "fall", "down", "getup",
                                                                   "hit_high", "hit_low", "block_stand",
                                                                   "block_crouch"), starts
    if kind == "stand":
        assert starts, "서 있는 상대에게 붙잡기 필살기를 쓰지 않았다"


# ── 5묶음 과제 2: 타마다 높이가 다른 동작(농식품부 제철 수확)을 막는다 ──

def _harvest_hits_taken(edition, level: str, seed: int, button: str) -> int:
    """컴퓨터(왼쪽, 기후부)가 벽 앞에서 농식품부 제철 수확 한 번을 받는다. 맞은 타 수(막지 못한 타)."""
    game = Match(edition.characters["climate"], edition.characters["agriculture"], intro=False)
    place(game, 60, 20)
    player, farmer = Cpu(level, SeededDice(seed)), Script([hold(2), hold(3), tap(6, button)])
    taken, was_hit = 0, False
    for _ in range(90):
        step(game, player, farmer)
        hit_now = game.fighters[0].state in ("hit_high", "hit_low")
        taken += hit_now and not was_hit
        was_hit = hit_now
    return taken


def test_cpu_guards_each_hit_at_its_own_height(edition, monkeypatch):
    """검토 초점 3: 보는 즉시 늘 막는 컴퓨터는 제철 수확의 첫 타(낮게)를 앉아서, 둘째 타(높게)를 서서 막는다. 예전 규칙('타 하나라도
    높으면 서서')이면 첫 타를 서서 막으려다 맞는다. 보통(보는 늦음 16틱)·어려움(4틱)은 5틱에 켜지는 첫 타를 보기 전에 맞으므로
    늦게 본 틱의 판단은 아래 시험이 따로 본다."""
    monkeypatch.setitem(cpu.LEVELS, "hard", replace(cpu.LEVELS["hard"], block=100, reaction=0))
    taken = [_harvest_hits_taken(edition, "hard", seed, button) for seed in range(5) for button in ("main_light",
                                                                                                    "main_heavy")]
    assert taken == [0] * 10, taken


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_cpu_reads_the_next_hit_height_from_its_late_view(edition, level):
    """검토 초점 3: 컴퓨터는 보는 늦음만큼 늦게 본 틱에 늦음을 더해 지금 틱을 어림하고, 그때 아직 끝나지 않은 첫 타의 높이로
    막는다(받아넘기기 어림과 같다). 첫 타가 끝났다고 어림하면 둘째 타(높게)에 대비해 선다."""
    harvest = edition.characters["agriculture"].moves["special_harvest_light"]
    low, high = harvest.hits
    assert (low.guard, high.guard) == ("low", "high")
    reaction = cpu.LEVELS[level].reaction
    game = Match(edition.characters["climate"], edition.characters["agriculture"], intro=False)
    place(game, 60, 20)
    me, other = game.fighters

    def threat(seen_tick: int) -> int:
        seen = cpu._Seen(other.x, 0, "attack", harvest, seen_tick, ())
        return Cpu(level, SeededDice(0))._threat_of(me, other, seen)
    expected = {tick: 4 if tick + reaction > low.active[1] else 1 for tick in range(low.active[0], low.active[1] + 1)}
    assert {tick: threat(tick) for tick in expected} == expected
    assert 4 in expected.values()


def test_no_earlier_move_mixes_a_high_hit(edition):
    """농식품부 밖에는 서서 막을 타(high)와 다른 높이의 타가 섞인 동작이 없다. 그래서 다음 타의 높이를 보는 막기 규칙은 다른
    캐릭터의 막기를 바꾸지 않는다(교육부·산업부는 낮은 타와 어느 쪽으로나 막히는 타를 섞는다: 둘 다 앉아 막는다)."""
    mixed = [(ident, name) for ident, character in edition.fighters.items() if ident != "agriculture"
             for name, move in character.moves.items()
             if "high" in {hit.guard for hit in move.hits} and len({hit.guard for hit in move.hits}) > 1]
    assert mixed == []


# ── 5묶음 과제 3: 법무부 받아넘기기 필살기 ──

def _counter_supers_chosen(edition, level: str, opponent, seed: int) -> list:
    """기력을 늘 가득 채운 법무부 컴퓨터가 opponent와 600틱 동안 받아넘기기 필살기를 고른 때마다 (그때 본 상대 상태, 동작).
    컴퓨터가 고른 것만 센다(땅의 타격 읽기 _counter_input, 뛰어든 상대 받기 _air_counter_input)."""
    justice = edition.characters["justice"]
    game = Match(justice, edition.characters["climate"], intro=False)
    place(game, 40, 50)
    player = Cpu(level, SeededDice(seed))
    size = len(cpu.motion_frames("super", ("main_heavy",)))
    chosen = []
    ground, air = player._counter_input, player._air_counter_input

    def on_ground(me, seen):
        frames = ground(me, seen)
        if isinstance(frames, list) and len(frames) == size:
            chosen.append((seen.state, seen.move))
        return frames

    def in_air(me, other):
        frames = air(me, other)
        if isinstance(frames, list) and len(frames) == size:
            chosen.append(("air", other.move))
        return frames
    player._counter_input, player._air_counter_input = on_ground, in_air
    me = game.fighters[0]
    for _ in range(600):
        if me.move is None or me.move.name not in ("super", "super_toss"):
            me.meter = 100
        step(game, player, opponent)
    return chosen


@pytest.mark.parametrize("kind", ["stand", "crouch", "attack", "jump_in"])
def test_cpu_saves_a_counter_super_for_an_incoming_strike(edition, kind):
    """검토 초점 1: 기력이 가득한 보통 법무부 컴퓨터는 받아넘기기 필살기를 상대가 치는 것을 봤을 때만 고른다: 땅에서 휘두르는
    타격(잡기·탄이 아닌 치기)을 받는 창에 맞출 수 있을 때와 뛰어든 상대가 내려올 때(다른 받아넘기기형과 같은 길). 가만히 서거나
    앉아만 있는 상대에게는 고르지 않고, 뛰어들며 치는 상대에게는 한 번 이상 고른다. 쉬움은 고르지 않는다.
    빠른 기본기는 보는 늦음(16틱)과 필살기 입력 6장 때문에 창에 맞출 수 없다. 컴퓨터가 고른 것만 센다: 앉았다 달려 다시 ↓↘→를
    넣으면 입력 기록이 우연히 필살기 모양으로 읽히는 일은 모든 캐릭터에 있다(5단계 균형 목록, 4묶음 '우연한 ↓↙← 커맨드')."""
    def opponent(seed):
        return JumpIn(seed * 7) if kind == "jump_in" else Dummy(kind)
    for level in ("normal", "easy"):
        chosen = [entry for seed in range(6) for entry in _counter_supers_chosen(edition, level, opponent(seed), seed)]
        for state, move in chosen:
            assert state == "air" or (state == "attack" and move is not None and move.hits and not move.throw), chosen
        if level == "easy" or kind in ("stand", "crouch"):
            assert not chosen, (level, kind, chosen)
        elif kind == "jump_in":
            assert chosen, "뛰어들며 치는 상대에게 받아넘기기 필살기를 고르지 않았다"
    assert not Cpu._super_now(None, cpu._kit(edition.characters["justice"]), None, 0)   # 거리로 고르는 필살기 길로는 안 나간다


def test_a_normal_justice_computer_counters_in_real_matches(edition):
    """5묶음 계획 과제 3: 보통 법무부 컴퓨터가 균형을 맞춘 캐릭터(TUNED)의 보통 컴퓨터와 겨룬 실제 20판에서 공정한 저울질로
    한 번 이상 받는다(통일부·해수부 시험과 같은 방식)."""
    caught = 0
    for index in range(20):
        game = Match(edition.characters["justice"], edition.characters[TUNED[index % len(TUNED)]], intro=False)
        player, rival, previous = Cpu("normal", SeededDice(index)), Cpu("normal", SeededDice(index + 500)), None
        while game.phase != "over":
            step(game, player, rival)
            move = game.fighters[0].move
            name = move.name if move is not None else None
            if name == "special_scales_toss" and name != previous:
                caught += 1
            previous = name
    assert caught >= 1, caught


@pytest.mark.parametrize("kind", ["stand", "crouch"])
def test_a_full_meter_justice_computer_keeps_its_counter_super(edition, kind):
    """5묶음 최종 검토 I2: 기력이 가득한 보통 법무부 컴퓨터가 앉았다 달려 다시 ↓↘→를 넣어도 입력 기록이 우연히 필살기로
    읽혀 받아넘기기 필살기가 나가지 않는다(치지 않는 상대에게 실제로 나간 필살기 0번). 예전에는 5,400틱 동안 6번 헛쳤다.
    고르지 않은 커맨드가 필살기로 읽힐 때만 단추를 뗀다: 공정한 저울질·증거 제출 같은 특수기는 그대로 나간다."""
    justice = edition.characters["justice"]
    starts, specials = 0, 0
    for seed in range(6):
        game = Match(justice, edition.characters["climate"], intro=False)
        place(game, 40, 50)
        player, dummy = Cpu("normal", SeededDice(seed)), Dummy(kind)
        me = game.fighters[0]
        for _ in range(900):
            if me.move is None or me.move.name not in ("super", "super_toss"):
                me.meter = 100
            was = me.move.name if me.move is not None else None
            step(game, player, dummy)
            name = me.move.name if me.move is not None else None
            if name != was and name == "super":
                starts += 1
            if name != was and name is not None and name.startswith("special_"):
                specials += 1
    assert starts == 0, starts
    assert specials > 0                                  # 특수기는 여전히 쓴다


def test_the_stray_command_guard_keeps_chosen_commands_and_drops_others(edition):
    """5단계 ① 과제 3(5묶음 최종 검토 I2를 모든 캐릭터로): 컴퓨터가 고른 커맨드 입력(_mark로 표시한 마지막 누름)은 그대로
    나가고, 고르지 않은 누름이 앞선 입력과 이어져 커맨드로 읽히면 단추를 뗀다(기후부도 이제 뗀다)."""
    justice, climate = edition.characters["justice"], edition.characters["climate"]
    game = Match(justice, climate, intro=False)
    place(game, 40, 30)
    me = game.fighters[0]
    me.meter = 100
    player = Cpu("normal", SeededDice(0))
    for frame in player._mark("super", cpu.motion_frames("super", ("main_heavy",))):
        assert player._no_stray_command(me, frame) == frame
        game.step(frame, InputFrame())
    assert me.move is not None and me.move.name == "super"
    other = Match(climate, justice, intro=False)
    place(other, 40, 30)
    mine = other.fighters[0]
    mine.meter = 100
    stray = [hold(2)] * 6 + [hold(6)] * 3 + [hold(2)] * 4 + [hold(3), tap(6, "main_light")]
    keeper = Cpu("normal", SeededDice(0))
    kept = []
    for frame in stray:
        kept.append(keeper._no_stray_command(mine, frame))
        other.step(kept[-1], InputFrame())
    assert kept[:-1] == stray[:-1] and kept[-1] == InputFrame(6)       # 마지막 누름만 뗀다
    assert mine.move is None or mine.move.name != "super"


ROSTER_AND_BOSSES = tuple(content.load_edition(DATA).fighters)          # 명단 스무 명과 보스 둘


@pytest.mark.parametrize("who", ROSTER_AND_BOSSES)
def test_a_computer_starts_only_the_command_moves_it_chose(edition, who):
    """5단계 ① 과제 3: 보통 컴퓨터가 기력 가득(매 틱 채움)으로 보통 컴퓨터와 1,800틱 × 씨앗 2개를 겨루는 동안 시작한
    특수기·필살기·강화판은 모두 컴퓨터가 고른 커맨드다: 고른 마지막 누름(_mark)을 낸 틱부터 단추를 기억하는 틱(BUTTON_BUFFER)
    안에 나온 같은 모양. 막기(↙)→물러서기(←)→단추가 ↓↙←로, 앉았다 달려 ↓↘→가 필살기로 읽혀 고르지 않은 기술이 나가던
    것(작업 기록 '20명 뒤 균형')."""
    from ministry_fighter.inputs import BUTTON_BUFFER
    character = edition.fighters[who]
    motion_of = {name: motion for motion, versions in character.commands.items() for name in versions.values()}
    stray = []
    for seed in range(2):
        game = Match(character, edition.characters["climate"], intro=False)
        player, rival = Cpu("normal", SeededDice(seed)), Cpu("normal", SeededDice(seed + 50))
        me, chosen = game.fighters[0], (None, -99)
        for tick in range(1800):
            for fighter in game.fighters:                     # 판이 끝나지 않게
                fighter.health = fighter.stats.health
            if me.move is None or me.move.name not in motion_of:
                me.meter = 100
            was = me.move
            frame = player.frame(game, 0)
            marked = getattr(player, "_command_press", None)
            if marked is not None and frame is marked[0]:
                chosen = (marked[1], tick)
            game.step(frame, rival.frame(game, 1))
            if me.move is not was and me.move is not None and me.move.name in motion_of:
                picked = chosen[0] if tick - chosen[1] <= BUTTON_BUFFER else None
                if picked != motion_of[me.move.name]:
                    stray.append((seed, tick, me.move.name, picked))
    assert not stray, stray[:5]


def test_chosen_cancels_still_come_out(edition, monkeypatch):
    """5단계 ① 과제 3: 우연한 커맨드를 막아도 기본기가 닿은 뒤 고른 특수기로 잇는 수는 막지 않을 때(같은 자료, 규칙만 끔)의
    80% 이상이다(기후부·국방부 어려움 씨앗 0~9 합). 고정 숫자로 견주면 자료의 피해만 바뀌어도 기력이 달리 쌓여 판의 흐름이
    갈렸다(과제 5)."""
    guarded = {who: sum(_cancels(edition, who, "hard", seed) for seed in range(10)) for who in ("climate", "defense")}
    monkeypatch.setattr(Cpu, "_no_stray_command", lambda self, me, frame, own_shot=False: frame)
    plain = {who: sum(_cancels(edition, who, "hard", seed) for seed in range(10)) for who in ("climate", "defense")}
    for who in plain:
        assert plain[who] >= 3 and guarded[who] * 10 >= plain[who] * 8, (who, guarded, plain)


def test_calm_does_not_count_while_the_other_is_down_held_or_getting_up(edition):
    """몸 다양화 사소 4: 상대가 넘어짐·잡힘·일어서기인 틱에는 Cpu._calm(위협이 보이지 않은 틱)이 늘지 않는다(늘 막는 상대를
    일어선 뒤 40틱 안에 25→73번 잡던 것)."""
    for state in ("down", "held", "getup", "fall"):
        game = Match(edition.characters["unification"], edition.characters["climate"], intro=False)
        place(game, 40, 60)
        player = Cpu("normal", SeededDice(0))
        for _ in range(120):
            game.fighters[1].state = state
            player.frame(game, 0)
        assert player._calm == 0, (state, player._calm)


def test_grab_reach_counts_the_grab_advance(edition):
    """3묶음 사소 2: 붙잡기 손이 닿는 거리는 판정 앞끝 + 전진 + 몸 반 폭이다. 통일부 보통 컴퓨터는 약은 닿지 않고 강이
    전진까지 더해 닿는 거리에서 강 붙잡기를 고른다."""
    unification = edition.characters["unification"]
    motion = next(name for name, role in cpu.roles(unification).items() if role == "grab")
    light, heavy = (unification.moves[unification.commands[motion][version]] for version in ("light", "heavy"))

    def reach(move, advance=True):
        return max(hit.box[2] for hit in move.hits) + (cpu._advance(move) if advance else 0) + cpu.HALF_BODY

    far = max(reach(light), reach(heavy, advance=False)) + 1
    assert far <= reach(heavy)                                         # 강만 전진으로 닿는 거리가 있다
    game = Match(unification, edition.characters["climate"], intro=False)
    player = Cpu("normal", Lucky())
    me = game.fighters[0]
    seen = cpu._Seen(me.x + far * SUB, 0, "idle", None, 0, ())
    plan = player._grab_input(me, player._kit_for(unification), seen, far)
    assert plan is not None and plan[-1].pressed == frozenset({"main_heavy"}), plan


def test_a_full_meter_counter_super_waits_for_an_approaching_jump(edition):
    """5묶음 사소 ③: 기력 가득한 법무부 보통 컴퓨터는 거리 70에서 제자리 점프만 되풀이하는 상대에게 900틱 × 씨앗 4개 동안
    법 앞에 평등을 쓰지 않는다(빈 점프로 기력을 털 수 있었다). 뛰어드는 상대를 받는 시험은 그대로 통과한다."""
    justice = edition.characters["justice"]
    starts = 0
    for seed in range(4):
        game = Match(justice, edition.characters["climate"], intro=False)
        place(game, 40, 70)
        player, jumper = Cpu("normal", SeededDice(seed)), Dummy("jump")
        me = game.fighters[0]
        for _ in range(900):
            if me.move is None or me.move.name not in ("super", "super_toss"):
                me.meter = 100
            was = me.move.name if me.move is not None else None
            step(game, player, jumper)
            name = me.move.name if me.move is not None else None
            starts += name != was and name == "super"
    assert starts == 0, starts


# ── 올려치기(콤보 설계 4.6절): 컴퓨터는 고르지 않는다 ──

def test_roles_leave_the_launcher_out(climate, defense):
    assert content.LAUNCH in climate.commands and content.LAUNCH in defense.commands
    assert content.LAUNCH not in cpu.roles(climate) and content.LAUNCH not in cpu.roles(defense)


@pytest.mark.parametrize("level", ["easy", "normal"])         # 어려움은 공중 콤보로 올려치기를 쓴다(콤보 설계 14절)
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_cpu_never_launches(climate, defense, level, seed):
    game = Match(climate, defense, intro=False)
    players = (Cpu(level, SeededDice(seed)), Cpu(level, SeededDice(seed + 100)))
    for _ in range(match_module.ROUND_TICKS + 200):
        step(game, *players)
        for fighter in game.fighters:
            assert fighter.state != "launched"
            assert fighter.move is None or fighter.move.name != content.LAUNCH
        if game.phase == "over":
            break
    assert game.phase == "over"


def test_cpu_does_not_try_to_grab_a_launched_rival():
    assert Cpu._grabbable(cpu._Seen(0, 0, "idle", None, 0, ()))
    assert not Cpu._grabbable(cpu._Seen(0, 0, "launched", None, 0, ()))     # 막 맞아 아직 땅 높이인 틱도 잡지 못한다


# ── 모으기 없애기(콤보 설계 11절): 사람은 →↓→ 묶음으로, 컴퓨터는 앉아 기다린 뒤 '바로 기술' 한 장으로 낸다 ──

def test_rise_frames_are_one_shortcut_press():
    """컴퓨터의 솟구치는 기술 입력은 휴대폰 [기술] 단추와 같은 한 장이다(세 장짜리 →, ↓, → 는 막기를 풀어야 해 대공이
    무너졌다). 앉아 기다리는 습관(RISE_WAIT)은 그대로다."""
    (frame,) = cpu.rise_frames(("main_light",))
    assert (frame.pressed, frame.shortcut) == (frozenset({"main_light"}), "charge_up")
    waited = cpu.motion_frames("charge_up", ("main_light",))
    assert [item.direction for item in waited[:-1]] == [2] * (cpu.RISE_WAIT + 2) and waited[-1] == frame
    assert cpu.RISE_WAIT == 40


@pytest.mark.parametrize("who", ["climate", "defense", "finance", "budget"])
@pytest.mark.parametrize("version, buttons", [("light", ("main_light",)), ("heavy", ("main_heavy",))])
def test_cpu_rising_input_comes_out_after_waiting_crouched(edition, who, version, buttons):
    """앉아(↙) 기다린 컴퓨터의 누름이 실제 판정에서 솟구치는 기술 약·강 판으로 나간다. 올려치기가 있는 캐릭터의 강 판도
    그대로다(컴퓨터의 세기를 바꾸지 않는다)."""
    character = edition.characters[who]
    game = Match(character, edition.characters["climate"], intro=False)
    place(game, 60, 120)
    me = game.fighters[0]
    for _ in range(cpu.RISE_WAIT + 2):
        game.step(hold(1), InputFrame())
    for frame in cpu.rise_frames(buttons):
        game.step(frame, InputFrame())
    assert (me.state, me.move.name if me.move else None) == ("attack", character.commands["charge_up"][version])


def test_cpu_never_makes_the_forward_down_forward_shape(climate):
    """컴퓨터는 → 를 짧게 쥔 직후의 ↓ 를 ↙ 로 낸다: 평소 입력이 →↓→ 묶음으로 읽혀 단추가 버려지지 않게(실측 2026-11-21).
    길게 걸은 뒤나 한참 쉰 뒤의 ↓ 는 그대로다."""
    game = Match(climate, climate, intro=False)

    def fed(*directions):
        player = Cpu("normal", SeededDice(1))
        out = []
        for direction in directions:
            player._plan, player._rest, player._guard = [hold(direction)], 0, None
            out.append(player.frame(game, 0).direction)
        return out

    assert fed(6, 6, 6, 2, 2, 6) == [6, 6, 6, 1, 2, 6]                    # 짧게 앞으로 → 앉기: 첫 ↓ 만 ↙
    assert fed(6, 6, 5, 5, 2) == [6, 6, 5, 5, 1]                          # 사이의 짧은 중립도 같다
    assert fed(*[6] * (cpu.LAUNCH_TAP + 1), 2)[-1] == 2                   # 길게 걸은 뒤는 그대로
    assert fed(6, *[5] * (cpu.LAUNCH_GAP + 1), 2)[-1] == 2                # 한참 쉰 뒤도 그대로
    assert fed(4, 4, 2) == [4, 4, 2]


def test_cpu_quarter_circle_after_a_short_walk_is_still_its_special(edition):
    """짧게 다가간 뒤의 ↓↘→ 가 →↓→ 묶음으로 읽히지 않고 고른 기술(국방부 5분 대기)로 나간다."""
    defense = edition.characters["defense"]
    game = Match(defense, edition.characters["climate"], intro=False)
    place(game, 60, 120)
    player = Cpu("normal", SeededDice(2))
    me = game.fighters[0]
    frames = [hold(6)] * 4 + player._mark("qcf", cpu.motion_frames("qcf", ("main_light",)))
    for frame in frames:
        player._plan, player._rest, player._guard = [frame], 0, None
        game.step(player.frame(game, 0), InputFrame())
    assert me.move is not None and me.move.name == defense.commands["qcf"]["light"]


def test_cpu_has_no_rising_special_before_it_has_waited_crouched(climate):
    """컴퓨터는 앉아 RISE_WAIT 틱 기다린 뒤에만 솟구치는 기술을 쓴다(옛 모으기의 습관, 콤보 설계 11.4절). 이제는 엔진이
    막아 주지 않으므로(바로 기술 한 장은 언제든 나간다) 컴퓨터 쪽 규칙을 직접 고정한다."""
    game = Match(climate, climate, intro=False)
    player = Cpu("hard", SeededDice(1))
    me = game.fighters[0]
    assert "charge_up" in cpu.roles(climate)
    for waited in (0, 1, cpu.RISE_WAIT - 1):
        player._down = waited
        assert player._rise(me) is None and not player._charged()
        assert player._special(me, player._kit_for(climate), 20, False, roles_wanted=("rise",)) is None
    player._down = cpu.RISE_WAIT
    assert player._rise(me) == "charge_up" and player._charged()


# ── 컴퓨터 콤보(콤보 설계 14절, 셋째 묶음): 맞으면 잇고 막히면 멈춘다 ──

from ministry_fighter import cpu_combo, view_math  # noqa: E402
from tools import dev_ministry_fighter_combo as combo  # noqa: E402

WHO = list(combo.WHO)                   # 명단 20명 + 진화 보스 둘
FULL_ROUTES_VS_OTHERS = 44              # 다른 몸(기후부·국방부) 44짝 가운데 끝까지 간 짝(2026-11-21 실측 44/44)


def _combo_level(monkeypatch, name: str, **changes) -> None:
    """콤보를 곧바로 보는 난이도: 늦음 0, 늘 치고 특수기·잡기는 고르지 않으며, 한 번 정한 뒤 오래 쉰다(콤보 하나만 본다)."""
    fields = dict(reaction=0, attack=100, special=0, rest=(600, 600))
    fields.update(changes)
    monkeypatch.setitem(cpu.LEVELS, name, replace(cpu.LEVELS[name], **fields))
    monkeypatch.setattr(cpu, "THROW_CHANCE", 0)


def _touching(character, side: int = 0, meter: tuple = (0, 0)) -> Match:
    """같은 캐릭터 둘이 맞닿아 선 판(도구 combo.start와 같은 자리). side=1이면 컴퓨터가 오른쪽에서 왼쪽을 친다."""
    game = Match(character, character, intro=False, meter=meter)
    attacker, defender = (150, 150 + combo.GAP) if side == 0 else (150 + combo.GAP, 150)
    game.fighters[side].x, game.fighters[1 - side].x = attacker * SUB, defender * SUB
    return game


def _run_until_settled(game: Match, players, side: int = 0, ticks: int = 260) -> tuple:
    """ticks틱 돌려 (컴퓨터 자리의 가장 큰 콤보 수, 맞은 쪽이 잃은 체력)."""
    peak = 0
    for _ in range(ticks):
        step(game, *players)
        mark = game.combo_marks[side]
        peak = max(peak, mark[0] if mark else 0)
        if game.phase == "over":
            break
    defender = game.fighters[1 - side]
    return peak, defender.stats.health - defender.health


def test_easy_cpu_never_combos_on_purpose():
    assert cpu.LEVELS["easy"].chain == cpu.LEVELS["easy"].route == 0 and cpu.LEVELS["normal"].route == 0
    assert cpu.boosted(cpu.LEVELS["easy"]).chain == cpu.boosted(cpu.LEVELS["easy"]).route == 0
    assert cpu.boosted(cpu.LEVELS["normal"]).route == 0
    assert cpu.boosted(cpu.LEVELS["normal"]).chain == cpu.LEVELS["normal"].chain + cpu.BOOST


@pytest.mark.parametrize("who", WHO)
def test_normal_cpu_chains_light_heavy_ender(edition, who, monkeypatch):
    """보통: 맞힌 약 → 강 → 끝 특수기가 도구로 같은 입력을 넣은 것과 같은 콤보 수·피해로 들어간다."""
    _combo_level(monkeypatch, "normal", chain=100)
    character = edition.fighters[who]
    expected = combo.play(character, cpu_combo.chain(who), cpu_combo.CHAIN_DELAYS, tail=90)
    players = (Cpu("normal", SeededDice(0)), Dummy("stand"))
    assert _run_until_settled(_touching(character), players) == (expected.hits, expected.damage)


@pytest.mark.parametrize("who", ["climate", "defense"])
def test_normal_cpu_chain_mirror_is_the_same(edition, who, monkeypatch):
    _combo_level(monkeypatch, "normal", chain=100)
    character = edition.fighters[who]
    left = _run_until_settled(_touching(character), (Cpu("normal", SeededDice(0)), Dummy("stand")))
    right = _run_until_settled(_touching(character, side=1), (Dummy("stand"), Cpu("normal", SeededDice(0))), side=1)
    assert left == right and left[0] >= 3


def test_blocked_first_light_does_not_chain(edition, monkeypatch):
    """막힌 약 뒤로는 강·특수기를 누르지 않는다(맞았는지 보고 잇는다)."""
    _combo_level(monkeypatch, "normal", chain=100)
    character = edition.characters["climate"]
    game, players = _touching(character), (Cpu("normal", SeededDice(0)), Dummy("block"))
    moves = set()
    for _ in range(200):
        step(game, *players)
        if game.fighters[0].move is not None:
            moves.add(game.fighters[0].move.name)
    assert "stand_main_light" in moves and moves == {"stand_main_light"}
    assert players[0]._combo is None


def test_combo_is_dropped_when_the_cpu_gets_hit(edition, monkeypatch):
    """첫 약이 상대 약과 맞바뀌면(서로 맞음) 콤보를 버린다: 일어선 뒤 남은 단계를 누르지 않는다."""
    _combo_level(monkeypatch, "normal", chain=100)
    character = edition.characters["climate"]
    game = _touching(character)
    players = (Cpu("normal", SeededDice(0)), Script([tap(5, "main_light")]))
    moves, hit = set(), False
    for _ in range(120):
        step(game, *players)
        hit = hit or game.fighters[0].state == "hit_high"
        if game.fighters[0].move is not None:
            moves.add(game.fighters[0].move.name)
    assert hit and moves == {"stand_main_light"} and players[0]._combo is None


def test_combo_state_does_not_leak_into_the_next_match(edition, monkeypatch):
    """콤보 도중 판이 끝나면(KO) 다음 판의 첫 틱은 평소 판단이다."""
    _combo_level(monkeypatch, "normal", chain=100)
    character = edition.characters["climate"]
    game, computer = _touching(character), Cpu("normal", SeededDice(0))
    players = (computer, Dummy("stand"))
    for _ in range(40):
        step(game, *players)
        if computer._combo is not None and game.combos[0] >= 1:
            break
    assert computer._combo is not None
    game.fighters[1].health = 1
    for _ in range(60):
        step(game, *players)
        if game.phase == "over":
            break
    assert game.phase == "over"
    computer.frame(game, 0)
    assert computer._combo is None
    computer.frame(_touching(character), 0)
    assert computer._combo is None or computer._combo.index == 0


# 어려움: 보기 콤보(올려치기 공중 콤보) 순서

def _route_moves(character, who: str) -> set:
    """보기 콤보 단계에서 나가야 하는 동작 이름들."""
    names = set()
    for step_ in cpu_combo.route(who):
        if step_[0] == "normal":
            names.add(step_[1])
        elif step_ == cpu_combo.LAUNCH_STEP:
            names.add(content.LAUNCH)
        else:
            names.add(character.commands[step_[1]]["heavy"])
    return names


@pytest.mark.parametrize("who", WHO)
def test_hard_cpu_lands_the_whole_route(edition, who, monkeypatch):
    """어려움: 맞닿은 같은 캐릭터에게 보기 콤보가 도구로 같은 입력을 넣은 것과 같은 콤보 수·피해로 끝까지 들어간다."""
    _combo_level(monkeypatch, "hard", route=100, combo=False)
    character = edition.fighters[who]
    expected = combo.play(character, cpu_combo.route(who), cpu_combo.ROUTE_DELAYS[who], tail=90)
    assert expected.landed == len(cpu_combo.route(who))
    players = (Cpu("hard", SeededDice(0)), Dummy("stand"))
    assert _run_until_settled(_touching(character), players) == (expected.hits, expected.damage)


@pytest.mark.parametrize("who", ["climate", "defense", "welfare"])
def test_hard_route_mirror_is_the_same(edition, who, monkeypatch):
    _combo_level(monkeypatch, "hard", route=100, combo=False)
    character = edition.fighters[who]
    left = _run_until_settled(_touching(character), (Cpu("hard", SeededDice(0)), Dummy("stand")))
    right = _run_until_settled(_touching(character, side=1), (Dummy("stand"), Cpu("hard", SeededDice(0))), side=1)
    assert left == right and left[0] >= 6


@pytest.mark.parametrize("who", ["climate", "defense", "foreign"])
def test_hard_route_with_full_meter_is_the_same_route(edition, who, monkeypatch):
    """기력 가득에서도 올려치기 →↓→ 뒤의 끝 특수기가 초필살기로 읽히지 않고 같은 콤보로 끝난다(설계 12.3)."""
    _combo_level(monkeypatch, "hard", route=100, combo=False, meter="none")
    character = edition.fighters[who]
    empty = _run_until_settled(_touching(character), (Cpu("hard", SeededDice(0)), Dummy("stand")))
    game, players = _touching(character, meter=(100, 0)), (Cpu("hard", SeededDice(0)), Dummy("stand"))
    supers = set(character.commands["super"].values())
    moves, peak = set(), 0
    for _ in range(260):
        step(game, *players)
        if game.fighters[0].move is not None:
            moves.add(game.fighters[0].move.name)
        mark = game.combo_marks[0]
        peak = max(peak, mark[0] if mark else 0)
    defender = game.fighters[1]
    assert not moves & supers and (peak, defender.stats.health - defender.health) == empty


@pytest.mark.parametrize("who", ["climate", "defense", "welfare"])
def test_hard_route_stops_cleanly_at_the_wall(edition, who, monkeypatch):
    """구석에서 시작해도(되밀림이 달라 끊길 수 있다) 콤보 상태에 갇히지 않고 곧 다시 친다."""
    _combo_level(monkeypatch, "hard", route=100, combo=False, rest=(20, 20))
    character = edition.fighters[who]
    game = Match(character, character, intro=False)
    wall = view_math.STAGE_W - match_module.WALL
    game.fighters[0].x, game.fighters[1].x = (wall - combo.GAP) * SUB, wall * SUB
    computer = Cpu("hard", SeededDice(0))
    players, ended = (computer, Dummy("stand")), None
    for tick in range(400):
        step(game, *players)
        if ended is None and tick > 5 and computer._combo is None:
            ended = tick
        if ended is not None and tick > ended + 1 and game.fighters[0].move is not None:
            break
    else:
        pytest.fail(f"콤보가 끝나지 않았거나 끝난 뒤 다시 치지 않았다: {ended}")
    assert ended < 300


def test_hard_route_against_other_bodies_never_strays(edition, monkeypatch):
    """키·몸이 다른 상대(기후부 장비형·국방부 맨몸형): 콤보 중 컴퓨터 쪽 동작은 모두 그 순서의 단계 동작이다. 끝까지 간
    짝 수는 실측으로 하한을 둔다(작업 기록 '셋째 묶음')."""
    _combo_level(monkeypatch, "hard", route=100, combo=False)
    full = 0
    for who in WHO:
        character = edition.fighters[who]
        allowed = _route_moves(character, who)
        ender = character.commands[cpu_combo.ENDER[who]]["heavy"]
        for rival in ("climate", "defense"):
            game = Match(character, edition.fighters[rival], intro=False)
            game.fighters[0].x, game.fighters[1].x = 150 * SUB, (150 + combo.GAP) * SUB
            computer = Cpu("hard", SeededDice(0))
            players, finished = (computer, Dummy("stand")), False
            for _ in range(260):
                active = computer._combo is not None
                step(game, *players)
                move = game.fighters[0].move
                if active and move is not None:
                    assert move.name in allowed, (who, rival, move.name)
                    finished = finished or (move.name == ender and game.combos[0] > 0)
            full += finished
    assert full >= FULL_ROUTES_VS_OTHERS, full


def test_hard_cpu_does_launch_in_real_matches(climate, defense):
    """어려움 컴퓨터끼리 세 판(기본 확률): 올려치기가 나온다(쉬움·보통은 test_cpu_never_launches가 0번을 지킨다). 맞닿은
    거리(ROUTE_GAP)에서만 보기 콤보를 시작하므로 판마다 0~5번이다(씨앗 0~7 실측 3·0·3·5·1·0·3·2). 세 판을 모아 본다."""
    launches = 0
    for seed in range(3):
        game = Match(climate, defense, intro=False)
        players = (Cpu("hard", SeededDice(seed)), Cpu("hard", SeededDice(seed + 100)))
        for _ in range(match_module.ROUND_TICKS + 200):
            step(game, *players)
            launches += sum(fighter.move is not None and fighter.move.name == content.LAUNCH and fighter.move_tick == 0
                            for fighter in game.fighters)
            if game.phase == "over":
                break
    assert launches >= 3


def test_far_first_light_starts_the_chain_not_the_route(edition, monkeypatch):
    """보기 콤보가 끝까지 들어가는 거리(ROUTE_GAP)보다 멀면 어려움도 사슬로 친다: 올려치기를 누르지 않는다."""
    _combo_level(monkeypatch, "hard", route=100, chain=100, combo=False)
    character = edition.characters["climate"]
    gap = cpu_combo.ROUTE_GAP["climate"] + 3
    assert gap <= cpu_combo.CHAIN_GAP["climate"]
    game = Match(character, character, intro=False)
    game.fighters[0].x, game.fighters[1].x = 150 * SUB, (150 + gap) * SUB
    computer, started = Cpu("hard", SeededDice(0)), []
    for _ in range(260):
        step(game, computer, Dummy("stand"))
        if computer._combo is not None and not started:
            started.append(computer._combo.steps)
        assert game.fighters[0].move is None or game.fighters[0].move.name != content.LAUNCH
    assert started == [cpu_combo.chain("climate")]


def test_first_light_beyond_the_chain_limit_starts_no_combo(edition, monkeypatch):
    """사슬도 끝까지 들어가지 않는 거리(CHAIN_GAP 밖)에서는 콤보로 치지 않는다(평소 기본기)."""
    _combo_level(monkeypatch, "normal", chain=100)
    character = edition.characters["climate"]
    gap = cpu_combo.CHAIN_GAP["climate"] + 2
    game = Match(character, character, intro=False)
    game.fighters[0].x, game.fighters[1].x = 150 * SUB, (150 + gap) * SUB
    computer = Cpu("normal", SeededDice(0))
    for _ in range(120):
        step(game, computer, Dummy("stand"))
        assert computer._combo is None
