"""「정부대전」 화면 흐름(3단계): 제목 → 팀 짜기 → 대진 소개 → 3대3 겨루기 → 결과 → 다음 상대 … → 우승.

흐름은 Qt 없는 flow.Game이 맡고 창·브라우저 확인판은 키(동작 이름)와 틱만 넘긴다. 저장은 save 함수 대역으로 본다.
"""
import ast
import logging
from pathlib import Path

import pytest

from ministry_fighter import content, controllers, flow, labels, movelist, progress, savefile, team, tournament
from ministry_fighter.controllers import Dummy
from ministry_fighter.cpu import Cpu
from ministry_fighter.flow import RESULT_DELAY, SKIP_AFTER, VERSUS_TICKS, Game
from ministry_fighter.progress import Progress
from ministry_fighter.tournament import Tournament
from tools.dev_ministry_fighter_balance import SeededDice
import ministry_fighter_variants as variants  # noqa: E402  (시험용 합성 보스)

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


ANSWERED = None      # 우리 기관(2026-11-18부터 새 대회에서 묻지 않는다: 고르지 않은 사람과 같다)


def saved(stage: int = 0, mine: tuple = MINE) -> Progress:
    return Progress(home=ANSWERED, tournament=Tournament(mine, THEIRS, stage))


BOSS_ROUNDS = (("boss_finance",), ("boss_budget",))


def boss_saved(stage: int = 5, mine: tuple = MINE) -> Progress:
    """보스 둘이 붙은 일곱 판 대회(variants.with_bosses 연도판과 함께 쓴다)."""
    return Progress(home=ANSWERED, tournament=Tournament(mine, THEIRS + BOSS_ROUNDS, stage))


def make(edition, start: Progress | None = None, *, saves: Saves | None = None, seed: int = 1, **options):
    saves = saves if saves is not None else Saves()
    start = start if start is not None else Progress(home=ANSWERED)
    return Game(edition, start, dice=SeededDice(seed), save=saves, **options), saves


def press(game: Game, *actions: str) -> None:
    for action in actions:
        game.key_down(action)
        game.key_up(action)


def run(game: Game, ticks: int) -> None:
    for _ in range(ticks):
        game.tick()


def settle_title(game: Game) -> None:
    """다른 화면에서 막 온 제목이면 확인 키를 받기 시작할 때까지 돈다(TITLE_GUARD_TICKS, 과제 4)."""
    if game.mode == "title":
        run(game, max(0, flow.TITLE_GUARD_TICKS - game.clock))


def choose(game: Game, prefix: str) -> None:
    """지금 메뉴에서 prefix로 시작하는 줄로 가서 Z."""
    settle_title(game)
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
    assert game.menu_labels() == [labels.TITLE_NEW, labels.TITLE_PRACTICE, "난이도 보통", labels.MENU_SETTINGS]
    assert game.animating and not saves.calls


def test_only_the_fight_runs_at_four_fifths_speed(edition):
    """겨루는 화면만 초당 48틱(0.8배, 사용자 2026-11-18 '조작이 너무 빨라서 기술을 제대로 쓸 수 없다'), 메뉴·대진 소개는 60틱."""
    game, _ = make(edition)
    assert (game.mode, game.tick_rate) == ("title", flow.TICK_RATE) and flow.TICK_RATE == 60
    practicing(game)
    assert (game.mode, game.tick_rate) == ("fight", flow.FIGHT_TICK_RATE) and flow.FIGHT_TICK_RATE == 48
    press(game, "menu")
    assert (game.mode, game.tick_rate) == ("paused", 60)
    tour, _ = make(edition, saved())
    press(tour, "main_light")                                  # 이어 하기 → 대진 소개
    assert (tour.mode, tour.tick_rate) == ("versus", 60)


MADE_ORDER = ("climate", "defense", "budget", "finance", "foreign", "culture", "science", "education", "veterans",
              "labor", "land", "industry", "unification", "interior", "family", "sme", "ocean", "agriculture",
              "welfare", "justice")                   # 5단계 ① 과제 1 전의 명단 순서(만든 순서)


def test_a_tournament_saved_before_the_reorder_continues_the_same(edition):
    """만든 순서 명단에서 저장한 진행 중 대회(2회전, beaten 1)를 정부조직법 순서 명단으로 읽으면 같은 팀·같은 남은
    상대·같은 beaten으로 이어진다(대회 저장은 자리 번호가 아니라 식별자다, 5단계 ① 과제 1)."""
    assert set(MADE_ORDER) == set(edition.characters) and MADE_ORDER != tuple(edition.characters)
    rivals = (("budget", "finance", "science"), ("education", "foreign", "unification"), ("justice", "defense", "interior"),
              ("veterans", "culture", "agriculture"), ("industry", "welfare", "family"))
    before = Progress(level="hard", endings=("ocean",),
                      tournament=Tournament(("labor", "climate", "sme"), rivals + BOSS_ROUNDS, 1, 1))
    raw = progress.to_dict(before, edition.year)
    after, dropped = progress.from_dict(raw, tuple(edition.characters), edition.year, tuple(edition.bosses))
    assert not dropped and after == before
    game, _ = make(edition, after)
    assert game.menu_labels()[0] == "이어 하기 · 2회전"
    press(game, "main_light")
    assert game.mode == "versus" and game.progress.tournament.opponents[1] == rivals[1]
    assert game.progress.tournament.beaten == 1


def test_title_offers_to_continue_a_saved_tournament(edition):
    game, _ = make(edition, saved())
    assert game.menu_labels() == ["이어 하기 · 1회전", labels.TITLE_NEW, labels.TITLE_PRACTICE, "난이도 보통",
                                  labels.MENU_SETTINGS]
    final, _ = make(edition, saved(4))
    assert final.menu_labels()[0] == "이어 하기 · 5회전"         # 5회전은 보통 팀전이다(진화 보스 설계 5절)
    press(game, "main_light")
    assert (game.mode, game.kind) == ("versus", "tour")


# ── 우리 기관(설계 3절 2번): 고르기는 2026-11-18에 없앴다. 저장 값은 지우지 않는다 ──
def test_new_tournament_goes_straight_to_the_team_pick(edition):
    """사용자 2026-11-18 '일반 격투 게임처럼 처음부터 캐릭터를 고르게': 새 대회는 바로 팀 짜기다."""
    game, saves = make(edition, Progress())
    choose(game, labels.TITLE_NEW)
    assert (game.mode, game.pick.purpose) == ("pick", "team") and game.pick.cursor == 0
    assert game.progress.home is None and not saves.calls


def test_old_save_with_home_none_reads_as_not_chosen(edition):
    """예전 '고르지 않음'("none") 저장도 그대로 열린다: 고르지 않은 것으로 읽는다."""
    raw = progress.to_dict(Progress(level="hard", endings=("ocean",)), edition.year)
    raw["home"] = "none"
    after, dropped = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert not dropped and after == Progress(level="hard", endings=("ocean",))
    game, _ = make(edition, after)
    choose(game, labels.TITLE_NEW)
    assert game.pick.purpose == "team"


def test_a_saved_home_is_kept_but_no_longer_used(edition):
    """우리 기관 고르기를 없앴다(사용자 2026-11-18 '없애는게 좋아'): 제목 메뉴에 그 줄이 없고 팀 짜기·연습 커서는 첫 칸에서
    시작한다. 옛 저장의 home 값은 지우지 않고 다음 저장에 그대로 남는다(기존 사용자 데이터 보존)."""
    game, saves = make(edition, Progress(home="welfare"))
    assert not any(line.startswith("우리 기관") for line in game.menu_labels())
    choose(game, labels.TITLE_NEW)
    assert game.pick.purpose == "team" and game.pick.cursor == 0
    press(game, "menu")
    choose(game, labels.TITLE_PRACTICE)
    assert game.pick.purpose == "practice" and game.pick.cursor == 0
    press(game, "menu")
    choose(game, "난이도 보통")                                  # 저장하는 일 하나
    assert saves.last["home"] == "welfare" and game.progress.home == "welfare"


def test_unknown_home_reads_as_not_chosen(edition):
    raw = progress.to_dict(Progress(level="hard", home="ministry_of_magic", endings=("ocean",)), edition.year)
    after, dropped = progress.from_dict(raw, tuple(edition.characters), edition.year, tuple(edition.bosses))
    assert not dropped and after == Progress(level="hard", home=None, endings=("ocean",))


# ── 팀 짜기 ──
def test_new_tournament_picks_three_and_saves_before_the_first_versus(edition):
    game, saves = make(edition)
    press(game, "main_light")
    pick = game.pick
    assert (game.mode, pick.purpose, pick.entries, pick.count) == ("pick", "team", tuple(edition.characters), 3)
    assert pick.consume                                       # 명단이 셋 이상이면 한 팀에 같은 캐릭터를 넣지 않는다
    for ident in ("defense", "climate", "budget"):
        point_at(game, pick.entries.index(ident))
        press(game, "main_light")
    assert game.mode == "pick" and not saves.calls           # 다 찼어도 Z를 한 번 더 눌러야 확정한다
    press(game, "main_light")
    assert game.mode == "versus" and len(saves.calls) == 1
    assert saves.last["tournament"]["team"] == ["defense", "climate", "budget"]
    assert saves.last["tournament"]["stage"] == 0
    assert game.progress.tournament.team == ("defense", "climate", "budget")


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
    short = flow.Pick("team", ("c0", "c1", "c2"), 3, True, cursor=2)
    short.move("down")
    short.move("up")
    assert short.cursor == 2                                  # 아래·위 칸이 없으면 그대로(명단 수와 무관한 판)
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
    assert (game.mode, game.result, game.champion_team) == ("champion", "win", MINE)   # 우승 화면이 그릴 팀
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


# ── 보스에게 지면 난이도 낮추기 안내(사용자 결정 2026-11-17 '안내 넣기', 5단계 ② 과제 1) ──
EASIER_TO_EASY = f"{labels.RESULT_EASIER} · {labels.LEVEL_NAMES['easy']}"


def lose_again(game: Game, *, draw: bool = False) -> None:
    """제목에서는 이어 하기로, 결과 화면에서는 '다시 겨루기'로 들어가 진다(draw면 비긴다). 결과 화면의 첫 틈까지 돈다."""
    if game.mode == "title":
        to_fight(game)
    else:
        choose(game, labels.RESULT_RETRY)
        run(game, VERSUS_TICKS)
        assert game.mode == "fight"
    if draw:                                  # 3:1에서는 내 마지막 사람과 보스가 함께 쓰러져야 비긴다
        finish_round(game, 0)
        finish_round(game, 0)
    end_bout(game, loser=(0, 1) if draw else (0,))
    assert game.mode == "result" and game.result == ("draw" if draw else "loss")
    run(game, RESULT_DELAY)


def test_easier_line_appears_from_the_second_boss_loss(edition):
    game, _ = make(variants.with_bosses(edition), boss_saved(5))
    lose_again(game)
    assert game.menu_labels() == [labels.RESULT_RETRY, labels.RESULT_REORDER, labels.RESULT_QUIT]
    assert game.easier_level() is None
    lose_again(game, draw=True)                                  # 비긴 판도 센다
    assert game.menu_labels() == [labels.RESULT_RETRY, EASIER_TO_EASY, labels.RESULT_REORDER, labels.RESULT_QUIT]
    assert game.menu_index == 0 and game.easier_level() == "easy"


def test_choosing_easier_lowers_one_step_and_refights_the_same_boss(edition):
    game, saves = make(variants.with_bosses(edition), Progress("hard", tournament=boss_saved(5).tournament))
    lose_again(game)
    lose_again(game)
    before = game.progress.tournament
    choose(game, f"{labels.RESULT_EASIER} · {labels.LEVEL_NAMES['normal']}")
    assert game.progress.level == "normal" and saves.last["level"] == "normal"
    assert game.mode == "versus" and game.boss_losses == 0
    after = game.progress.tournament
    assert (after.stage, after.beaten, after.opponent) == (before.stage, before.beaten, ("boss_finance",))
    run(game, VERSUS_TICKS)
    assert game.mode == "fight" and game.opponent.level == "normal"


def test_no_easier_line_on_easy_or_team_rounds(edition):
    bossed = variants.with_bosses(edition)
    for start in (Progress("easy", tournament=boss_saved(5).tournament), boss_saved(4)):
        game, _ = make(bossed, start)
        for _ in range(3):
            lose_again(game)
        assert not [line for line in game.menu_labels() if line.startswith(labels.RESULT_EASIER)]
        assert game.easier_level() is None


def test_boss_losses_reset_on_win_new_tournament_and_reopen(edition):
    bossed = variants.with_bosses(edition)
    game, _ = make(bossed, boss_saved(5))
    lose_again(game)
    lose_again(game)
    assert game.boss_losses == 2
    reopened, _ = make(bossed, game.progress)                 # 창을 닫았다 연 것과 같다(메모리 전용, 저장하지 않는다)
    assert reopened.boss_losses == 0 and reopened.easier_level() is None
    choose(game, labels.RESULT_QUIT)
    choose(game, labels.TITLE_NEW)
    press(game, "down", "main_light")                          # '새로 시작' 쪽
    pick_team(game, "climate", "defense", "budget")
    assert game.mode == "versus" and game.boss_losses == 0
    winner, _ = make(bossed, boss_saved(5))
    lose_again(winner)
    lose_again(winner)
    choose(winner, labels.RESULT_RETRY)
    run(winner, VERSUS_TICKS)
    end_bout(winner, loser=(1,))
    assert winner.result == "win" and winner.boss_losses == 0


def test_title_ignores_confirm_for_guard_ticks(edition):
    """다른 화면에서 제목으로 오면 TITLE_GUARD_TICKS 동안 확인 키를 버린다(빨리 두 번 눌러 새 대회·이어 하기로 들어가지
    않게, 3단계 검토가 미룬 지적). 방향키는 받는다. 창을 처음 열었을 때의 제목은 바로 받는다."""
    game, _ = make(edition, saved())
    to_fight(game)
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_QUIT)
    assert game.mode == "title" and game.clock == 0
    press(game, "main_light")
    assert game.mode == "title"
    press(game, "down")
    assert game.menu_index == 1
    run(game, flow.TITLE_GUARD_TICKS - 1)
    press(game, "main_light")
    assert game.mode == "title"
    run(game, 1)
    press(game, "main_light")
    assert game.mode == "confirm_new"                          # 둘째 줄 '새 대회'(저장한 대회가 있어 먼저 묻는다)
    fresh, _ = make(edition)
    press(fresh, "main_light")
    assert fresh.mode == "pick"


# ── 진 겨루기 이어 하기(2026-11-14 사용자 결정): 다시 겨룰 때 상대 팀은 남은 사람부터 ──
def finish_round(game: Game, loser: int) -> None:
    """지금 판을 끝내고(loser 쪽 체력을 0으로) 다음 판이 시작될 때까지(겨루기가 끝나면 거기서) 돌린다."""
    start = game.bout.round
    for _ in range(3000):
        if game.mode != "fight" or game.bout.round != start:
            return
        if game.match.phase == "fight":
            game.match.fighters[loser].health = 0
        game.tick()
    raise AssertionError("판이 끝나지 않았다")


def after_loss(beaten: int) -> Progress:
    """1회전 상대 팀의 앞 beaten명을 이미 이기고 진 대회."""
    return Progress(tournament=Tournament(MINE, THEIRS, 0, beaten))


def test_a_lost_bout_is_retried_from_the_rivals_left(edition):
    game, saves = make(edition, saved())
    to_fight(game)
    finish_round(game, 1)                                     # 상대 첫 사람을 이겼다
    end_bout(game, loser=(0,))                                # 그 뒤 내 세 사람이 모두 졌다
    assert (game.mode, game.result) == ("result", "loss")
    assert game.progress.tournament.beaten == 1 and saves.last["tournament"]["beaten"] == 1
    run(game, RESULT_DELAY)
    press(game, "main_light")                                 # 첫 줄 '다시 겨루기'
    run(game, VERSUS_TICKS)
    assert game.bout.teams == (MINE, THEIRS[0]) and game.bout.slots == (0, 1)
    assert [f.character.id for f in game.match.fighters] == [MINE[0], THEIRS[0][1]]
    assert game.hud_marks() == (tuple(zip(MINE, ("now", "wait", "wait"))),       # 팀 얼굴 칸(2026-11-20)
                                tuple(zip(THEIRS[0], ("out", "now", "wait"))))


def test_rivals_beaten_add_up_across_retries(edition):
    game, saves = make(edition, after_loss(1))
    to_fight(game)
    assert game.bout.slots == (0, 1)
    finish_round(game, 1)                                     # 이번에는 둘째를 이겼다
    end_bout(game, loser=(0,))
    assert game.result == "loss" and game.progress.tournament.beaten == 2
    assert saves.last["tournament"]["beaten"] == 2


def test_a_drawn_last_round_leaves_the_last_rival(edition):
    game, _ = make(edition, after_loss(2))
    to_fight(game)
    finish_round(game, 0)
    finish_round(game, 0)                                     # 내 두 사람이 셋째에게 졌다
    end_bout(game, loser=(0, 1))                              # 마지막끼리 비김: 겨루기도 무승부
    assert game.result == "draw" and game.progress.tournament.beaten == 2
    run(game, RESULT_DELAY)
    press(game, "main_light")
    run(game, VERSUS_TICKS)
    assert game.bout.slots == (0, 2)                          # 마지막 사람과 다시 겨룬다


def test_winning_a_retried_bout_meets_the_next_team_in_full(edition):
    game, saves = make(edition, after_loss(2))
    to_fight(game)
    end_bout(game)                                            # 남은 한 사람을 이겼다
    assert game.result == "win" and game.progress.tournament.stage == 1
    assert game.progress.tournament.beaten == 0 and saves.last["tournament"]["beaten"] == 0
    run(game, RESULT_DELAY)
    press(game, "main_light")
    run(game, VERSUS_TICKS)
    assert game.bout.teams == (MINE, THEIRS[1]) and game.bout.slots == (0, 0)


def test_quitting_a_bout_keeps_only_the_rivals_beaten_in_finished_bouts(edition):
    game, saves = make(edition, after_loss(1))
    to_fight(game)
    finish_round(game, 1)                                     # 둘째를 이겼지만 겨루기는 정해지지 않았다
    press(game, "menu")
    choose(game, labels.MENU_QUIT)
    assert game.mode == "title" and game.progress.tournament.beaten == 1 and not saves.calls
    to_fight(game)
    assert game.bout.slots == (0, 1)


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
    pick_team(game, "defense", "budget", "climate")
    assert game.mode == "versus"
    assert saves.last["tournament"]["team"] == ["defense", "budget", "climate"]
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


def test_only_the_boss_computer_is_boosted(edition):
    """결승 보정(+5%p)은 보스 회전(6·7회전)에만 씌운다. 5회전은 보통 회전이다(진화 보스 설계 5절)."""
    bossed = variants.with_bosses(edition)
    for stage in range(7):
        game, _ = make(bossed, boss_saved(stage))
        to_fight(game)
        assert (game.opponent.final, game.opponent.level) == (stage >= 5, "normal")
    easy, _ = make(bossed, Progress("easy", tournament=boss_saved(5).tournament))
    to_fight(easy)
    assert (easy.opponent.final, easy.opponent.level) == (True, "easy")


def test_hud_marks_follow_the_bout_only_while_fighting(edition):
    game, _ = make(edition, saved())
    assert game.hud_marks() is None
    to_fight(game)
    assert game.hud_marks() == (tuple(zip(MINE, ("now", "wait", "wait"))),
                                tuple(zip(game.bout.teams[1], ("now", "wait", "wait"))))
    end_bout(game, loser=(0,))
    assert game.mode == "result" and game.hud_marks() is None


# ── 저장 ──
def test_a_failed_save_is_tried_again_at_the_next_save_point(edition):
    saves = Saves(False)
    game, _ = make(edition, saves=saves)
    press(game, "main_light")
    pick_team(game, "climate", "defense", "budget")
    assert game.mode == "versus" and len(saves.calls) == 1   # 쓰지 못해도 게임은 이어진다
    assert game.save_now() is True and len(saves.calls) == 2    # 앞 저장이 실패했으니 다시 쓴다(이번엔 성공)
    assert game.save_now() is True and len(saves.calls) == 2    # 바뀐 것이 없으면 부르지 않는다
    failing = Saves(False, False)
    again, _ = make(edition, saves=failing)
    press(again, "main_light")
    pick_team(again, "climate", "defense", "budget")
    assert again.save_now() is False and len(failing.calls) == 2
    run(again, VERSUS_TICKS)
    end_bout(again, loser=(0,))                               # 진 겨루기는 바뀐 것이 없지만 실패한 저장을 다시 쓴다
    assert len(failing.calls) == 3 and failing.last["tournament"]["team"] == ["climate", "defense", "budget"]


def test_without_a_save_function_nothing_is_saved(edition):
    game = Game(edition, Progress(home=ANSWERED), dice=SeededDice(1))
    press(game, "main_light")
    pick_team(game, "climate", "defense", "budget")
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
    others = [ident for ident in edition.characters if ident != captain][:2]    # 명단이 셋 이상이면 겹치지 않는다
    saves = Saves()
    game = Game(edition, Progress("easy", home=ANSWERED), dice=SeededDice(7), save=saves, autoplay=Cpu("hard", SeededDice(11)))
    press(game, "main_light")
    pick_team(game, captain, *others)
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


# ── 겨루기를 정하는 판 뒤 2초(최종 검토 #1) ──
def knock_out_until_decided(game: Game, loser: tuple = (1,)) -> None:
    """겨루기를 정하는 판이 끝나는 틱까지(아직 결과 화면 전, 판 사이 2초 안)."""
    for _ in range(5000):
        if game.bout.decided is not None:
            return
        if game.match.phase == "fight":
            for side in loser:
                game.match.fighters[side].health = 0
        game.tick()
    raise AssertionError("겨루기가 정해지지 않았다")


def test_a_decided_bout_is_saved_at_the_knockout_before_the_result_screen(edition):
    game, saves = make(edition, saved(2))
    to_fight(game)
    knock_out_until_decided(game)
    assert game.mode == "fight" and not game.bout.finished           # 아직 판 사이 2초 안
    assert game.progress.tournament.stage == 3 and saves.last["tournament"]["stage"] == 3
    calls = len(saves.calls)
    game.lose_focus()                                                # 그 2초 안에 창을 숨기거나 닫아도
    assert game.mode == "paused" and game.save_now() is True and len(saves.calls) == calls
    press(game, "menu")                                              # 계속하기
    end_bout(game)
    assert (game.mode, game.result, game.progress.tournament.stage) == ("result", "win", 3)   # 두 번 올리지 않는다
    assert len(saves.calls) == calls


def test_a_decided_loss_changes_nothing(edition):
    game, saves = make(edition, saved(2))
    to_fight(game)
    knock_out_until_decided(game, loser=(0,))
    assert game.progress.tournament.stage == 2 and not saves.calls and game.result == "loss"
    end_bout(game)
    assert (game.mode, game.result) == ("result", "loss")


def test_quitting_in_the_gap_after_the_deciding_knockout_keeps_the_win(edition):
    game, saves = make(edition, saved(2))
    to_fight(game)
    knock_out_until_decided(game)
    press(game, "menu")
    choose(game, labels.MENU_QUIT)
    assert game.mode == "title" and game.menu_labels()[0] == "이어 하기 · 4회전"
    assert saves.last["tournament"]["stage"] == 3


def test_winning_the_final_is_saved_at_the_knockout(edition):
    game, saves = make(edition, saved(4))
    to_fight(game)
    knock_out_until_decided(game)
    assert game.mode == "fight" and game.progress.tournament is None and saves.last["tournament"] is None
    assert game.champion_team == MINE
    end_bout(game)
    assert game.mode == "champion"


def test_losing_focus_between_rounds_pauses_the_tour(edition):
    """판 사이 2초에 숨겼다 다시 보이면 멈춤 메뉴(설계 10절). 1대1은 판이 끝난 뒤 멈추지 않는다(그대로)."""
    game, _ = make(edition, saved())
    to_fight(game)
    for _ in range(600):
        if game.match.phase == "over":
            break
        if game.match.phase == "fight":
            game.match.fighters[1].health = 0
        game.tick()
    assert game.match.phase == "over" and game.bout.decided is None
    game.lose_focus()
    assert game.mode == "paused"


# ── 멈춤 메뉴·연습 방·자유 대전(과제 7) ──
def practicing(game: Game, ident: str = "climate") -> None:
    """제목에서 연습 방까지(같은 캐릭터를 상대로)."""
    choose(game, labels.TITLE_PRACTICE)
    assert (game.mode, game.pick.purpose, game.pick.count, game.pick.entries) == (
        "pick", "practice", 1, tuple(game.edition.characters))
    pick_team(game, ident)
    assert (game.mode, game.kind) == ("fight", "practice")


def finish_round(game: Game, loser: int) -> None:
    """겨루기 안의 지금 판만 끝내고 다음 판이 시작될 때까지."""
    start = game.bout.round
    for _ in range(3000):
        if game.bout.round != start or game.mode != "fight":
            return
        if game.match.phase == "fight":
            game.match.fighters[loser].health = 0
        game.tick()
    raise AssertionError("판이 끝나지 않았다")


def test_pause_lines_depend_on_what_you_are_playing(edition):
    tour, _ = make(edition, saved())
    to_fight(tour)
    press(tour, "menu")
    assert tour.mode == "paused" and not tour.animating
    assert tour.menu_labels() == [labels.MENU_RESUME, labels.MENU_MOVES, "난이도 보통", labels.MENU_SETTINGS, labels.MENU_QUIT]
    ticked = tour.match.tick
    run(tour, 30)
    assert tour.match.tick == ticked                          # 멈춘 동안 판이 흐르지 않는다
    press(tour, "main_heavy")                                 # X·Esc는 계속하기
    assert tour.mode == "fight"
    practice, _ = make(edition)
    practicing(practice)
    press(practice, "menu")
    assert practice.menu_labels() == [labels.MENU_RESUME, labels.MENU_MOVES, "상대 가만히", "무대 세종청사 앞",
                                      labels.MENU_SETTINGS, labels.MENU_TO_TITLE]
    free, _ = make(edition)
    free.free_match("climate", "defense", "cpu", "hard")
    press(free, "menu")
    assert free.menu_labels() == [labels.MENU_RESUME, labels.MENU_MOVES, "난이도 어려움", labels.MENU_SETTINGS,
                                  labels.MENU_RESTART]
    plain, _ = make(edition)
    plain.free_match("climate", "climate")
    press(plain, "menu")
    assert plain.menu_labels() == [labels.MENU_RESUME, labels.MENU_MOVES, labels.MENU_SETTINGS, labels.MENU_RESTART]


# ── 음악 켬끔(음악 설계 8절, 사용자 2026-11-18 '가': M 키 + 멈춤 메뉴 줄, 제목 메뉴에는 줄이 없다) ──
def test_old_save_without_music_reads_on(edition):
    raw = progress.to_dict(Progress(level="hard"), edition.year)
    del raw["music"]
    after, _ = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert after.music is True and after.level == "hard"


def test_music_round_trips(edition):
    raw = progress.to_dict(Progress(music=False), edition.year)
    assert raw["music"] is False
    after, _ = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert after.music is False


@pytest.mark.parametrize("value", ["no", 0, 1, None, [False]])
def test_wrong_music_value_reads_on_and_keeps_progress(edition, value):
    """음악 값 하나 때문에 진행 전체를 '읽지 못한 저장'으로 돌리지 않는다(데이터 보존 우선)."""
    raw = {**progress.to_dict(Progress(level="easy", endings=("ocean",)), edition.year), "music": value}
    after, dropped = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert after == Progress(level="easy", endings=("ocean",), music=True) and not dropped


# ── 효과음 켬끔 저장(효과음 설계 4.1절: music과 같은 규칙) ──
def test_progress_without_sfx_is_on(edition):
    raw = progress.to_dict(Progress(level="hard"), edition.year)
    del raw["sfx"]
    after, _ = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert after.sfx is True and after.level == "hard"


def test_progress_round_trips_sfx_off(edition):
    raw = progress.to_dict(Progress(sfx=False), edition.year)
    assert raw["sfx"] is False and raw["music"] is True
    after, _ = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert after.sfx is False and after.music is True


@pytest.mark.parametrize("value", ["x", 0, 1, None, [False]])
def test_progress_wrong_sfx_value_is_on_and_keeps_progress(edition, value):
    """효과음 값 하나 때문에 진행 전체를 '읽지 못한 저장'으로 돌리지 않는다(데이터 보존 우선)."""
    raw = {**progress.to_dict(Progress(level="easy", endings=("ocean",), music=False), edition.year), "sfx": value}
    after, dropped = progress.from_dict(raw, tuple(edition.characters), edition.year)
    assert after == Progress(level="easy", endings=("ocean",), music=False, sfx=True) and not dropped


def test_m_toggles_on_the_title_and_saves(edition):
    game, saves = make(edition)
    press(game, "music")
    assert game.mode == "title" and game.progress.music is False and saves.last["music"] is False
    assert not any(line.startswith(labels.MENU_MUSIC) for line in game.menu_labels())
    press(game, "music")
    assert game.progress.music is True and [call["music"] for call in saves.calls] == [False, True]


def test_m_during_a_fight_does_not_pause_or_press(edition):
    game, saves = make(edition, saved())
    to_fight(game)
    game.key_down("music")
    assert game.mode == "fight" and game.progress.music is False and saves.last["music"] is False
    assert "music" not in game._held
    game.key_up("music")


def test_m_without_edition_does_not_break(edition):
    game = Game(None, notice=labels.NOTICE_NEWER)
    press(game, "music")
    assert game.mode == "notice" and game.progress.music is False


# ── 설정(효과음 설계 4.2절, 사용자 2026-11-20 'M 키 모르는 사람 있을 수도 있으니 설정에서') ──
def test_title_menu_ends_with_settings(edition):
    game, _ = make(edition, saved())
    assert game.menu_labels()[-1] == labels.MENU_SETTINGS
    plain, _ = make(edition)
    assert plain.title_lines()[-1] == labels.MENU_SETTINGS and not plain.settings_open


def test_settings_toggle_music_and_sfx_and_save(edition):
    game, saves = make(edition)
    choose(game, labels.MENU_SETTINGS)
    assert game.mode == "title" and game.settings_open
    assert game.menu_labels() == ["음악 켬", "효과음 켬", labels.MENU_KEYS, labels.MENU_BACK] and game.menu_index == 0
    press(game, "main_light")
    assert game.progress.music is False and saves.last["music"] is False
    assert game.menu_labels()[game.menu_index] == "음악 끔"            # 줄에 남는다
    press(game, "down", "main_light")
    assert game.progress.sfx is False and saves.last["sfx"] is False and saves.last["music"] is False
    assert game.menu_labels() == ["음악 끔", "효과음 끔", labels.MENU_KEYS, labels.MENU_BACK] and game.menu_index == 1
    press(game, "main_light")
    assert game.progress.sfx is True and [call["sfx"] for call in saves.calls] == [True, False, True]


def test_settings_back_line_returns_to_the_settings_row(edition):
    game, _ = make(edition, saved())
    choose(game, labels.MENU_SETTINGS)
    choose(game, labels.MENU_BACK)
    assert game.mode == "title" and not game.settings_open
    assert game.menu_labels()[game.menu_index] == labels.MENU_SETTINGS


@pytest.mark.parametrize("back", ["menu", "main_heavy"])
def test_settings_back_closes_only_the_settings(edition, back):
    """멈춤 메뉴에서 연 설정은 X·Esc로 설정만 닫힌다(겨루기로 돌아가지 않는다, 검토 초점 1)."""
    game, saves = make(edition, saved())
    to_fight(game)
    press(game, "menu")
    choose(game, labels.MENU_SETTINGS)
    assert game.mode == "paused" and game.settings_open and game.menu_labels()[0] == "음악 켬"
    press(game, "main_light")
    assert game.progress.music is False and saves.last["music"] is False
    press(game, back)
    assert game.mode == "paused" and not game.settings_open
    assert game.menu_labels()[game.menu_index] == labels.MENU_SETTINGS
    press(game, back)
    assert game.mode == "fight"


def test_settings_close_when_the_screen_changes(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    press(game, "menu")
    choose(game, labels.MENU_SETTINGS)
    game._go("title")
    assert not game.settings_open and game.menu_labels()[-1] == labels.MENU_SETTINGS


def test_m_still_toggles_music_inside_the_settings(edition):
    game, _ = make(edition)
    choose(game, labels.MENU_SETTINGS)
    press(game, "music")
    assert game.settings_open and game.progress.music is False and game.menu_labels()[0] == "음악 끔"


def test_quitting_a_bout_keeps_the_tournament(edition):
    game, saves = make(edition, saved(2))
    to_fight(game)
    press(game, "menu")
    choose(game, labels.MENU_QUIT)
    assert (game.mode, game.kind, game.match, game.hud_marks()) == ("title", None, None, None)
    assert game.progress.tournament.stage == 2 and not saves.calls
    assert game.menu_labels()[0] == "이어 하기 · 3회전"


def test_move_list_follows_the_fighter_now_on_screen(edition):
    game, _ = make(edition, saved())                           # 내 팀: 기후부·국방부·기후부
    to_fight(game)
    press(game, "menu")
    choose(game, labels.MENU_MOVES)
    assert (game.mode, game.animating) == ("movelist", True)     # 시범 칸이 돈다(기술표 C안, 판은 멈춘 채)
    assert game.move_list() == movelist.entries(edition.characters["climate"])
    press(game, "main_light")
    assert game.mode == "paused"
    press(game, "menu")
    assert game.mode == "fight"
    finish_round(game, 0)                                     # 내 첫 사람이 졌다: 둘째(국방부)가 나온다
    press(game, "menu")
    choose(game, labels.MENU_MOVES)
    assert game.move_list() == movelist.entries(edition.characters["defense"])
    press(game, "menu")
    assert game.mode == "paused"


def test_changing_the_level_mid_bout_reaches_this_and_the_next_round(edition):
    game, saves = make(variants.with_bosses(edition), boss_saved(5, mine=("climate", "defense", "climate")))
    to_fight(game)
    computer = game.opponent
    press(game, "menu")
    choose(game, labels.MENU_LEVEL)
    assert (game.mode, game.menu_labels()[game.menu_index]) == ("paused", "난이도 어려움")
    assert (computer.level, computer.final) == ("hard", True)                  # 결승 보정은 그대로 이어진다
    assert game.progress.level == "hard" and saves.last["level"] == "hard"
    press(game, "menu")
    finish_round(game, 0)                                     # 내 첫 사람이 졌다: 같은 컴퓨터(보스)가 다음 판을 맡는다
    assert game.bout.round == 1 and game.opponent is computer
    assert (computer.level, computer.final) == ("hard", True)


def test_practice_dummy_line_cycles(edition):
    game, _ = make(edition)
    practicing(game, "defense")
    assert [f.character.id for f in game.match.fighters] == ["defense", "defense"] and game.match.practice
    assert isinstance(game.opponent, Dummy) and game.opponent.kind == "stand"
    assert game.hud_marks() is None
    press(game, "menu")
    seen = []
    for _ in controllers.KINDS:
        choose(game, labels.MENU_DUMMY)
        seen.append((game.opponent.kind, game.menu_labels()[game.menu_index]))
    assert seen == [("crouch", "상대 앉기"), ("block", "상대 막기"), ("jump", "상대 점프"),
                    ("attack", "상대 번갈아 치기"), ("stand", "상대 가만히")]
    press(game, "menu")
    run(game, 70 * 60)
    assert game.mode == "fight" and game.match.phase != "over"


def test_practice_to_title(edition):
    game, saves = make(edition)
    practicing(game)
    press(game, "menu")
    choose(game, labels.MENU_TO_TITLE)
    assert (game.mode, game.kind, game.match, game.opponent) == ("title", None, None, None)
    assert not saves.calls
    choose(game, labels.TITLE_PRACTICE)
    press(game, "main_heavy")                                 # 고르지 않고 X면 제목으로
    assert game.mode == "title"


def test_free_match_restarts_on_z_after_the_round(edition):
    game, _ = make(edition)
    game.free_match("climate", "defense", "cpu", "easy")
    assert (game.mode, game.kind, game.hud_marks()) == ("fight", "free", None)
    assert [f.character.id for f in game.match.fighters] == ["climate", "defense"]
    assert (game.opponent.level, game.opponent.final) == ("easy", False)
    for _ in range(600):
        if game.match.phase == "fight":
            break
        game.tick()
    first = game.match
    first.fighters[1].health = 0
    game.tick()
    assert first.phase == "over"
    press(game, "main_light")                                 # 마지막 타격에 이어 누른 단추는 다시 시작하지 않는다
    run(game, flow.AGAIN_DELAY - 2)
    press(game, "main_light")
    assert game.match is first
    run(game, 1)
    press(game, "main_light")
    assert game.match is not first and (game.mode, game.match.phase) == ("fight", "intro")
    assert game.opponent.level == "easy"
    again = game.match
    press(game, "menu")
    choose(game, labels.MENU_RESTART)
    assert game.match is not again and game.mode == "fight"
    game.restart()
    assert game.match is not again


def test_free_match_with_an_unknown_character_shows_the_notice(edition, caplog):
    game, _ = make(edition)
    with caplog.at_level(logging.ERROR, logger="app_error"):
        game.free_match("nobody", "climate")
    assert (game.mode, game.notice, game.match) == ("notice", labels.NOTICE_CONTENT, None)
    assert "정부대전 캐릭터가 명단에 없습니다" in caplog.text
    press(game, "main_light")
    assert game.mode == "notice"


def test_escape_keeps_held_directions_through_the_pause(edition):
    game, _ = make(edition)
    game.free_match("climate", "climate")
    game.key_down("right")
    game.key_down("main_light")
    press(game, "menu")
    game.key_up("main_light")
    assert game.mode == "paused"
    press(game, "main_light")                                 # 계속하기
    frame = game.keys.frame(1)
    assert game.mode == "fight" and frame.direction == 6 and not frame.held
    press(game, "menu")
    game.key_up("right")                                      # 멈춘 동안 뗀 방향은 이어 가지 않는다
    press(game, "menu")
    assert game.mode == "fight" and game.keys.frame(1).direction == 5


def test_losing_focus_forgets_everything(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    game.key_down("right")
    game.lose_focus()
    assert game.mode == "paused"
    press(game, "main_light")
    assert game.mode == "fight" and game.keys.frame(1).direction == 5        # 다시 눌러야 한다
    at_title, _ = make(edition)
    at_title.key_down("down")
    at_title.lose_focus()
    assert at_title.mode == "title"
    free, _ = make(edition)
    free.free_match("climate", "climate")
    free.match.fighters[1].health = 0
    for _ in range(300):
        if free.match.phase == "over":
            break
        free.tick()
    free.lose_focus()
    assert free.mode == "fight"                               # 판이 끝난 뒤에는 멈춤 메뉴로 가지 않는다


def test_qt_free_modules_do_not_use_qt_clock_random_or_the_app():
    from ministry_fighter import screens
    for module in (team, tournament, progress, savefile, flow, screens):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                 for alias in node.names}
        names |= {node.module.split(".")[0] for node in ast.walk(tree)
                  if isinstance(node, ast.ImportFrom) and node.module}
        assert not names & {"PySide6", "time", "random", "security", "database"}, module.__name__



# ── 회전마다 무대·연습 방 무대(무대 설계 9절) ──

def with_arenas(edition, regular=("a", "b"), final="cyber", menu="b"):
    """실제 강물 층 그림을 빌린 시험용 무대들(흐름은 식별자와 이름만 쓴다)."""
    import dataclasses
    from ministry_fighter.content import Arena
    layers = edition.arenas["river"].layers
    names = {"a": "에이", "b": "비", "cyber": "사이버"}
    arenas = {ident: Arena(ident, names.get(ident, ident), layers) for ident in (*regular, final) if ident}
    return dataclasses.replace(edition, arenas=arenas, regular_arenas=tuple(regular), final_arena=final,
                               menu_arena=menu)


def test_a_new_tournament_in_the_game_draws_its_arenas(edition):
    import dataclasses
    game, _ = make(dataclasses.replace(with_arenas(edition), bosses={}, boss_lines={}))
    choose(game, labels.TITLE_NEW)
    pick_team(game, "climate", "defense", "budget")
    arenas = game.progress.tournament.arenas
    assert len(arenas) == tournament.TEAM_STAGES == 4 and set(arenas) == {"a", "b"}       # 보스 자료가 없으면 네 판
    bossed, _ = make(with_arenas(edition))                                                # 실제 연도판의 보스 둘
    choose(bossed, labels.TITLE_NEW)
    pick_team(bossed, "climate", "defense", "budget")
    arenas = bossed.progress.tournament.arenas
    assert len(arenas) == 6 and arenas[4:] == ("cyber", "cyber") and set(arenas[:4]) == {"a", "b"}


def test_game_arena_follows_the_tournament_round(edition):
    staged = with_arenas(edition)
    game, _ = make(staged, Progress(tournament=Tournament(MINE, THEIRS, 2, arenas=("a", "b", "b", "a", "cyber"))))
    assert game.arena is None                                  # 제목 화면
    to_fight(game)
    assert game.arena == "b"
    old, _ = make(variants.with_bosses(staged), boss_saved(5))
    to_fight(old)
    assert old.arena == "cyber"                                # 보스 회전은 보스전 무대


def test_practice_menu_cycles_arenas_without_restarting_the_match(edition):
    """검토 초점 5: 무대를 바꿔도 같은 판이다(체력·위치·기력 그대로). 차례는 regular 다음 결승 무대, 처음은 메뉴 무대."""
    game, _ = make(with_arenas(edition))
    practicing(game)
    assert game.arena == "b"
    match = game.match
    match.fighters[0].health, match.fighters[0].meter, match.fighters[0].x = 123, 40, match.fighters[0].x + 5 * 16
    before = (match.fighters[0].health, match.fighters[0].meter, match.fighters[0].x)
    press(game, "menu")
    seen = []
    for _ in range(3):
        choose(game, labels.MENU_ARENA)
        seen.append((game.arena, game.menu_labels()[game.menu_index]))
    assert seen == [("cyber", "무대 사이버"), ("a", "무대 에이"), ("b", "무대 비")]
    assert game.match is match and (match.fighters[0].health, match.fighters[0].meter, match.fighters[0].x) == before


def test_free_matches_take_the_given_or_the_first_arena(edition):
    staged = with_arenas(edition)
    given, _ = make(staged)
    given.free_match("climate", "defense", "stand", arena="cyber")
    assert given.arena == "cyber"
    first, _ = make(staged)
    first.free_match("climate", "defense", "stand")
    assert first.arena == "b"
    real, _ = make(edition)
    real.free_match("climate", "defense", "stand")
    assert real.arena == "sejong"


@pytest.mark.parametrize("stage, arena", [(0, "a"), (4, "cyber")])
def test_the_arena_stays_through_the_two_seconds_after_a_decided_bout(edition, stage, arena):
    """최종 검토 #1(무대): 이긴 겨루기가 정해지면 대회는 바로 다음 회전(결승이면 없음)으로 저장되지만, 판 사이 2초 동안
    화면은 그 겨루기의 무대 그대로다(다음 무대나 임시 배경으로 바뀌지 않는다)."""
    staged = with_arenas(edition)
    game, _ = make(staged, Progress(tournament=Tournament(MINE, THEIRS, stage, arenas=("a", "b", "a", "b", "cyber"))))
    to_fight(game)
    assert game.arena == arena
    knock_out_until_decided(game)
    assert game.mode == "fight" and game.arena == arena
    run(game, 60)
    assert game.mode == "fight" and game.arena == arena


# ── 오프닝(오프닝 설계 7절) ──
from ministry_fighter import opening as opening_data  # noqa: E402


@pytest.fixture(scope="module")
def shipped(edition):
    return opening_data.load_opening(DATA, edition)


def opened(edition, shipped, start: Progress | None = None, **options):
    game, saves = make(edition, start, opening=shipped, play_opening=True, **options)
    game.show(True)
    return game, saves


def skip(game: Game) -> None:
    run(game, flow.SKIP_GUARD)
    press(game, "confirm")


def watch_opening(game: Game) -> None:
    """오프닝을 끝까지 본다: '아무 키나 누르세요'에서 기다리다 키를 누르면 로고가 제목 자리로 간 뒤 다음 화면."""
    run(game, game.opening.length)
    press(game, "confirm")
    run(game, opening_data.LEAVE_TICKS)


def test_opening_waits_at_the_prompt_until_a_key(edition, shipped):
    """사용자 2026-11-20 '아무 키나 누르세요가 너무 짧아, 아무것도 안 눌렀는데 메뉴로 넘어간다': 끝까지 봐도 키를 기다린다."""
    game, _ = opened(edition, shipped)
    start, end = opening_data.prompt_loop(shipped)
    assert start == shipped.scenes[-1] + opening_data.PROMPT_FROM and end == start + 2 * opening_data.PROMPT_BLINK
    run(game, shipped.length + 600)
    assert game.mode == "opening" and start <= game.clock < end


def test_a_key_at_the_prompt_lets_the_logo_glide_then_shows_the_title(edition, shipped):
    game, saves = opened(edition, shipped)
    run(game, shipped.length + 100)
    press(game, "main_light")
    assert game.mode == "opening" and game.clock == opening_data.leave_start(shipped)
    run(game, opening_data.LEAVE_TICKS - 1)
    assert game.mode == "opening"
    run(game, 1)
    assert game.mode == "title" and game.menu_index == 0 and not saves.calls


def test_a_click_at_the_prompt_works_like_a_key(edition, shipped):
    game, _ = opened(edition, shipped)
    run(game, shipped.length)
    game.click()
    assert game.clock == opening_data.leave_start(shipped)
    run(game, opening_data.LEAVE_TICKS)
    assert game.mode == "title"


def test_a_quiet_minute_at_the_prompt_replays_the_opening(edition, shipped):
    """기다리는 화면도 제목처럼 1분 동안 키가 없으면 오프닝을 처음부터(오락실 기다림 화면 문법)."""
    game, _ = opened(edition, shipped)
    start, _ = opening_data.prompt_loop(shipped)
    run(game, start - 1 + flow.IDLE_REPLAY - 1)                    # 시계가 start가 되는 틱부터 1분을 센다
    assert game.mode == "opening" and game.clock >= start
    run(game, 1)
    assert game.mode == "opening" and game.clock == 0


def test_first_show_plays_the_opening_then_the_title(edition, shipped):
    game, saves = opened(edition, shipped)
    assert game.mode == "opening" and game.animating and game.opening is shipped
    watch_opening(game)
    assert game.mode == "title" and game.menu_index == 0 and not saves.calls


@pytest.mark.parametrize("action", ["up", "down", "left", "right", "main_light", "main_heavy", "sub_light",
                                    "sub_heavy", "menu", "confirm"])
def test_any_key_skips_after_the_guard_without_reaching_the_menu(edition, shipped, action):
    game, _ = opened(edition, shipped)
    run(game, flow.SKIP_GUARD - 1)
    press(game, action)
    assert game.mode == "opening"
    run(game, 1)
    press(game, action)
    assert game.mode == "title" and game.pick is None and game.menu_index == 0      # '대회 시작'을 고르지 않는다


def test_click_skips_after_the_guard(edition, shipped):
    game, _ = opened(edition, shipped)
    run(game, flow.SKIP_GUARD - 1)
    game.click()
    assert game.mode == "opening"
    run(game, 1)
    game.click()
    assert game.mode == "title"
    game.click()                                                  # 다른 화면에서는 아무것도 하지 않는다
    assert game.mode == "title" and game.pick is None


def test_title_replays_after_a_quiet_minute(edition, shipped):
    game, _ = opened(edition, shipped)
    skip(game)
    run(game, flow.IDLE_REPLAY - 1)
    press(game, "down")                                           # 키를 누르면 처음부터 다시 센다
    run(game, flow.IDLE_REPLAY - 1)
    assert game.mode == "title"
    run(game, 1)
    assert game.mode == "opening" and game.clock == 0
    skip(game)
    assert game.mode == "title"


def _to_result(game: Game) -> None:
    choose(game, labels.TITLE_CONTINUE)
    run(game, VERSUS_TICKS)
    end_bout(game)
    run(game, RESULT_DELAY)
    assert game.mode == "result"


@pytest.mark.parametrize("where", ["title", "pick", "versus", "result", "opening", "confirm_new"])
def test_hiding_outside_a_bout_replays_the_opening_on_the_next_show(edition, shipped, where):
    game, _ = opened(edition, shipped, saved())
    if where != "opening":
        skip(game)
    if where == "pick":
        choose(game, labels.TITLE_NEW)
        press(game, "down", "main_light")                          # 묻는 화면에서 '예' → 팀 짜기
        press(game, "main_light")
        assert game.mode == "pick" and game.pick.chosen
    elif where == "versus":
        choose(game, labels.TITLE_CONTINUE)
    elif where == "result":
        _to_result(game)
    elif where == "confirm_new":
        choose(game, labels.TITLE_NEW)
    assert game.mode == where
    game.hidden()
    game.show(True)
    assert game.mode == "opening" and game.clock == 0
    watch_opening(game)
    assert game.mode == "title" and game.pick is None and game.kind is None
    assert game.progress.tournament is not None                    # 대회는 저장된 채로 남는다


@pytest.mark.parametrize("where", ["fight", "paused", "movelist"])
def test_hiding_in_a_bout_comes_back_where_it_was(edition, shipped, where):
    game, _ = opened(edition, shipped, saved())
    skip(game)
    to_fight(game)
    if where in ("paused", "movelist"):
        press(game, "menu")
    if where == "movelist":
        choose(game, labels.MENU_MOVES)
    bout = game.bout
    game.lose_focus()                                             # 창이 숨을 때 먼저 부른다(cancel_work)
    game.hidden()
    game.show(True)
    assert game.mode == ("paused" if where == "fight" else where) and game.bout is bout


def test_showing_again_without_hiding_keeps_the_opening_going(edition, shipped):
    game, _ = opened(edition, shipped)
    run(game, 100)
    game.show(True)
    assert game.mode == "opening" and game.clock == 100


def test_motion_off_at_a_later_show_goes_to_the_title(edition, shipped):      # Review Focus 5
    game, _ = opened(edition, shipped)
    skip(game)
    settle_title(game)                                            # 오프닝 뒤 제목도 잠깐 확인 키를 버린다(과제 4)
    press(game, "main_light")
    assert game.mode == "pick"
    game.hidden()
    game.show(False)
    assert game.mode == "title" and game.pick is None
    run(game, flow.IDLE_REPLAY + 1)
    assert game.mode == "title"                                   # 끔이면 다시 틀지 않는다


def test_motion_off_at_the_first_show_starts_at_the_title(edition, shipped):
    game, _ = make(edition, opening=shipped, play_opening=True)
    game.show(False)
    assert game.mode == "title"


def test_skipping_lands_on_a_pending_notice(edition, shipped):                # Review Focus 4
    game, _ = opened(edition, shipped, notice=labels.NOTICE_NEWER)
    assert game.mode == "opening"
    skip(game)
    assert game.mode == "notice" and game.notice == labels.NOTICE_NEWER
    game.hidden()
    game.show(True)
    watch_opening(game)
    assert game.mode == "notice"


def test_without_play_opening_nothing_changes(edition, shipped):
    game, _ = make(edition, opening=shipped)
    game.show(True)
    press(game, "main_light")
    game.hidden()
    game.show(True)
    assert game.mode == "pick"                                    # 지금처럼 숨긴 자리에서 이어진다
    run(game, flow.IDLE_REPLAY + 1)
    assert game.mode == "pick"


def test_play_opening_without_opening_data_shows_the_title(edition):
    game, _ = make(edition, play_opening=True)
    game.show(True)
    assert game.mode == "title"


def test_a_pending_notice_survives_hiding_mid_opening_with_motion_off(edition, shipped):      # 최종 검토 중요 1
    game, _ = opened(edition, shipped, notice=labels.NOTICE_UNREADABLE)
    run(game, 50)
    game.hidden()
    game.show(False)
    assert game.mode == "notice" and game.notice == labels.NOTICE_UNREADABLE


def test_a_pending_notice_shows_first_when_motion_is_off_from_the_start(edition, shipped):
    game, _ = make(edition, opening=shipped, play_opening=True, notice=labels.NOTICE_NEWER)
    game.show(False)
    assert game.mode == "notice"


# ── 진화 보스(진화 보스 설계 5·7절): 보스 회전 ──

def test_a_boss_round_uses_the_boss_computer_and_keeps_boss_damage(edition):
    """6회전: 상대는 보스 혼자, 컴퓨터는 결승 보정, 보스는 판을 이겨도 체력을 되찾지 않는다."""
    game, _ = make(variants.with_bosses(edition), boss_saved(5))
    to_fight(game)
    assert (game.bout.teams[1], game.opponent.final) == (("boss_finance",), True)
    game.match.fighters[1].health = 300
    finish_round(game, 0)                                     # 내 첫 사람이 졌다: 보스는 600 중 300 그대로
    assert (game.bout.round, game.match.fighters[1].health) == (1, 300)
    plain, _ = make(variants.with_bosses(edition), boss_saved(4))
    to_fight(plain)
    assert (len(plain.bout.teams[1]), plain.opponent.final) == (3, False)


def test_bosses_come_even_when_their_base_is_on_my_team(edition):
    """검토 초점 5: 내 팀에 재경부가 있어도 6회전은 재경부·진화다. 두 사람은 다른 캐릭터이고 이름도 갈린다."""
    game, _ = make(variants.with_bosses(edition), boss_saved(5, mine=("finance", "budget", "climate")))
    to_fight(game)
    left, right = (fighter.character for fighter in game.match.fighters)
    assert (left.id, right.id) == ("finance", "boss_finance") and left is not right
    assert (labels.fighter_name(left), labels.fighter_name(right)) == ("재경부", "재경부 · 진화")


# ── 진화 보스(진화 보스 설계 9절): 우승하면 연습에서 보스가 열린다 ──

@pytest.mark.parametrize("level", ["easy", "hard"])
def test_first_championship_opens_the_bosses_once(edition, level):
    """7회전을 처음 이기면 보스 열림을 저장하고, 우승 화면 다음에 한 번 알린다(난이도 무관). 두 번째 우승에는 알림이 없다."""
    game, saves = make(variants.with_bosses(edition), Progress(level, tournament=boss_saved(6).tournament))
    to_fight(game)
    end_bout(game)
    assert game.mode == "champion" and game.progress.bosses_open and saves.last["bosses_open"] is True
    assert saves.last["unlock_notice"] is True                       # 알림을 보이기 전에 닫아도 남는다(엔딩 설계 7.4)
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert game.mode == "unlocked"
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert (game.mode, game.kind) == ("title", None) and saves.last["unlock_notice"] is False
    again, _ = make(variants.with_bosses(edition), Progress(level, bosses_open=True,
                                                             tournament=boss_saved(6).tournament))
    to_fight(again)
    end_bout(again)
    run(again, RESULT_DELAY)
    press(again, "main_light")
    assert again.mode == "title"


def test_a_tournament_without_bosses_opens_nothing(edition):
    """보스 자료가 없는 연도판의 다섯 판 우승은 보스를 열지 않는다(나중에 들어온 보스를 이기지 않고 열지 않게)."""
    game, _ = make(edition, saved(4))
    to_fight(game)
    end_bout(game)
    assert game.mode == "champion" and not game.progress.bosses_open


def test_a_full_twenty_board_wraps_and_puts_bosses_on_the_fifth_row(edition):
    """검토 초점 5(5묶음): 스무 명이 다 찬 팀 짜기 판은 5×4 스무 칸이고 커서가 모든 칸을 돌며 마지막 줄에서 ↓는 그대로다.
    보스가 열린 연습판은 스물두 칸이고 보스 둘이 다섯째 줄(21·22번째)이다."""
    bossed = variants.with_bosses(edition)
    roster = tuple(bossed.characters)
    assert len(roster) == 20
    game, _ = make(bossed, Progress(home=ANSWERED))
    choose(game, labels.TITLE_NEW)
    assert game.pick.entries == roster
    seen, cursor = set(), 0
    for _ in range(20):
        seen.add(cursor)
        cursor = flow._grid_move(cursor, len(roster), "right")
    assert seen == set(range(20)) and cursor == 0
    assert all(flow._grid_move(cell, 20, "down") == cell for cell in range(15, 20))
    game, _ = make(bossed, Progress(bosses_open=True))
    choose(game, labels.TITLE_PRACTICE)
    assert game.pick.entries == roster + ("boss_finance", "boss_budget")
    assert [game.pick.entries.index(boss) // flow.PICK_COLUMNS for boss in ("boss_finance", "boss_budget")] == [4, 4]
    assert flow._grid_move(15, 22, "down") == 20 and flow._grid_move(17, 22, "down") == 17


def test_bosses_appear_only_in_practice_after_opening(edition):
    """연습 고르기에만 보스 둘이 붙는다(명단 뒤 칸 20·21). 팀 짜기는 언제나 명단만. 보스를 고르면 보스 대 보스 연습 방."""
    bossed = variants.with_bosses(edition)
    roster = tuple(bossed.characters)
    for opened, extra in ((False, ()), (True, ("boss_finance", "boss_budget"))):
        game, _ = make(bossed, Progress(home=ANSWERED, bosses_open=opened))
        choose(game, labels.TITLE_PRACTICE)
        assert game.pick.entries == roster + extra
        press(game, "main_heavy")
        choose(game, labels.TITLE_NEW)
        assert game.pick.entries == roster
    game, _ = make(bossed, Progress(bosses_open=True))
    choose(game, labels.TITLE_PRACTICE)
    game.pick.cursor = len(roster) + 1
    press(game, "main_light", "main_light")
    assert [fighter.character.id for fighter in game.match.fighters] == ["boss_budget", "boss_budget"]


# ── 진화 장면(진화 보스 설계 8절, 계획 과제 7) ──

from ministry_fighter import evolution  # noqa: E402


def won_round(game: Game) -> Game:
    """제목에서 저장된 대회를 이어 겨루고 이긴 결과 화면에서 Z."""
    to_fight(game)
    end_bout(game)
    assert game.mode == "result" and game.result == "win"
    run(game, RESULT_DELAY)
    press(game, "main_light")
    return game


def test_evolution_follows_a_win_into_a_boss_round(edition):
    game = won_round(make(edition, boss_saved(4))[0])
    assert (game.mode, game.evolving) == ("evolve", "boss_finance")
    run(game, evolution.LENGTH - 1)
    assert game.mode == "evolve"
    run(game, 1)
    assert (game.mode, game.evolving) == ("versus", None)
    last = won_round(make(edition, boss_saved(5))[0])
    assert (last.mode, last.evolving) == ("evolve", "boss_budget")
    plain = won_round(make(edition, boss_saved(3))[0])
    assert (plain.mode, plain.evolving) == ("versus", None)              # 5회전 앞은 보통 대진 소개


def test_old_save_evolves_after_the_fifth_round(edition):
    """4판 대회 설계 5.2: 2026-11-26 전의 다섯 판 저장(THEIRS 다섯)은 5회전을 이기면 진화 장면, 새 대회 모양(세 명 팀 넷)은
    4회전을 이기면 진화 장면이다. 회전 이름도 그 대회의 세 명 팀 수를 따른다."""
    old = won_round(make(edition, boss_saved(4))[0])
    assert (old.mode, old.evolving) == ("evolve", "boss_finance")
    four = Progress(home=ANSWERED, tournament=Tournament(MINE, THEIRS[:4] + BOSS_ROUNDS, 3))
    new = won_round(make(edition, four)[0])
    assert (new.mode, new.evolving) == ("evolve", "boss_finance")
    assert new.stage_name(new.progress.tournament) == "중간 보스"
    early = won_round(make(edition, Progress(home=ANSWERED, tournament=Tournament(MINE, THEIRS[:4] + BOSS_ROUNDS, 2)))[0])
    assert (early.mode, early.evolving) == ("versus", None)
    assert early.stage_name(early.progress.tournament) == "4회전"


def test_no_evolution_on_retry_or_continue(edition):
    game, _ = make(edition, boss_saved(5))
    choose(game, labels.TITLE_CONTINUE)
    assert game.mode == "versus"                                         # 저장에서 보스 회전을 이어 하면 바로
    run(game, VERSUS_TICKS)
    end_bout(game, loser=(0,))
    assert game.result == "loss"
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_RETRY)
    assert (game.mode, game.evolving) == ("versus", None)               # 보스에게 지고 다시 겨루면 바로


def test_evolution_skips_on_a_key_after_the_guard(edition):
    game = won_round(make(edition, boss_saved(4))[0])
    run(game, flow.SKIP_GUARD - 1)
    press(game, "main_light")
    assert game.mode == "evolve"                                         # 결과 화면을 넘긴 키가 장면을 건너뛰지 않게
    run(game, 1)
    press(game, "left")
    assert game.mode == "versus"


def test_evolution_without_motion_is_a_still_frame(edition):
    from ministry_fighter import screens
    game, _ = make(edition, boss_saved(4))
    game.show(False)                                                     # Windows '애니메이션 효과' 끔
    won_round(game)
    layers = screens.layers(game)
    pictures = [item.name for layout in layers for item in layout.pictures]
    found = [text.text for layout in layers for text in layout.texts]
    assert "art:boss_finance" in pictures and "art:finance" not in pictures and "burst" not in pictures
    assert {"중간 보스 · 재경부 · 진화", edition.boss_lines["boss_finance"]} <= set(found)
    assert not [box for layout in layers for box in layout.boxes if box.color == screens.WHITE]   # 번쩍 없음
    run(game, evolution.STILL - 1)
    assert game.mode == "evolve" and screens.layers(game) == layers                               # 멈춘 화면
    run(game, 1)
    assert game.mode == "versus"
    keyed, _ = make(edition, boss_saved(4))
    keyed.show(False)
    won_round(keyed)
    run(keyed, flow.SKIP_GUARD)
    press(keyed, "main_light")
    assert keyed.mode == "versus"


def test_hiding_during_evolution_continues_at_the_boss_round(edition):
    from ministry_fighter import opening
    shipped = opening.load_opening(DATA, edition)
    game, saves = make(edition, boss_saved(4), opening=shipped, play_opening=True)
    game.show(True)
    run(game, flow.SKIP_GUARD)
    game.click()
    won_round(game)
    run(game, 100)
    assert game.mode == "evolve"
    game.hidden()
    game.show(True)
    assert (game.mode, game.evolving) == ("opening", None)
    run(game, flow.SKIP_GUARD)
    game.click()
    assert game.mode == "title" and game.menu_labels()[0] == f"{labels.TITLE_CONTINUE} · 중간 보스"
    saved = game.progress.tournament
    assert saved.is_boss and saved.stage == 5 and saves.calls                # 보스 회전 그대로 저장돼 있다
    choose(game, labels.TITLE_CONTINUE)
    assert (game.mode, game.evolving) == ("versus", None)


# ── 엔딩(엔딩 설계 7절, 엔딩 계획 과제 7) ──
from ministry_fighter import ending as ending_data  # noqa: E402


@pytest.fixture(scope="module")
def shipped_ending(edition, shipped):
    return ending_data.load_ending(DATA, edition, shipped.roll_call)


def ending_game(edition, shipped_ending, start: Progress | None = None, **options):
    """최종 보스(7회전)를 앞둔 저장, 엔딩 자료가 있는 게임(내 팀 기후부·국방부·기후부, 주장 기후부)."""
    return make(variants.with_bosses(edition), start if start is not None else boss_saved(6), ending=shipped_ending,
                **options)


def win_final(game: Game) -> None:
    to_fight(game)
    end_bout(game)


def leave_ending(game: Game) -> None:
    """엔딩에서 Esc → 묻는 창에서 '건너뛰기'를 고른다(손질 다섯 설계 10절)."""
    press(game, "menu", "right", "main_light")


def test_skipping_during_the_teaser_lets_music_go_on(edition, shipped_ending):
    """크레딧 중간 2027 예고 도중 Esc로 건너뛰면 일시정지가 남지 않는다(계획 2026-11-19 Review Focus 1)."""
    from ministry_fighter import cues
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, shipped_ending.teaser_span()[0] + 100)
    assert game.mode == "ending" and cues.ducked(game)
    leave_ending(game)
    assert game.mode == "champion" and not cues.ducked(game)


def test_hiding_during_the_teaser_lets_music_go_on(edition, shipped, shipped_ending):
    """예고 도중 창을 숨겼다가 다시 열면 오프닝부터라 일시정지가 남지 않는다(계획 2026-11-19 Review Focus 2)."""
    from ministry_fighter import cues
    game, _ = ending_game(edition, shipped_ending, opening=shipped, play_opening=True)
    win_final(game)
    run(game, shipped_ending.teaser_span()[0] + 100)
    assert game.mode == "ending" and cues.ducked(game)
    game.hidden()
    game.show(True)
    assert game.mode != "ending" and not cues.ducked(game)


def test_beating_the_final_boss_plays_the_ending_then_the_champion(edition, shipped_ending):
    game, saves = ending_game(edition, shipped_ending)
    win_final(game)
    assert game.mode == "ending" and game.ending_captain == "climate"
    assert saves.last["endings"] == ["climate"] and saves.last["tournament"] is None
    run(game, shipped_ending.length - 1)
    assert game.mode == "ending"
    run(game, 1)
    assert game.mode == "champion" and game.champion_team == MINE


def test_the_ending_is_recorded_once_per_captain(edition, shipped_ending):
    start = Progress(endings=("climate",), bosses_open=True, tournament=boss_saved(6).tournament)
    game, saves = ending_game(edition, shipped_ending, start)
    win_final(game)
    assert game.mode == "ending" and saves.last["endings"] == ["climate"]


def test_only_escape_skips_the_ending_after_one_second(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, 30)
    press(game, "menu")                                           # 1초 전 Esc는 받지 않는다
    assert game.mode == "ending" and not game.skip_hint
    run(game, 70)
    press(game, "main_light", "main_heavy", "confirm")
    assert game.mode == "ending" and game.skip_hint              # 다른 키는 안내만
    run(game, flow.SKIP_HINT_TICKS)
    assert not game.skip_hint
    leave_ending(game)                                           # Esc는 묻고, 건너뛰기를 고르면 나간다
    assert game.mode == "champion"


def test_attack_keys_held_through_the_ko_do_not_skip_the_ending(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    to_fight(game)
    game.key_down("main_light")                                  # 마지막 타격 내내 누르고 있다
    end_bout(game)
    run(game, 120)
    assert game.mode == "ending"


# ── 엔딩 Esc 확인(손질 다섯 설계 10절, 2026-11-25) ──
def test_escape_in_the_ending_asks_first(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, flow.ENDING_SKIP_GUARD)
    press(game, "menu")
    assert game.mode == "ending" and game.ending_asking and game.menu_index == 0


def test_escape_before_the_guard_does_not_ask(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, 30)
    press(game, "menu")
    assert game.mode == "ending" and not game.ending_asking


def test_asking_stops_the_ending_clock(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, 200)
    press(game, "menu")
    clock = game.clock
    run(game, 100)
    assert game.clock == clock and game.mode == "ending"


@pytest.mark.parametrize("answer", [("main_light",), ("confirm",), ("menu",), ("main_heavy",)])
def test_keep_watching_resumes_where_it_stopped(edition, shipped_ending, answer):
    """계속 보기(기본 커서)를 고르거나 Esc·뒤로를 한 번 더 누르면 멈춘 자리에서 이어 본다(Esc 두 번으로 나가지 않는다)."""
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, 200)
    press(game, "menu")
    clock = game.clock
    press(game, *answer)
    assert game.mode == "ending" and not game.ending_asking
    run(game, 1)
    assert game.clock == clock + 1


def test_moving_the_cursor_flips_between_the_two_choices(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, 200)
    press(game, "menu", "right")
    assert game.menu_index == 1
    press(game, "left")
    assert game.menu_index == 0


def test_choosing_skip_leaves_like_before(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, 200)
    leave_ending(game)
    assert game.mode == "champion" and not game.ending_asking


def test_choosing_skip_in_a_gallery_replay_goes_back_to_the_gallery(edition, shipped_ending):
    game, _ = ending_game(edition, shipped_ending)
    game.preview_ending("climate")
    run(game, 200)
    leave_ending(game)
    assert game.mode == "endings"


def test_asking_during_the_teaser_keeps_the_teaser_clock(edition, shipped, shipped_ending):
    """예고 도중 묻고 한참 뒤 계속 보면 예고 시간표·크레딧 줄이 묻기 전 틱 그대로다(Review Focus 4)."""
    from ministry_fighter import ending_scenes
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, shipped_ending.teaser_span()[0] + 200)
    clock = game.clock
    before = ending_scenes.scene(shipped_ending, edition, "climate", clock, True, sizes=shipped.sizes)
    press(game, "menu")
    run(game, 300)
    press(game, "main_light")
    assert game.clock == clock
    after = ending_scenes.scene(shipped_ending, edition, "climate", game.clock, True, sizes=shipped.sizes)
    assert after == before


def test_hiding_while_asking_drops_the_ending(edition, shipped, shipped_ending):
    """묻는 창이 떠 있어도 숨기면 지금 규칙대로 엔딩은 버려지고 묻는 상태도 남지 않는다(설계 10절)."""
    game, _ = ending_game(edition, shipped_ending, opening=shipped, play_opening=True)
    win_final(game)
    run(game, 200)
    press(game, "menu")
    game.hidden()
    game.show(True)
    assert game.mode == "opening" and not game.ending_asking


def test_hiding_during_the_ending_brings_the_notice_after_the_opening(edition, shipped, shipped_ending):
    game, saves = opened(variants.with_bosses(edition), shipped, boss_saved(6), ending=shipped_ending)
    skip(game)
    win_final(game)
    assert game.mode == "ending" and saves.last["unlock_notice"] is True
    game.hidden()
    game.show(True)
    assert game.mode == "opening"
    watch_opening(game)
    assert game.mode == "unlocked"
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert game.mode == "title" and saves.last["unlock_notice"] is False and "climate" in saves.last["endings"]


def test_the_notice_survives_a_restart(edition, shipped, shipped_ending):
    game, _ = opened(variants.with_bosses(edition), shipped, Progress(bosses_open=True, unlock_notice=True),
                     ending=shipped_ending)
    assert game.mode == "opening"
    watch_opening(game)
    assert game.mode == "unlocked"


def test_a_second_win_shows_no_stale_notice(edition, shipped_ending):
    game, saves = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, shipped_ending.length)
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert game.mode == "unlocked"
    run(game, RESULT_DELAY)
    press(game, "main_light")
    assert game.mode == "title"
    again, _ = ending_game(edition, shipped_ending, Progress(endings=tuple(saves.last["endings"]), bosses_open=True,
                                                             unlock_notice=saves.last["unlock_notice"],
                                                             tournament=boss_saved(6).tournament))
    win_final(again)
    assert again.mode == "ending"
    run(again, shipped_ending.length + RESULT_DELAY)
    press(again, "main_light")
    assert again.mode == "title"


def test_without_ending_data_the_champion_comes_straight(edition):
    game, saves = make(variants.with_bosses(edition), boss_saved(6))
    win_final(game)
    assert game.mode == "champion" and game.ending_captain is None and saves.last["endings"] == []


def test_five_round_tournaments_skip_the_ending(edition, shipped_ending):
    game, saves = make(edition, saved(4), ending=shipped_ending)
    win_final(game)
    assert game.mode == "champion" and saves.last["endings"] == []


def test_the_ending_plays_with_motion_off(edition, shipped, shipped_ending):
    game, _ = make(variants.with_bosses(edition), boss_saved(6), ending=shipped_ending, opening=shipped,
                   play_opening=True)
    game.show(False)
    assert game.mode == "title"
    win_final(game)
    assert game.mode == "ending" and not game.motion
    run(game, shipped_ending.length - 1)
    assert game.mode == "ending"
    run(game, 1)
    assert game.mode == "champion"


# ── 엔딩 모음(엔딩 설계 7.5, 엔딩 계획 과제 9) ──

def to_gallery(game: Game) -> None:
    choose(game, labels.TITLE_ENDINGS)
    assert game.mode == "endings"


def gallery_to(game: Game, index: int) -> None:
    for _ in range(len(game.gallery_entries())):
        if game.gallery_cursor == index:
            return
        press(game, "right")
    assert game.gallery_cursor == index


def test_the_title_lists_endings_only_with_ending_data(edition, shipped_ending):
    plain, _ = make(edition)
    assert labels.TITLE_ENDINGS not in plain.menu_labels()
    game, _ = make(edition, ending=shipped_ending)
    assert game.menu_labels() == [labels.TITLE_NEW, labels.TITLE_PRACTICE, labels.TITLE_ENDINGS, "난이도 보통",
                                  labels.MENU_SETTINGS]


def test_gallery_counts_only_known_seen_endings(edition, shipped_ending):
    """저장에 다음 판의 식별자가 있어도 열리고, 세는 것은 지금 명단·엔딩 자료에 있는 엔딩뿐이다(검토 초점 5)."""
    game, _ = make(edition, Progress(endings=("climate", "future_ministry")), ending=shipped_ending)
    to_gallery(game)
    entries = game.gallery_entries()
    assert entries == tuple(edition.characters) + (None,) * (20 - len(edition.characters))      # 스무 명이면 빈 칸 없음
    assert game.seen_endings() == ("climate",)


def test_confirming_a_seen_ending_replays_it_and_returns(edition, shipped_ending):
    game, saves = make(edition, Progress(endings=("defense",)), ending=shipped_ending)
    to_gallery(game)
    seat = tuple(edition.characters).index("defense")            # 명단 순서(정부조직법)의 국방부 칸
    gallery_to(game, seat)
    calls = len(saves.calls)
    press(game, "main_light")
    assert (game.mode, game.ending_captain) == ("ending", "defense")
    run(game, shipped_ending.length)
    assert (game.mode, game.gallery_cursor) == ("endings", seat)
    press(game, "main_light")
    run(game, flow.ENDING_SKIP_GUARD)
    leave_ending(game)                                            # Esc로 건너뛰어도 엔딩 모음으로
    assert (game.mode, game.gallery_cursor) == ("endings", seat)
    assert len(saves.calls) == calls                              # 다시 보기는 저장하지 않는다


def test_unseen_cells_do_nothing(edition, shipped_ending):
    game, _ = make(edition, Progress(endings=("defense",)), ending=shipped_ending)
    to_gallery(game)
    press(game, "main_light")                                     # 첫 칸 기획처(아직 못 봄)
    assert game.mode == "endings"
    gallery_to(game, 19)                                          # 마지막 칸(아직 못 봄)
    press(game, "main_light", "confirm")
    assert game.mode == "endings"


def test_back_leaves_the_gallery_for_the_title(edition, shipped_ending):
    game, _ = make(edition, ending=shipped_ending)
    to_gallery(game)
    press(game, "down", "right")
    assert game.gallery_cursor == 6                               # 위아래는 한 줄(다섯 칸)씩
    press(game, "main_heavy")
    assert game.mode == "title"


def test_a_real_ending_after_a_replay_still_goes_to_the_champion(edition, shipped, shipped_ending):
    """엔딩 모음에서 보다가 창을 숨겼다 열어도, 다음 우승의 엔딩은 우승 화면으로 간다."""
    game, _ = opened(variants.with_bosses(edition), shipped,
                     Progress(endings=("climate",), bosses_open=True, tournament=boss_saved(6).tournament),
                     ending=shipped_ending)
    skip(game)
    to_gallery(game)
    gallery_to(game, tuple(edition.characters).index("climate"))
    press(game, "main_light")
    assert game.mode == "ending"
    game.hidden()
    game.show(True)
    skip(game)
    win_final(game)
    run(game, shipped_ending.length)
    assert game.mode == "champion"


def test_the_skip_hint_does_not_carry_into_the_next_ending(edition, shipped_ending):
    """엔딩 끝 무렵 누른 키의 안내는 그 엔딩이 끝나면 사라진다: 엔딩 모음에서 다시 튼 다음 엔딩은 안내 없이 시작한다."""
    game, _ = ending_game(edition, shipped_ending)
    win_final(game)
    run(game, shipped_ending.length - 10 - game.clock)
    press(game, "main_light")
    assert game.skip_hint
    run(game, 20)
    assert game.mode == "champion"
    game.preview_ending("defense")
    assert game.mode == "ending" and not game.skip_hint


def test_backing_out_of_reorder_returns_to_the_reorder_line_after_boss_losses(edition):
    """최종 검토 중요 1(5단계 ②): 보스에게 두 번 져 '난이도 낮추기' 줄이 낀 결과 화면에서 순서 바꾸기 → X로 나오면
    커서가 '순서 바꾸기'에 돌아온다(예전 자리 번호 1이면 '난이도 낮추기'에 놓여 Z 한 번에 난이도가 내려가 저장됐다)."""
    game, saves = make(variants.with_bosses(edition), boss_saved(5))
    lose_again(game)
    lose_again(game)
    choose(game, labels.RESULT_REORDER)
    assert (game.mode, game.pick.purpose) == ("pick", "order")
    press(game, "menu")
    assert game.mode == "result" and game.menu_labels()[game.menu_index] == labels.RESULT_REORDER
    plain, _ = make(edition, saved())
    lose_again(plain)
    choose(plain, labels.RESULT_REORDER)
    press(plain, "menu")
    assert plain.menu_labels()[plain.menu_index] == labels.RESULT_REORDER


# 최종 검토 C1(2026-11-18): 읽지 못한 저장 안내(와 그 앞 오프닝)에서 M을 눌러도 확인 전에는 아무것도 쓰지 않는다
@pytest.mark.parametrize("keeps", [True, False])
def test_m_on_an_unreadable_save_notice_writes_nothing(edition, keeps):
    saves = Saves()
    game = Game(edition, notice=labels.NOTICE_UNREADABLE, save=saves, on_fresh=lambda: keeps)
    press(game, "music")
    assert game.progress.music is False and not game.save_now() and saves.calls == []
    press(game, "main_light")                                   # 확인: 옮기고 새로 시작(또는 옮기지 못함 안내)
    if keeps:
        assert game.mode == "title" and game.progress.music is False   # 끈 음악은 새로 시작해도 그대로
    else:
        assert game.notice == labels.NOTICE_KEEP_FAILED
        press(game, "music")
        game.save_now()
    assert saves.calls == []


def test_new_start_keeps_sfx_off(edition):
    """읽지 못한 저장 안내에서 새로 시작해도 끈 효과음은 그대로(끈 음악과 같다, 효과음 설계 4.1절)."""
    game = Game(edition, Progress(music=False, sfx=False), notice=labels.NOTICE_UNREADABLE, save=Saves(),
                on_fresh=lambda: True)
    press(game, "main_light")
    assert game.mode == "title" and game.progress.music is False and game.progress.sfx is False





# ── 휴대폰 [기술]·[초필살](2026-11-18 빠르기·휴대폰 단추 설계 3.2) ──
def _ready(game: Game) -> None:
    me = game.match.fighters[0]
    for _ in range(600):
        if game.match.phase == "fight" and me.actionable() and not game.match.projectiles:
            return
        game.tick()
    raise AssertionError("움직일 수 있게 되지 않았다")


def _skill(game: Game, kind: str, lever: str | None = None) -> str | None:
    """레버(lever 키)를 쥔 채 단추를 누르고 한 틱 뒤 내 동작 이름."""
    _ready(game)
    if lever is not None:
        game.key_down(lever)
    game.skill(kind)
    game.tick()
    if lever is not None:
        game.key_up(lever)
    move = game.match.fighters[0].move
    return move.name if move is not None else None


def test_the_skill_button_picks_the_special_from_the_lever(edition):
    game, _ = make(edition)
    practicing(game, "climate")
    commands = edition.characters["climate"].commands
    assert _skill(game, "special") == commands["qcf"]["heavy"]                    # 중립: ↓↘→
    assert _skill(game, "special", "left") == commands["qcb"]["heavy"]            # 뒤: ↓↙←
    assert _skill(game, "special", "down") == commands["charge_up"]["heavy"]      # 아래: ↓↑(모으지 않아도)


def test_the_super_button_needs_a_full_meter(edition):
    game, _ = make(edition)
    practicing(game, "climate")
    _ready(game)
    me = game.match.fighters[0]
    me.meter = 50
    assert _skill(game, "super") is None and me.meter == 50                       # 모자라면 아무것도 하지 않는다
    me.meter = 100
    assert _skill(game, "super") == "super"


def test_skill_buttons_do_nothing_outside_a_fight(edition):
    game, _ = make(edition)
    game.skill("special")
    game.skill("super")
    assert game.mode == "title" and game.keys.frame(1).shortcut is None
    practicing(game, "climate")
    _ready(game)
    press(game, "menu")
    game.skill("special")
    assert game.mode == "paused" and game.keys.frame(1).shortcut is None


def test_skill_buttons_never_leak_into_normal_attacks(edition):
    """기술을 낼 수 없을 때(탄이 아직 화면에 있다, 공중이다) 휴대폰 단추는 강 공격·공중 공격이 되지 않고 버린다(검토 2026-11-18)."""
    game, _ = make(edition)
    practicing(game, "climate")
    _ready(game)
    me, dummy = game.match.fighters
    me.x, dummy.x = 50 * 16, 236 * 16                      # 탄이 오래 날아가게 멀리(도트 × SUB)
    game.skill("special")                                  # ↓↘→ 탄
    game.tick()
    for _ in range(80):                                    # 탄이 화면에 남은 채 움직일 수 있게 될 때까지
        if me.actionable() and game.match.projectiles:
            break
        game.tick()
    assert me.actionable() and game.match.projectiles
    me.meter = 100
    for kind in ("super", "special"):                       # 기후부 초필살기·↓↘→는 탄이라 지금은 못 낸다
        game.skill(kind)
        game.tick()
        assert me.move is None and me.meter == 100, kind
    _ready(game)
    game.key_down("up")
    for _ in range(10):
        game.tick()
    game.key_up("up")
    assert me.state == "air"
    game.skill("special")
    game.tick()
    assert me.move is None                                   # 공중 기본기가 나가지 않는다


def test_skill_buttons_are_ignored_while_the_computer_plays_for_me(edition):
    game = Game(edition, Progress(home=ANSWERED), dice=SeededDice(7), autoplay=Cpu("easy", SeededDice(11)))
    practicing(game, "climate")
    _ready(game)
    game.skill("special")
    assert game.keys.frame(1).shortcut is None


def test_skill_buttons_work_in_a_tournament_bout(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    _ready(game)
    me = game.match.fighters[0]
    game.skill("special")
    game.tick()
    assert me.move is not None and me.move.name == me.character.commands["qcf"]["heavy"]


# ── 기술표 C안(2026-11-20): 커서·시범 시계·애니메이션 효과 ──

def _in_movelist(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    press(game, "menu")
    choose(game, labels.MENU_MOVES)
    assert game.mode == "movelist"
    return game


def test_movelist_opens_on_the_first_special(edition):
    game = _in_movelist(edition)
    assert (game.movelist_cursor, game.movelist_clock) == (1, 0)
    assert game.move_list() == movelist.entries(edition.characters["climate"])


def test_movelist_up_down_wraps_and_resets_the_demo(edition):
    game = _in_movelist(edition)
    rows = len(game.move_list())                 # 기후부는 올려치기 줄까지 다섯(콤보 설계 11.5절)
    assert rows == 5
    seen = []
    for _ in range(rows):
        run(game, 7)
        press(game, "down")
        seen.append((game.movelist_cursor, game.movelist_clock))
    assert seen == [(2, 0), (3, 0), (4, 0), (5, 0), (0, 0)]
    press(game, "up")
    assert game.movelist_cursor == rows
    run(game, 5)
    for action in ("left", "right", "sub_light", "sub_heavy"):
        press(game, action)
    assert (game.mode, game.movelist_cursor, game.movelist_clock) == ("movelist", rows, 5)


@pytest.mark.parametrize("action", ["main_light", "main_heavy", "menu"])
def test_movelist_back_keys_return_to_pause(edition, action):
    game = _in_movelist(edition)
    press(game, action)
    assert game.mode == "paused"


def test_movelist_animates_at_fight_speed_when_motion_is_on(edition):
    game = _in_movelist(edition)
    game.show(True)
    assert game.animating and game.tick_rate == flow.FIGHT_TICK_RATE
    run(game, 10)
    assert game.movelist_clock == 10


def test_movelist_ticks_never_move_the_match(edition):
    """검토 초점 2: 오래 멈췄다 와서 한꺼번에 돌아도 판·시계는 그대로이고 시범 시계만 돈다."""
    game = _in_movelist(edition)
    match = game.match
    before = (match.tick, game.clock, [(f.health, f.x, f.y, f.meter) for f in match.fighters])
    run(game, 300)
    assert (match.tick, game.clock, [(f.health, f.x, f.y, f.meter) for f in match.fighters]) == before
    assert game.movelist_clock == 300


def test_movelist_stops_when_motion_turns_off(edition):
    """검토 초점 1: 기술표에서 애니메이션 효과를 끄고 다시 보이면 멈춘 시범(창 타이머가 선다)."""
    game = _in_movelist(edition)
    run(game, 4)
    game.show(False)
    assert not game.animating and game.movelist_clock == 0
    run(game, 10)
    assert game.movelist_clock == 0


def test_hiding_in_movelist_keeps_the_cursor_and_restarts_the_demo(edition):
    game = _in_movelist(edition)
    press(game, "down", "down")
    run(game, 10)
    game.lose_focus()
    game.hidden()
    game.show(True)
    assert (game.mode, game.movelist_cursor, game.movelist_clock) == ("movelist", 3, 0)


# ── 효과음 모으기(효과음 설계 4.4절): 흐름이 진행한 판의 소리를 모아 take_sounds가 꺼낸다 ──
def _noisy_steps(monkeypatch) -> None:
    """판이 틱마다 막는 소리를 하나씩 적게 한다(규칙은 그대로)."""
    from ministry_fighter import match as match_module
    original = match_module.Match.step

    def noisy(self, left, right):
        original(self, left, right)
        self.sounds.append("block")
    monkeypatch.setattr(match_module.Match, "step", noisy)


@pytest.mark.parametrize("kind", ["tour", "free"])
def test_take_sounds_returns_and_clears(edition, monkeypatch, kind):
    _noisy_steps(monkeypatch)
    game, _ = make(edition, saved())
    if kind == "tour":
        to_fight(game)
    else:
        game.free_match("climate", "defense")
    game.take_sounds()
    run(game, 3)
    assert game.take_sounds() == ["block"] * 3 and game.take_sounds() == []


def test_take_sounds_keeps_only_the_latest(edition, monkeypatch):
    """꺼내지 않으면(효과음 끔·창이 숨음) 최근 SOUND_KEEP개만 남는다(검토 초점 2)."""
    _noisy_steps(monkeypatch)
    game, _ = make(edition, saved())
    to_fight(game)
    run(game, 40)
    assert flow.SOUND_KEEP == 16 and game.take_sounds() == ["block"] * 16


def test_no_sounds_outside_a_fight(edition):
    game, _ = make(edition)
    run(game, 30)
    assert game.take_sounds() == []


# ── 맞수 연출이 대회 겨루기에만(손질 다섯 설계 6.2절, 2026-11-25) ──
RIVAL_MINE = ("climate", "defense", "budget")


def rival_saved() -> Progress:
    return Progress(home=ANSWERED, tournament=Tournament(RIVAL_MINE, (("industry", "labor", "sme"),) + THEIRS[1:], 0))


def test_tournament_bouts_get_the_rivals(edition):
    game, _ = make(edition, rival_saved())
    to_fight(game)
    show = game.bout.match.prelude
    assert show is not None and show.kind == "rival" and show.speakers[0][0] == 0      # 기후부(왼쪽)가 먼저


def test_no_rival_prelude_in_practice_or_free_match(edition):
    game, _ = make(edition)
    game.free_match("climate", "industry")
    assert game.match.prelude is None
    game._practice("climate")
    assert game.match.prelude is None


def test_pause_during_prelude_resumes_at_the_same_tick(edition):
    """앞 연출 도중 Esc로 멈췄다 돌아오면 같은 틱에서 이어 가고 그동안 아무도 맞거나 움직이지 않는다(Review Focus 1)."""
    game, _ = make(edition, rival_saved())
    to_fight(game)
    run(game, 40)
    match = game.bout.match
    seen = (match.prelude_tick, [f.x for f in match.fighters], [f.health for f in match.fighters])
    press(game, "menu")
    assert game.mode == "paused"
    run(game, 60)
    press(game, "menu")                                              # 계속하기
    assert game.mode == "fight" and game.bout.match is match
    assert (match.prelude_tick, [f.x for f in match.fighters], [f.health for f in match.fighters]) == seen
    run(game, 1)
    assert match.prelude_tick == seen[0] + 1 and match.phase == "prelude"


# ── 무대 변신은 진화 장면을 거친 보스 첫 판에만(손질 다섯 설계 7.1절, 2026-11-25) ──
@pytest.mark.parametrize("skipped", [False, True])
def test_stage_evolve_follows_the_evolve_scene_even_when_skipped(edition, skipped):
    """진화 장면을 끝까지 보든 Esc·키로 건너뛰든 대진 소개 뒤 첫 판에 무대 변신이 붙는다(Review Focus 2)."""
    game = won_round(make(edition, boss_saved(4))[0])
    assert game.mode == "evolve"
    if skipped:
        run(game, flow.SKIP_GUARD)
        press(game, "left")
    else:
        run(game, evolution.LENGTH)
    assert game.mode == "versus"
    run(game, VERSUS_TICKS)
    show = game.bout.match.prelude
    assert game.mode == "fight" and show is not None and show.kind == "evolve" and show.base.id == "finance"
    assert game.bout.match.fighters[1].shown.id == "finance"


def test_stage_evolve_not_on_retry_continue_or_title(edition, shipped):
    """보스에게 지고 다시 겨루기, 저장에서 이어 하기, 진화 장면 도중 숨겼다 이어 하기에는 무대 변신이 없다(보스 말풍선만,
    보스 말풍선 설계 5.1절)."""
    game = won_round(make(edition, boss_saved(4))[0])
    run(game, evolution.LENGTH + VERSUS_TICKS)
    assert game.bout.match.prelude is not None
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_RETRY)
    run(game, VERSUS_TICKS)
    assert game.mode == "fight" and game.bout.match.prelude.kind == "talk"
    saved_game, _ = make(edition, boss_saved(5))
    to_fight(saved_game)
    assert saved_game.bout.match.prelude.kind == "talk"
    hidden, _ = make(edition, boss_saved(4), opening=shipped, play_opening=True)
    hidden.show(True)
    run(hidden, flow.SKIP_GUARD)
    hidden.click()
    won_round(hidden)
    run(hidden, 100)
    hidden.hidden()
    hidden.show(True)
    run(hidden, flow.SKIP_GUARD)
    hidden.click()
    watch = 0
    while hidden.mode != "title" and watch < 3000:
        hidden.tick()
        watch += 1
    settle_title(hidden)
    to_fight(hidden)
    assert hidden.bout.match.prelude.kind == "talk"


# ── 첫판 이야기(4판 대회·첫판 이야기 설계 6절, 계획 과제 5) ──

from dataclasses import replace as _replace  # noqa: E402

from ministry_fighter import prologue as prologue_data, prologue_scenes  # noqa: E402


@pytest.fixture(scope="module")
def shipped_prologue(shipped):
    return prologue_data.load_prologue(DATA, shipped.roll_call)


def new_with_prologue(edition, story, captain: str = "labor", start: Progress | None = None, **options):
    """제목에서 새 대회를 골라 captain을 주장으로 팀을 확정한다(첫판 이야기 자료를 실은 게임)."""
    game, saves = make(edition, start, prologue=story, **options)
    choose(game, labels.TITLE_NEW)
    if game.mode == "confirm_new":
        choose(game, labels.ASK_YES)
    pick_team(game, captain, *[ident for ident in ("climate", "defense", "budget") if ident != captain][:2])
    return game, saves


def test_new_tournament_opens_with_the_captains_prologue(edition, shipped_prologue):
    game, saves = new_with_prologue(edition, shipped_prologue, "labor")
    assert (game.mode, game.prologue_captain, game.clock) == ("prologue", "labor", 0)
    assert saves.last["tournament"]["team"][0] == "labor" and saves.last["tournament"]["stage"] == 0   # 대회는 먼저 저장


def test_prologue_ends_on_the_first_versus(edition, shipped_prologue):
    game, _ = new_with_prologue(edition, shipped_prologue)
    run(game, prologue_scenes.LENGTH - 1)
    assert game.mode == "prologue"
    run(game, 1)
    assert game.mode == "versus" and game.progress.tournament.stage == 0


def test_prologue_ignores_keys_for_the_first_second(edition, shipped_prologue):
    """팀을 확정한 Z를 곧바로 다시 눌러도(누른 채여도) 첫 1초는 줄이 넘어가지 않고 안내도 뜨지 않는다."""
    game, _ = new_with_prologue(edition, shipped_prologue)
    for _ in range(flow.PROLOGUE_GUARD - 1):
        press(game, "main_light", "confirm", "menu", "left")
        assert not game.skip_hint
        run(game, 1)
    assert (game.mode, game.clock) == ("prologue", flow.PROLOGUE_GUARD - 1)


def test_confirm_skips_a_line_and_menu_skips_all(edition, shipped_prologue):
    game, _ = new_with_prologue(edition, shipped_prologue)
    run(game, flow.PROLOGUE_GUARD)
    press(game, "main_light")
    assert (game.mode, game.clock) == ("prologue", prologue_scenes.line_start(1))
    press(game, "confirm")
    assert (game.mode, game.clock) == ("prologue", prologue_scenes.line_start(2))
    press(game, "main_light")
    assert game.mode == "versus"                                  # 마지막 줄에서 Z면 끝
    other, _ = new_with_prologue(edition, shipped_prologue)
    run(other, flow.PROLOGUE_GUARD)
    press(other, "menu")
    assert other.mode == "versus"                                 # Esc는 확인 없이 전체 건너뛰기


def test_other_keys_show_the_hint(edition, shipped_prologue):
    game, _ = new_with_prologue(edition, shipped_prologue)
    run(game, flow.PROLOGUE_GUARD)
    press(game, "left")
    assert game.mode == "prologue" and game.skip_hint
    run(game, flow.SKIP_HINT_TICKS)
    assert not game.skip_hint


def test_resume_and_rematch_skip_the_prologue(edition, shipped_prologue):
    game, _ = make(edition, saved(0), prologue=shipped_prologue)
    choose(game, labels.TITLE_CONTINUE)
    assert game.mode == "versus"                                  # 저장에서 이어 하기
    run(game, VERSUS_TICKS)
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_RETRY)
    assert game.mode == "versus"                                  # 진 뒤 다시 겨루기
    run(game, VERSUS_TICKS)
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_REORDER)
    for slot in (2, 0, 1):
        point_at(game, slot)
        press(game, "main_light")
    press(game, "main_light")
    assert game.mode == "versus"                                  # 순서 바꾸기


def test_same_captain_sees_it_again(edition, shipped_prologue):
    """같은 주장으로 대회를 새로 시작하면(저장한 대회를 지우고) 다시 나온다."""
    mine = ("labor", "climate", "defense")
    game, _ = new_with_prologue(edition, shipped_prologue, "labor", start=saved(2, mine=mine))
    assert (game.mode, game.prologue_captain) == ("prologue", "labor")


def test_no_prologue_data_goes_straight_to_versus(edition, shipped_prologue):
    plain, _ = new_with_prologue(edition, None)
    assert plain.mode == "versus" and plain.prologue is None
    partial = _replace(shipped_prologue, lines={ident: lines for ident, lines in shipped_prologue.lines.items()
                                                if ident != "labor"})
    missing, _ = new_with_prologue(edition, partial, "labor")
    assert missing.mode == "versus"                               # 그 주장의 이야기가 없으면 대진 소개로
    kept, _ = new_with_prologue(edition, partial, "climate")
    assert kept.mode == "prologue"


def test_hidden_during_prologue_resumes_without_it(edition, shipped, shipped_prologue):
    """이야기 도중 창을 숨기면(잠금·트레이) 다음에 보일 때 오프닝, 이어 하기는 이야기 없이 1회전 대진 소개."""
    game, _ = opened(edition, shipped, prologue=shipped_prologue)
    skip(game)
    assert game.mode == "title"
    choose(game, labels.TITLE_NEW)
    pick_team(game, "labor", "climate", "defense")
    assert game.mode == "prologue"
    run(game, 100)
    game.hidden()
    game.show(True)
    assert game.mode == "opening"
    skip(game)
    choose(game, labels.TITLE_CONTINUE)
    assert game.mode == "versus" and game.progress.tournament.stage == 0


# ── 조작키 바꾸기(조작키 설계 2026-11-27) ──

from ministry_fighter import keymap  # noqa: E402

TODAY_TEXTS = {        # 키 이름이 든 문구: 기본 배치에서는 바꾸기 전과 글자 하나 다르지 않다
    "KEYS_HINT": "방향키 이동 · A S Z X 공격 · Esc 멈춤",
    "RESULT_NEXT": "Z: 다음 상대",
    "TO_TITLE": "Z: 제목으로",
    "NOTICE_UNREADABLE": "저장한 대회를 읽지 못했습니다. Z: 새로 시작(읽지 못한 저장은 이름을 바꿔 남깁니다)",
    "NOTICE_LOCKED": "다른 프로그램이 저장 파일을 쓰고 있어 읽지 못했습니다. Z: 이번에는 저장하지 않고 하기",
    "MENU_HINT": "↑↓ 고르기 · Z 확인 · Esc 계속",
    "MOVES_HINT": "Z · X · Esc 돌아가기",
    "HINT_SETTINGS": "↑↓ 고르기 · Z 바꾸기 · X 돌아가기",
    "HINT_MENU": "↑↓ 고르기 · Z 확인",
    "HINT_TITLE": "↑↓ 고르기 · Z 확인 · M 음악",
    "PICK_HINT": "방향키 고르기 · Z 넣기 · X 빼기",
    "PICK_HINT_FULL": "Z 확정 · X 빼기",
    "PROLOGUE_SKIP_TEXT": "Z: 다음 · Esc: 건너뛰기",
    "GALLERY_HINT": "방향키 고르기 · Z 보기 · X 돌아가기",
}


def _keys_game(edition, start: Progress | None = None, **options):
    game, saves = make(edition, start, **options)
    settle_title(game)
    choose(game, labels.MENU_SETTINGS)
    return game, saves


def _open_keys(edition, start: Progress | None = None, **options):
    game, saves = _keys_game(edition, start, **options)
    choose(game, labels.MENU_KEYS)
    assert game.keys_open and game.key_cursor == 0 and game.binding is None
    return game, saves


def test_default_keys_keep_todays_texts(edition):
    game, _ = make(edition)
    assert {name: game.key_text(getattr(labels, name)) for name in TODAY_TEXTS} == TODAY_TEXTS
    assert not hasattr(labels, "KEY_NAMES")
    assert [game.key_name(action) for action in keymap.ACTIONS] == ["↑", "↓", "←", "→", "Z", "X", "A", "S"]


def test_settings_have_a_keys_line_on_the_title_and_the_pause(edition):
    game, _ = _keys_game(edition)
    assert game.menu_labels() == ["음악 켬", "효과음 켬", labels.MENU_KEYS, labels.MENU_BACK]


def test_touch_trial_has_no_keys_line(edition):
    game, _ = _keys_game(edition, keyboard=False)
    assert labels.MENU_KEYS not in game.menu_labels() and game.menu_labels()[-1] == labels.MENU_BACK


def test_keys_screen_moves_in_two_columns_and_closes_to_the_keys_line(edition):
    game, _ = _open_keys(edition)
    press(game, "right")
    assert game.key_cursor == 1                                    # 아래(오른쪽 열)
    press(game, "down", "down", "down")
    assert game.key_cursor == 7                                    # 몸 강
    press(game, "down")
    assert game.key_cursor == 9                                    # 오른쪽 열 밑은 돌아가기
    press(game, "left")
    assert game.key_cursor == 8                                    # 기본값으로
    press(game, "up")
    assert game.key_cursor == 6                                    # 몸 약
    press(game, "main_heavy")                                      # 기다리지 않을 때 X는 돌아가기
    assert not game.keys_open and game.settings_open and game.menu_labels()[game.menu_index] == labels.MENU_KEYS


def test_capturing_a_key_rebinds_and_saves(edition):
    game, saves = _open_keys(edition)
    point = keymap.ACTIONS.index("main_light")
    game.key_cursor = point
    press(game, "main_light")
    assert game.binding == "main_light"
    assert game.capture_key(0x4A) is True                          # J
    assert game.binding is None and game.key_name("main_light") == "J"
    assert saves.calls[-1]["keys"]["main_light"] == 0x4A
    assert game.capture_key(0x4A) is False                         # 기다리지 않으면 먹지 않는다


def test_capturing_a_key_in_use_swaps(edition):
    game, _ = _open_keys(edition)
    game.key_cursor = keymap.ACTIONS.index("main_light")
    press(game, "main_light")
    game.capture_key(0x58)                                         # X(장비 강의 키)
    assert game.key_name("main_light") == "X" and game.key_name("main_heavy") == "Z"


def test_escape_cancels_and_fixed_keys_are_refused(edition):
    game, saves = _open_keys(edition)
    calls = len(saves.calls)
    press(game, "main_light")
    for vk in (keymap.ENTER, keymap.MUSIC, 0x70):
        assert game.capture_key(vk) is True and game.binding == "up" and game.key_refused_until > game.clock
    assert game.capture_key(keymap.ESC) is True and game.binding is None
    press(game, "main_light")
    press(game, "menu")                                            # 휴대폰 ⏸(메뉴 동작)도 그만두기
    assert game.binding is None and game.keys_open
    assert game.progress.keys == keymap.DEFAULT and len(saves.calls) == calls


def test_defaults_line_resets_and_saves(edition):
    start = Progress(home=ANSWERED, keys=keymap.assign(keymap.DEFAULT, "main_light", 0x4A))
    game, saves = _open_keys(edition, start)
    game.key_cursor = 8
    press(game, "confirm")
    assert game.progress.keys == keymap.DEFAULT and saves.calls[-1]["keys"] == keymap.as_dict(keymap.DEFAULT)


def test_losing_focus_cancels_waiting_for_a_key(edition):
    game, _ = _open_keys(edition)
    press(game, "main_light")
    game.lose_focus()
    assert game.binding is None and not game.keys_open
    assert game.progress.keys == keymap.DEFAULT


def test_rebound_keys_drive_the_menus(edition):
    """바꾼 장비 약(J)으로 제목 확인이 되고 Z는 이제 장비 약이 아니다(창이 Z를 보내지 않는다).
    flow는 동작 이름을 받으므로 메뉴는 바꾼 키의 동작을 그대로 따른다. 문구는 바꾼 이름을 쓴다."""
    keys = keymap.assign(keymap.assign(keymap.DEFAULT, "main_light", 0x4A), "up", 0x57)
    game, _ = make(edition, Progress(home=ANSWERED, keys=keys))
    assert game.key_text(labels.HINT_TITLE) == "W↓ 고르기 · J 확인 · M 음악"
    assert game.key_text(labels.PICK_HINT) == "W ← ↓ → 고르기 · J 넣기 · X 빼기"


# ── 보스 말풍선(보스 말풍선 설계 5.1절, 2026-11-27) ──

def _boss_talk(edition, boss: str, mine_first: str) -> tuple:
    return (1, edition.boss_lines[boss]), (0, edition.boss_replies[boss][mine_first])


def test_boss_round_first_fight_has_the_boss_talk(edition):
    game = won_round(make(edition, boss_saved(4))[0])
    run(game, evolution.LENGTH)
    run(game, VERSUS_TICKS)
    assert game.mode == "fight"
    show = game.match.prelude
    assert show.kind == "evolve" and show.speakers == _boss_talk(edition, "boss_finance", MINE[0])


def test_boss_round_retry_and_continue_have_talk_without_evolve(edition):
    game, _ = make(edition, boss_saved(5))
    to_fight(game)                                                       # 저장에서 이어 하기
    show = game.match.prelude
    assert show.kind == "talk" and show.speakers == _boss_talk(edition, "boss_finance", MINE[0])
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_RETRY)
    run(game, VERSUS_TICKS)
    assert game.match.prelude.kind == "talk"                             # 지고 다시 겨루기


def test_boss_talk_reply_follows_the_reordered_first_fighter(edition):
    game, _ = make(edition, boss_saved(5))
    to_fight(game)
    end_bout(game, loser=(0,))
    run(game, RESULT_DELAY)
    choose(game, labels.RESULT_REORDER)
    for slot in (1, 0, 2):
        point_at(game, slot)
        press(game, "main_light")
    press(game, "main_light")
    run(game, VERSUS_TICKS)
    assert game.bout.teams[0][0] == MINE[1]
    assert game.match.prelude.speakers == _boss_talk(edition, "boss_finance", MINE[1])


def test_boss_talk_when_my_first_is_the_boss_base(edition):
    game, _ = make(edition, boss_saved(5, mine=("finance", "climate", "defense")))
    to_fight(game)
    assert game.match.prelude.speakers[1] == (0, "제 주판이 더 빠릅니다!")
    last, _ = make(edition, boss_saved(6, mine=("budget", "climate", "defense")))
    to_fight(last)
    assert last.match.prelude.speakers[1] == (0, "그 결재, 제가 올렸죠!")


def test_regular_rounds_have_no_boss_talk(edition):
    game, _ = make(edition, saved())
    to_fight(game)
    assert game.match.prelude is None or game.match.prelude.kind == "rival"
