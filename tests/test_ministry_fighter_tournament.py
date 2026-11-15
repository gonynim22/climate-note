"""「정부대전」 대회(3단계): 다섯 상대(마지막은 결승 '예산 심의'), 이기면 다음, 지면 다시, 순서 바꾸기, 저장 내용."""
import ast
import json
from pathlib import Path
import shutil

import pytest

from ministry_fighter import content, labels, progress, tournament
from ministry_fighter.progress import Progress, ProgressError
from ministry_fighter.tournament import STAGES, Tournament, new_tournament
from tools.dev_ministry_fighter_balance import SeededDice

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
CAPTAINS = ("budget", "finance")
FULL = tuple(f"m{index:02d}" for index in range(18)) + CAPTAINS      # 20명(결승 주장 후보 둘 포함)
NOW = ("climate", "defense")


def members(t: Tournament) -> list:
    return [ident for team in t.opponents for ident in team]


@pytest.mark.parametrize("name", ["tournament", "progress"])
def test_modules_do_not_use_qt_clock_random_or_the_app(name):
    module = {"tournament": tournament, "progress": progress}[name]
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not names & {"PySide6", "time", "random", "security", "database"}


# ── 상대 팀 뽑기 ──

def test_a_full_roster_gives_five_teams_without_repeats():
    t = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(1))
    assert len(t.opponents) == STAGES and all(len(team) == 3 for team in t.opponents)
    drawn = members(t)
    assert len(drawn) == len(set(drawn)) == 15                   # 한 대회 안에서 겹치지 않는다
    assert not set(drawn) & {"m00", "m01", "m02"}                # 내 팀과 겹치지 않는다
    assert t.opponents[-1][:2] == ("budget", "finance")         # 결승: 기획예산처가 주장, 재정경제부가 둘째
    assert "budget" not in members(replace_final(t)) and tournament.themed_final(t, CAPTAINS)


def replace_final(t: Tournament) -> Tournament:
    """결승을 뺀 1~4회전만 본다."""
    return Tournament(t.team, t.opponents[:-1] + ((),), t.stage)


def test_picking_the_budget_office_makes_finance_the_final_captain():
    t = new_tournament(FULL, CAPTAINS, ("budget", "m01", "m02"), SeededDice(2))
    assert t.opponents[-1][0] == "finance" and "budget" not in members(t)
    both = new_tournament(FULL, CAPTAINS, ("budget", "finance", "m02"), SeededDice(2))
    assert not tournament.themed_final(both, CAPTAINS) and not set(members(both)) & set(CAPTAINS)


def test_without_its_captains_the_final_is_drawn_like_the_others():
    t = new_tournament(NOW, CAPTAINS, ("climate", "defense", "climate"), SeededDice(3))
    assert set(members(t)) <= set(NOW) and not tournament.themed_final(t, CAPTAINS)


def test_a_small_roster_repeats_only_when_it_must():
    t = new_tournament(NOW, CAPTAINS, ("climate", "climate", "defense"), SeededDice(4))
    for team in t.opponents:
        assert set(team) == set(NOW)                             # 두 사람이 다 들고 한 사람만 겹친다


def test_same_dice_gives_the_same_draw():
    team = ("m00", "m01", "m02")
    assert new_tournament(FULL, CAPTAINS, team, SeededDice(7)) == new_tournament(FULL, CAPTAINS, team, SeededDice(7))
    draws = {new_tournament(FULL, CAPTAINS, team, SeededDice(seed)).opponents for seed in range(5)}
    assert len(draws) >= 2


@pytest.mark.parametrize("roster, team", [
    (FULL, ("m00", "m01")), (FULL, ("m00", "m01", "m02", "m03")), (FULL, ("m00", "m01", "nobody")),
    (FULL, ("m00", "m00", "m01")),
])
def test_team_rules(roster, team):
    with pytest.raises(ValueError):
        new_tournament(roster, CAPTAINS, team, SeededDice(1))


def test_repeats_are_allowed_only_while_the_roster_is_too_small():
    assert tournament.repeats_allowed(NOW) and not tournament.repeats_allowed(FULL)
    assert new_tournament(NOW, CAPTAINS, ("climate", "climate", "climate"), SeededDice(1)).team == ("climate",) * 3


# ── 진행 ──

def test_wins_move_through_five_stages():
    t = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(1))
    assert (t.stage, t.opponent, t.is_final, t.finished) == (0, t.opponents[0], False, False)
    for _ in range(4):
        t = t.won()
    assert t.is_final and t.opponent == t.opponents[-1] and not t.finished
    assert t.won().finished


def test_reordering_keeps_the_members():
    t = new_tournament(NOW, CAPTAINS, ("climate", "climate", "defense"), SeededDice(1))
    assert t.reordered((2, 0, 1)).team == ("defense", "climate", "climate")
    for order in ((0, 0, 1), (0, 1), (0, 1, 3)):
        with pytest.raises(ValueError):
            t.reordered(order)


def test_a_loss_keeps_the_rivals_already_beaten():
    """진 겨루기 이어 하기(2026-11-14 사용자 결정): 다시 겨룰 때는 상대 팀의 남은 사람부터 나온다."""
    team, rivals = ("climate", "defense", "climate"), (("m00", "m01", "m02"),) * STAGES
    t = Tournament(team, rivals)
    assert (t.beaten, t.remaining) == (0, ("m00", "m01", "m02"))
    once = t.lost(1)
    assert (once.stage, once.beaten, once.remaining) == (0, 1, ("m01", "m02"))
    assert once.lost(2).remaining == ("m02",)                    # 쓰러뜨린 수는 겨루기마다 쌓인다
    assert once.lost(3).beaten == 2                              # 다 쓰러뜨린 무승부여도 마지막 사람은 남는다
    assert once.lost(0).beaten == 1                              # 진 겨루기가 이긴 사람을 되살리지 않는다
    assert t.lost(0) == t
    assert once.reordered((2, 0, 1)).beaten == 1                 # 순서를 바꿔도 그대로
    advanced = once.lost(2).won()
    assert (advanced.stage, advanced.beaten, advanced.remaining) == (1, 0, ("m00", "m01", "m02"))


def test_stage_names():
    assert [labels.stage_name(stage, False) for stage in range(STAGES)] == ["1회전", "2회전", "3회전", "4회전", "결승"]
    assert labels.stage_name(4, True) == "결승 · 예산 심의"


# ── 저장 내용 ──

def test_progress_round_trip():
    t = new_tournament(NOW, CAPTAINS, ("climate", "defense", "climate"), SeededDice(5)).won()
    for saved in (Progress(), Progress(level="hard", tournament=t), Progress(tournament=t.lost(2))):
        data = json.loads(json.dumps(progress.to_dict(saved, 2026)))       # 파일에 쓰는 모양 그대로
        assert data["edition"] == 2026 and data["home"] is None and data["endings"] == []
        assert progress.from_dict(data, NOW, 2026) == (saved, False)
    assert progress.to_dict(Progress(tournament=t.lost(2)), 2026)["tournament"]["beaten"] == 2


def test_a_save_without_beaten_rivals_starts_the_rival_team_in_full():
    """'beaten'이 없는 저장(3단계·4단계 첫 묶음)은 상대 팀 첫 사람부터다."""
    data = _good()
    data["tournament"].pop("beaten", None)
    loaded, dropped = progress.from_dict(data, NOW, 2026)
    assert not dropped and loaded.tournament.beaten == 0


def _good() -> dict:
    t = new_tournament(NOW, CAPTAINS, ("climate", "defense", "climate"), SeededDice(5))
    return progress.to_dict(Progress(tournament=t), 2026)


@pytest.mark.parametrize("change", [
    lambda d: d.update(level="x"), lambda d: d.update(endings="a"), lambda d: d.update(home=3),
    lambda d: d["tournament"].update(stage=5), lambda d: d["tournament"].update(stage="1"),
    lambda d: d["tournament"]["opponents"].pop(), lambda d: d["tournament"].update(team=["climate", "defense"]),
    lambda d: d.update(tournament=[1, 2]), lambda d: d.update(edition="2026"),
    lambda d: d["tournament"].update(beaten=3), lambda d: d["tournament"].update(beaten=-1),
    lambda d: d["tournament"].update(beaten="1"), lambda d: d["tournament"].update(beaten=True),
    lambda d: d["tournament"].update(beaten=1.0),
])
def test_progress_rejects_bad_shapes(change):
    data = _good()
    change(data)
    with pytest.raises(ProgressError):
        progress.from_dict(data, NOW, 2026)
    with pytest.raises(ProgressError):
        progress.from_dict([1, 2, 3], NOW, 2026)


def test_unknown_characters_or_another_year_drop_only_the_tournament():
    data = _good()
    data["level"] = "hard"
    data["tournament"]["opponents"][0][0] = "nobody"
    assert progress.from_dict(data, NOW, 2026) == (Progress(level="hard"), True)
    other = _good()
    other["edition"] = 2027
    assert progress.from_dict(other, NOW, 2026) == (Progress(), True)


# ── 연도판 자료: 결승 주장 후보 ──

def test_the_edition_names_the_final_captains():
    assert content.load_edition(DATA).final_captains == ("budget", "finance")


@pytest.mark.parametrize("value", [["budget", "budget"], ["budget", ""], "budget", [3]])
def test_final_captains_are_checked(tmp_path, value):
    copy = tmp_path / "data"
    shutil.copytree(DATA, copy)
    path = copy / "2026" / "edition.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["final_captains"] = value
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(content.ContentError) as caught:
        content.load_edition(copy)
    assert any("final_captains" in problem for problem in caught.value.problems)


def test_final_is_led_by_budget_now_that_it_exists():
    """4단계: 기획예산처가 명단에 오르면 결승 '예산 심의'의 주장이고, 내 팀에 있으면 재정경제부가 주장이다."""
    from ministry_fighter import content
    edition = content.load_edition(content.data_folder())
    roster = tuple(edition.characters)
    t = new_tournament(roster, edition.final_captains, ("climate", "defense", "finance"), SeededDice(3))
    assert t.opponents[-1][0] == "budget" and tournament.themed_final(t, edition.final_captains)
    mine = new_tournament(roster, edition.final_captains, ("budget", "climate", "defense"), SeededDice(3))
    assert mine.opponents[-1][0] == "finance"


def test_fourteen_characters_fill_five_rival_teams():
    """검토 초점 3(2묶음, 3묶음 과제 4에서 열두 명·과제 5에서 열네 명): 실제 명단으로 대회를 짜면 상대 다섯 팀마다 세 명이 서로 다르고, 결승 팀 주장은
    기획예산처(내 팀에 있으면 재정경제부)다."""
    from ministry_fighter import content
    edition = content.load_edition(content.data_folder())
    roster = tuple(edition.characters)
    assert len(roster) == 14
    for seed in range(6):
        for team in (("climate", "defense", "labor"), ("budget", "science", "veterans")):
            t = new_tournament(roster, edition.final_captains, team, SeededDice(seed))
            assert len(t.opponents) == STAGES
            assert all(len(set(rival)) == 3 for rival in t.opponents), t.opponents
            assert t.opponents[-1][0] == ("finance" if "budget" in team else "budget")



# ── 회전마다 무대(무대 설계 9절) ──

ARENAS = ("assembly", "sejong", "parade", "river", "gym")


def test_new_tournament_puts_different_arenas_in_rounds_and_the_final_arena_last():
    for seed in range(6):
        t = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(seed), arenas=ARENAS, final_arena="cyber")
        assert len(t.arenas) == STAGES and t.arenas[-1] == "cyber"
        assert len(set(t.arenas[:-1])) == STAGES - 1 and set(t.arenas[:-1]) <= set(ARENAS)


def test_few_arenas_repeat_across_rounds():
    one = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(1), arenas=("river",))
    assert one.arenas == ("river",) * STAGES
    two = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(1), arenas=("a", "b"))
    first, second = two.arenas[:2]
    assert {first, second} == {"a", "b"} and two.arenas == (first, second, first, second, first)


def test_arenas_do_not_change_who_the_rivals_are():
    """무대는 상대 팀을 다 뽑은 뒤에 뽑는다: 같은 씨앗이면 상대 팀이 무대가 없을 때와 같다."""
    for seed in range(6):
        plain = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(seed))
        staged = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(seed), arenas=ARENAS,
                                final_arena="cyber")
        assert plain.arenas == () and plain.opponents == staged.opponents


def test_saved_arenas_round_trip():
    t = new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(3), arenas=ARENAS, final_arena="cyber")
    t = t.won().lost(2)
    assert tournament.from_dict(tournament.to_dict(t)) == t
    assert tournament.from_dict(tournament.to_dict(t)).arenas == t.arenas


@pytest.mark.parametrize("stored", [None, ["river"], ["a", "b", "c", "d", ""], "river", [1, 2, 3, 4, 5]])
def test_a_save_without_arenas_reads_and_falls_back_to_round_numbers(stored):
    """검토 초점 1: 무대가 없던 때의 저장·모양이 틀린 무대 목록은 막지 않고 회전 번호로 무대를 정한다."""
    raw = tournament.to_dict(new_tournament(FULL, CAPTAINS, ("m00", "m01", "m02"), SeededDice(3), arenas=ARENAS,
                                            final_arena="cyber"))
    if stored is None:
        raw.pop("arenas")
    else:
        raw["arenas"] = stored
    read = tournament.from_dict(raw)
    assert read.arenas == ()
    rounds = [tournament.arena_of(Tournament(read.team, read.opponents, stage), ARENAS, "cyber") for stage in range(STAGES)]
    assert rounds == ["assembly", "sejong", "parade", "river", "cyber"]


def test_unknown_arenas_in_a_save_fall_back_round_by_round():
    """다른 연도판의 무대처럼 명단에 없는 무대는 그 회전만 회전 번호로 정한다."""
    t = Tournament(("m00", "m01", "m02"), tuple(("m03", "m04", "m05") for _ in range(STAGES)), 1,
                   arenas=("gym", "moon", "river", "parade", "cyber"))
    assert tournament.arena_of(t, ARENAS, "cyber") == "sejong"
    assert tournament.arena_of(Tournament(t.team, t.opponents, 2, arenas=t.arenas), ARENAS, "cyber") == "river"
    assert tournament.arena_of(t, (), None) is None
    assert tournament.arena_of(Tournament(t.team, t.opponents, 4), ARENAS, None) == "gym"
