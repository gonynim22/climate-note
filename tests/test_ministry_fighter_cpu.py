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
