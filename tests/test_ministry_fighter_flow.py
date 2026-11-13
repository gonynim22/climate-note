"""「정부대전」 화면 흐름(3단계): 제목 → 팀 짜기 → 대진 소개 → 3대3 겨루기 → 결과 → 다음 상대 … → 우승.

흐름은 Qt 없는 flow.Game이 맡고 창·브라우저 확인판은 키(동작 이름)와 틱만 넘긴다. 저장은 save 함수 대역으로 본다.
"""
import ast
from pathlib import Path

import pytest

from ministry_fighter import content, flow, labels, progress, savefile, team, tournament
from ministry_fighter.cpu import Cpu
from ministry_fighter.flow import RESULT_DELAY, SKIP_AFTER, VERSUS_TICKS, Game
from ministry_fighter.progress import Progress
from ministry_fighter.tournament import Tournament
from tools.dev_ministry_fighter_balance import SeededDice

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
MINE = ("climate", "defense", "climate")
THEIRS = (("defense", "climate", "defense"), ("climate", "defense", "defense"), ("defense", "defense", "climate"),
          ("climate", "climate", "defense"), ("defense", "climate", "climate"))


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


class Saves:
    """save 함수 대역: 받은 내용을 모으고 answers를 차례로 돌려준다(다 쓰면 성공)."""

    def __init__(self, *answers: bool):
        self.calls: list = []
        self._answers = list(answers)

    def __call__(self, data: dict) -> bool:
        self.calls.append(data)
        return self._answers.pop(0) if self._answers else True

    @property
    def last(self) -> dict:
        return self.calls[-1]


def saved(stage: int = 0, mine: tuple = MINE) -> Progress:
    return Progress(tournament=Tournament(mine, THEIRS, stage))


def make(edition, start: Progress | None = None, *, saves: Saves | None = None, seed: int = 1, **options):
    saves = saves if saves is not None else Saves()
    return Game(edition, start, dice=SeededDice(seed), save=saves, **options), saves


def press(game: Game, *actions: str) -> None:
    for action in actions:
        game.key_down(action)
        game.key_up(action)


def run(game: Game, ticks: int) -> None:
    for _ in range(ticks):
        game.tick()


def choose(game: Game, prefix: str) -> None:
    """지금 메뉴에서 prefix로 시작하는 줄로 가서 Z."""
    lines = game.menu_labels()
    index = next(i for i, line in enumerate(lines) if line.startswith(prefix))
    for _ in range(len(lines)):
        if game.menu_index == index:
            break
        press(game, "down")
    assert game.menu_index == index
    press(game, "main_light")


def point_at(game: Game, index: int) -> None:
    for _ in range(len(game.pick.entries)):
        if game.pick.cursor == index:
            return
        press(game, "right")
    assert game.pick.cursor == index


def pick_team(game: Game, *idents: str) -> None:
    """팀 짜기에서 idents를 차례로 넣고, 다 찬 뒤 Z로 확정한다."""
    for ident in idents:
        point_at(game, game.pick.entries.index(ident))
        press(game, "main_light")
    press(game, "main_light")


def to_fight(game: Game) -> None:
    """제목에서 저장된 대회를 이어 겨루기 화면까지."""
    assert game.mode == "title"
    choose(game, labels.TITLE_CONTINUE)
    run(game, VERSUS_TICKS)
    assert game.mode == "fight"


def end_bout(game: Game, *, loser: tuple = (1,)) -> None:
    """지금 겨루기를 끝낸다: 판마다 loser 쪽 체력을 0으로."""
    for _ in range(5000):
        if game.mode != "fight":
            return
        if game.match.phase == "fight":
            for side in loser:
                game.match.fighters[side].health = 0
        game.tick()
    raise AssertionError("겨루기가 끝나지 않았다")


# ── 제목 ──
def test_title_lists_new_practice_and_level(edition):
    game, saves = make(edition)
    assert (game.mode, game.kind, game.bout, game.match) == ("title", None, None, None)
    assert game.menu_labels() == [labels.TITLE_NEW, labels.TITLE_PRACTICE, "난이도 보통"]
    assert game.animating and not saves.calls


def test_title_offers_to_continue_a_saved_tournament(edition):
    game, _ = make(edition, saved())
    assert game.menu_labels() == ["이어 하기 · 1회전", labels.TITLE_NEW, labels.TITLE_PRACTICE, "난이도 보통"]
    final, _ = make(edition, saved(4))
    assert final.menu_labels()[0] == "이어 하기 · 결승"          # 결승 주장 후보가 명단에 없으면 '예산 심의'가 아니다
    press(game, "main_light")
    assert (game.mode, game.kind) == ("versus", "tour")


# ── 팀 짜기 ──
def test_new_tournament_picks_three_and_saves_before_the_first_versus(edition):
    game, saves = make(edition)
    press(game, "main_light")
    pick = game.pick
    assert (game.mode, pick.purpose, pick.entries, pick.count) == ("pick", "team", tuple(edition.characters), 3)
    assert not pick.consume                                   # 명단이 2명인 동안은 한 팀에 같은 캐릭터를 넣는다
    for ident in ("defense", "climate", "climate"):
        point_at(game, pick.entries.index(ident))
        press(game, "main_light")
    assert game.mode == "pick" and not saves.calls           # 다 찼어도 Z를 한 번 더 눌러야 확정한다
    press(game, "main_light")
    assert game.mode == "versus" and len(saves.calls) == 1
    assert saves.last["tournament"]["team"] == ["defense", "climate", "climate"]
    assert saves.last["tournament"]["stage"] == 0
    assert game.progress.tournament.team == ("defense", "climate", "climate")


def test_x_takes_back_the_last_pick_then_leaves(edition):
    game, saves = make(edition)
    press(game, "main_light")
    pick_slots = game.pick
    press(game, "main_light", "right", "main_light")
    assert pick_slots.chosen == [0, 1]
    press(game, "main_heavy")
    assert pick_slots.chosen == [0]
    press(game, "menu")                                       # Esc도 X와 같다
    assert pick_slots.chosen == [] and game.mode == "pick"
    press(game, "main_heavy")
    assert game.mode == "title" and not saves.calls


def test_the_pick_cursor_moves_in_rows_of_five(edition):
    game, _ = make(edition)
    press(game, "main_light")
    assert game.pick.cursor == 0
    press(game, "left")
    assert game.pick.cursor == len(game.pick.entries) - 1     # 좌우는 끝에서 반대쪽 끝으로 돈다
    press(game, "down", "up")                                 # 아래·위 칸이 없으면 그대로
    assert game.pick.cursor == len(game.pick.entries) - 1
    entries = tuple(f"c{i}" for i in range(12))
    grid = flow.Pick("team", entries, 3, True)
    grid.move("down")
    grid.move("down")
    assert grid.cursor == 2 * flow.PICK_COLUMNS
    grid.move("down")
    assert grid.cursor == 2 * flow.PICK_COLUMNS
    grid.move("up")
    assert grid.cursor == flow.PICK_COLUMNS


def test_a_consumed_entry_cannot_be_picked_twice():
    grid = flow.Pick("order", ("climate", "climate", "defense"), 3, True)
    grid.add()
    grid.add()
    assert grid.chosen == [0]
    grid.move("right")
    grid.add()
    assert grid.chosen == [0, 1]


# ── 대진 소개 ──
def test_versus_starts_the_bout_after_three_seconds_or_on_z_after_half_a_second(edition):
    game, _ = make(edition, saved())
    choose(game, labels.TITLE_CONTINUE)
    run(game, VERSUS_TICKS - 1)
    assert game.mode == "versus" and game.bout is None
    run(game, 1)
    assert (game.mode, game.kind) == ("fight", "tour")
    assert [f.character.id for f in game.match.fighters] == [MINE[0], THEIRS[0][0]]
    assert game.bout.teams == (MINE, THEIRS[0])
    quick, _ = make(edition, saved())
    choose(quick, labels.TITLE_CONTINUE)
    run(quick, SKIP_AFTER - 1)
    press(quick, "main_light")
    assert quick.mode == "versus"
    run(quick, 1)
    press(quick, "confirm")
    assert quick.mode == "fight"


# ── 결과 ──
def test_winning_a_bout_saves_the_next_stage_and_shows_the_result(edition):
    game, saves = make(edition, saved())
    to_fight(game)
    end_bout(game)
    assert (game.mode, game.result, game.kind) == ("result", "win", "tour")
    assert game.progress.tournament.stage == 1 and saves.last["tournament"]["stage"] == 1
    assert game.menu_labels() == []                           # 이기면 Z로 다음 상대(RESULT_NEXT)뿐이다
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert game.mode == "versus"
    run(game, VERSUS_TICKS)
    assert game.bout.teams == (MINE, THEIRS[1])


def test_winning_the_final_shows_the_champion_and_clears_the_tournament(edition):
    game, saves = make(edition, saved(4))
    to_fight(game)
    end_bout(game)
    assert (game.mode, game.result) == ("champion", "win")
    assert game.progress.tournament is None and saves.last["tournament"] is None
    run(game, RESULT_DELAY - 1)
    press(game, "main_light")
    assert game.mode == "champion"
    run(game, 1)
    press(game, "main_light")
    assert (game.mode, game.kind) == ("title", None)
    assert game.menu_labels()[0] == labels.TITLE_NEW


def test_the_result_screen_ignores_buttons_for_its_first_45_ticks(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY - 1)
    press(game, "down", "main_light")
    assert (game.mode, game.menu_index) == ("result", 0)
    run(game, 1)
    press(game, "down")
    assert game.menu_index == 1


def test_keys_held_from_the_fight_are_not_screen_input(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    game.key_down("main_light")                               # 마지막 타격 뒤에도 Z와 → 를 누른 채로 있다
    game.key_down("right")
    end_bout(game)
    run(game, RESULT_DELAY + 30)
    assert game.mode == "result"
    press(game, "main_light")
    run(game, VERSUS_TICKS)
    assert game.mode == "fight"
    held = game.keys.frame(1)
    assert held.direction == 5 and not held.held               # 앞 화면에서 누르고 있던 키는 다음 겨루기에 남지 않는다


def test_losing_offers_retry_reorder_and_quit(edition):
    game, saves = make(edition, saved())
    to_fight(game)
    end_bout(game, loser=(0,))
    assert (game.mode, game.result) == ("result", "loss")
    assert game.menu_labels() == [labels.RESULT_RETRY, labels.RESULT_REORDER, labels.RESULT_QUIT]
    assert game.progress.tournament.stage == 0 and not saves.calls       # 진 겨루기는 바뀐 것이 없어 쓰지 않는다
    run(game, RESULT_DELAY)
    press(game, "main_light")                                 # 첫 줄 '다시 겨루기'
    run(game, VERSUS_TICKS)
    assert game.mode == "fight" and game.bout.teams == (MINE, THEIRS[0])
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_QUIT)
    assert (game.mode, game.kind) == ("title", None)
    assert game.menu_labels()[0] == "이어 하기 · 1회전"


def test_a_drawn_bout_is_retried_like_a_loss(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    end_bout(game, loser=(0, 1))
    assert (game.mode, game.result) == ("result", "draw")
    assert game.menu_labels() == [labels.RESULT_RETRY, labels.RESULT_REORDER, labels.RESULT_QUIT]
    assert game.progress.tournament.stage == 0


def test_reordering_a_team_with_a_repeated_character_goes_by_slot(edition):
    mine = ("climate", "climate", "defense")
    game, saves = make(edition, saved(mine=mine))
    to_fight(game)
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_REORDER)
    pick = game.pick
    assert (game.mode, pick.purpose, pick.entries, pick.count, pick.consume) == ("pick", "order", mine, 3, True)
    press(game, "main_heavy")                                 # 아무것도 고르지 않고 X면 결과 화면으로
    assert (game.mode, game.result) == ("result", "loss")
    press(game, "main_light")                                 # 돌아온 결과 화면은 바로 받는다(커서는 '순서 바꾸기')
    for slot in (2, 0, 1):
        point_at(game, slot)
        press(game, "main_light")
    assert game.pick.chosen == [2, 0, 1]
    press(game, "main_light")
    assert game.mode == "versus"
    assert saves.last["tournament"]["team"] == ["defense", "climate", "climate"]
    run(game, VERSUS_TICKS)
    assert game.bout.teams[0] == ("defense", "climate", "climate")


def test_new_tournament_over_a_saved_one_asks_first(edition):
    game, saves = make(edition, saved(2))
    choose(game, labels.TITLE_NEW)
    assert (game.mode, game.menu_labels(), game.menu_index) == ("confirm_new", [labels.ASK_NO, labels.ASK_YES], 0)
    press(game, "main_light")                                 # 아니오
    assert game.mode == "title" and game.progress.tournament.stage == 2
    choose(game, labels.TITLE_NEW)
    press(game, "main_heavy")                                 # X도 아니오
    assert game.mode == "title"
    choose(game, labels.TITLE_NEW)
    press(game, "down", "main_light")                         # 예
    assert game.mode == "pick" and game.pick.purpose == "team"
    press(game, "main_heavy")                                 # 팀을 확정하기 전에 나가면 지금 대회는 그대로
    assert game.mode == "title" and game.progress.tournament.stage == 2 and not saves.calls
    choose(game, labels.TITLE_NEW)
    press(game, "down", "main_light")
    pick_team(game, "defense", "defense", "climate")
    assert game.mode == "versus"
    assert saves.last["tournament"]["team"] == ["defense", "defense", "climate"]
    assert saves.last["tournament"]["stage"] == 0


def test_level_line_cycles_and_is_saved(edition):
    game, saves = make(edition)
    choose(game, labels.MENU_LEVEL)
    assert game.progress.level == "hard" and saves.last["level"] == "hard"
    assert game.menu_labels()[game.menu_index] == "난이도 어려움"            # 줄에 남는다
    press(game, "main_light")
    assert game.menu_labels()[game.menu_index] == "난이도 쉬움"
    press(game, "main_light")
    assert game.progress.level == "normal" and [call["level"] for call in saves.calls] == ["hard", "easy", "normal"]


def test_the_final_computer_is_boosted(edition):
    for stage in range(5):
        game, _ = make(edition, saved(stage))
        to_fight(game)
        assert (game.opponent.final, game.opponent.level) == (stage == 4, "normal")
    easy, _ = make(edition, Progress("easy", tournament=saved(4).tournament))
    to_fight(easy)
    assert (easy.opponent.final, easy.opponent.level) == (True, "easy")


def test_hud_marks_follow_the_bout_only_while_fighting(edition):
    game, _ = make(edition, saved())
    assert game.hud_marks() is None
    to_fight(game)
    assert game.hud_marks() == ((True, True, True), (True, True, True))
    end_bout(game, loser=(0,))
    assert game.mode == "result" and game.hud_marks() is None


# ── 저장 ──
def test_a_failed_save_is_tried_again_at_the_next_save_point(edition):
    saves = Saves(False)
    game, _ = make(edition, saves=saves)
    press(game, "main_light")
    pick_team(game, "climate", "defense", "climate")
    assert game.mode == "versus" and len(saves.calls) == 1   # 쓰지 못해도 게임은 이어진다
    assert game.save_now() is True and len(saves.calls) == 2    # 앞 저장이 실패했으니 다시 쓴다(이번엔 성공)
    assert game.save_now() is True and len(saves.calls) == 2    # 바뀐 것이 없으면 부르지 않는다
    failing = Saves(False, False)
    again, _ = make(edition, saves=failing)
    press(again, "main_light")
    pick_team(again, "climate", "defense", "climate")
    assert again.save_now() is False and len(failing.calls) == 2
    run(again, VERSUS_TICKS)
    end_bout(again, loser=(0,))                               # 진 겨루기는 바뀐 것이 없지만 실패한 저장을 다시 쓴다
    assert len(failing.calls) == 3 and failing.last["tournament"]["team"] == ["climate", "defense", "climate"]


def test_without_a_save_function_nothing_is_saved(edition):
    game = Game(edition, dice=SeededDice(1))
    press(game, "main_light")
    pick_team(game, "climate", "defense", "climate")
    run(game, VERSUS_TICKS)
    end_bout(game)
    assert game.mode == "result" and game.progress.tournament.stage == 1
    assert game.save_now() is False


def test_notice_starts_fresh_only_when_moving_the_old_save_worked(edition):
    moved = []
    game, saves = make(edition, None, notice=labels.NOTICE_UNREADABLE, on_fresh=lambda: moved.append(1) or True)
    assert (game.mode, game.notice, game.animating) == ("notice", labels.NOTICE_UNREADABLE, False)
    run(game, 10)
    press(game, "main_heavy", "down")
    assert game.mode == "notice" and not moved
    press(game, "main_light")
    assert (game.mode, game.progress, moved) == ("title", Progress(), [1])
    assert not saves.calls
    stuck, _ = make(edition, None, notice=labels.NOTICE_UNREADABLE, on_fresh=lambda: moved.append(2) or False)
    press(stuck, "main_light")
    assert (stuck.mode, stuck.notice) == ("notice", labels.NOTICE_KEEP_FAILED)
    press(stuck, "main_light")
    assert moved == [1, 2]                                    # 옮기지 못했으면 다시 부르지 않는다
    newer, newer_saves = make(edition, saved(), notice=labels.NOTICE_NEWER)
    press(newer, "main_light")
    assert newer.mode == "notice" and newer.save_now() is True and not newer_saves.calls
    missing = Game(None, notice=labels.NOTICE_NEWER)
    press(missing, "main_light")
    run(missing, 5)
    assert missing.mode == "notice" and missing.save_now() is False
    with pytest.raises(ValueError):
        Game(None)


@pytest.mark.parametrize("captain", ["climate", "defense"])
def test_an_autoplayed_tournament_reaches_the_champion_with_each_captain(edition, captain):
    other = next(ident for ident in edition.characters if ident != captain)
    saves = Saves()
    game = Game(edition, Progress("easy"), dice=SeededDice(7), save=saves, autoplay=Cpu("hard", SeededDice(11)))
    press(game, "main_light")
    pick_team(game, captain, other, captain)
    bouts = 0
    for _ in range(2_000_000):
        if game.mode == "champion":
            break
        if game.mode == "result":
            bouts += 1
            assert bouts < 60, "겨루기 60번 안에 우승하지 못했다"
            run(game, RESULT_DELAY)
            press(game, "main_light")                         # 이기면 다음 상대, 지면 첫 줄 '다시 겨루기'
        else:
            game.tick()
    assert game.mode == "champion"
    assert saves.last["tournament"] is None and saves.last["level"] == "easy"


def test_qt_free_modules_do_not_use_qt_clock_random_or_the_app():
    for module in (team, tournament, progress, savefile, flow):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                 for alias in node.names}
        names |= {node.module.split(".")[0] for node in ast.walk(tree)
                  if isinstance(node, ast.ImportFrom) and node.module}
        assert not names & {"PySide6", "time", "random", "security", "database"}, module.__name__
