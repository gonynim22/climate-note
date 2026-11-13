"""「정부대전」 컴퓨터 상대: 사람처럼 키를 눌러 싸우고, 난이도에 따라 늦게 보고 덜 막는다."""
import ast
from dataclasses import replace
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


SEEDS = range(4)


@pytest.fixture(scope="module")
def masher_wins():
    """난이도 → 컴퓨터 캐릭터 → Masher가 이긴 판(씨앗 4개 × 20판, 컴퓨터 캐릭터마다 40판)."""
    result = {}
    for level in balance.LEVEL_NAMES:
        rows = [balance.masher_wins_by_cpu(level, 20, seed) for seed in SEEDS]
        result[level] = {character: sum(row[character] for row in rows) for character in balance.CHARACTER_IDS}
    return result


def test_a_button_masher_beats_easy_and_loses_to_hard(masher_wins):
    """설계 4절: 쉬움은 처음 하는 사람(아무 단추나 누르는 대역)이 이길 수 있고, 어려움은 대개 지지 않는다.

    국방부 컴퓨터는 약한 고리다(2026-11-13 검토: 손발이 짧아 파고들다 견제에 맞는다). 지금 수준(어려움 13/40)보다
    나빠지지 않게 묶어 두고, 3단계 균형 맞추기에서 기준을 기후부 쪽으로 좁힌다(작업 기록 '2단계').
    """
    for character in balance.CHARACTER_IDS:
        assert masher_wins["easy"][character] >= 36, masher_wins
    assert masher_wins["hard"]["climate"] <= 4 and masher_wins["hard"]["defense"] <= 16, masher_wins


def test_masher_wins_fall_as_the_level_rises(masher_wins):
    for character in balance.CHARACTER_IDS:
        wins = masher_wins
        assert wins["easy"][character] >= wins["normal"][character] >= wins["hard"][character], wins


def test_two_characters_are_even_at_normal():
    """설계 12절: 한쪽으로 크게 기운 캐릭터가 없다(보통 컴퓨터끼리 씨앗 8개 × 12판, 자리 반씩)."""
    defense = sum(balance.character_wins("normal", 12, seed)["defense"] for seed in range(8))
    assert 34 <= defense <= 62, defense                       # 96판의 35~65%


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
    limit = {"climate": 2, "defense": 6}[who]               # 국방부 컴퓨터는 약한 고리(작업 기록 '2단계', 검토 지적 1)
    assert wins <= limit, wins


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
        assert player.frame(game, 0) not in (hold(1), hold(4))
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
