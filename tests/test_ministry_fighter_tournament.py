"""「정부대전」 대회(진화 보스 설계 5절, 4판 대회 설계 2026-11-26): 팀전 네 판(1~4회전) 뒤 진화 보스 둘(보스 혼자 3:1),
이기면 다음, 지면 다시, 순서 바꾸기, 저장 내용. 보스 자료가 없는 연도판은 네 판이다. 2026-11-26 전의 다섯 판 저장은
저장된 모양대로 끝까지 간다."""
import ast
from dataclasses import fields
import json
from pathlib import Path

import pytest

from ministry_fighter import content, labels, progress, tournament
from ministry_fighter.progress import Progress, ProgressError
from ministry_fighter.tournament import TEAM_STAGES, Tournament, new_tournament
from tools.dev_ministry_fighter_balance import SeededDice

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
BOSSES = ("boss_finance", "boss_budget")
FULL = tuple(f"m{index:02d}" for index in range(18)) + ("budget", "finance")      # 20명
NOW = ("climate", "defense")
MINE = ("m00", "m01", "m02")
ARENAS = ("assembly", "sejong", "parade", "river", "gym")


def members(t: Tournament) -> list:
    """세 명 팀 회전의 상대 팀 사람들."""
    return [ident for team in t.opponents[:t.team_stages] for ident in team]


@pytest.mark.parametrize("name", ["tournament", "progress"])
def test_modules_do_not_use_qt_clock_random_or_the_app(name):
    module = {"tournament": tournament, "progress": progress}[name]
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not names & {"PySide6", "time", "random", "security", "database"}


# ── 상대 팀 뽑기 ──

def test_a_full_roster_gives_four_teams_without_repeats():
    t = new_tournament(FULL, MINE, SeededDice(1))
    assert t.stages == TEAM_STAGES == 4 == len(t.opponents) and all(len(team) == 3 for team in t.opponents)
    drawn = members(t)
    assert len(drawn) == len(set(drawn)) == 12                   # 한 대회 안에서 겹치지 않는다(17명 가운데 12명)
    assert not set(drawn) & set(MINE)                            # 내 팀과 겹치지 않는다


def test_new_tournament_has_four_team_rounds_then_the_bosses():
    """4판 대회 설계 5.1: 1~4회전 열두 명이 모두 다르고 내 팀과 겹치지 않으며, 그 뒤 보스 혼자 둘, 무대는 일반 다섯 가운데
    넷을 한 번씩 뒤 보스전 무대."""
    for seed in range(6):
        t = new_tournament(FULL, MINE, SeededDice(seed), bosses=BOSSES, arenas=ARENAS, boss_arena="cyber")
        assert t.team_stages == 4 and t.stages == 6
        assert t.opponents[4:] == (("boss_finance",), ("boss_budget",))
        drawn = members(t)
        assert len(set(drawn)) == len(drawn) == 12 and not set(drawn) & set(MINE)
        assert len(set(t.arenas[:4])) == 4 and set(t.arenas[:4]) <= set(ARENAS) and t.arenas[4:] == ("cyber", "cyber")


def test_the_budget_and_finance_offices_are_drawn_like_anyone_else():
    """결승 주장 고정(final_captains)은 없어졌다: 기획처·재경부의 보통 모습도 1~5회전에 고르게 뽑힌다."""
    drawn = {ident for seed in range(20) for ident in members(new_tournament(FULL, MINE, SeededDice(seed)))}
    assert {"budget", "finance"} <= drawn
    assert not any(field.name == "final_captains" for field in fields(content.Edition))


def test_bosses_come_even_when_their_base_is_on_my_team():
    t = new_tournament(FULL, ("finance", "budget", "m00"), SeededDice(2), bosses=BOSSES)
    assert t.opponents[TEAM_STAGES:] == (("boss_finance",), ("boss_budget",))
    assert not {"finance", "budget"} & set(members(t))


def test_a_small_roster_repeats_only_when_it_must():
    t = new_tournament(NOW, ("climate", "climate", "defense"), SeededDice(4))
    for team in t.opponents:
        assert set(team) == set(NOW)                             # 두 사람이 다 들고 한 사람만 겹친다


def test_same_dice_gives_the_same_draw():
    assert new_tournament(FULL, MINE, SeededDice(7), bosses=BOSSES) == new_tournament(FULL, MINE, SeededDice(7),
                                                                                     bosses=BOSSES)
    draws = {new_tournament(FULL, MINE, SeededDice(seed)).opponents for seed in range(5)}
    assert len(draws) >= 2


@pytest.mark.parametrize("roster, team", [
    (FULL, ("m00", "m01")), (FULL, ("m00", "m01", "m02", "m03")), (FULL, ("m00", "m01", "nobody")),
    (FULL, ("m00", "m00", "m01")), (FULL, ("m00", "m01", "boss_finance")),
])
def test_team_rules(roster, team):
    with pytest.raises(ValueError):
        new_tournament(roster, team, SeededDice(1), bosses=BOSSES)


def test_repeats_are_allowed_only_while_the_roster_is_too_small():
    assert tournament.repeats_allowed(NOW) and not tournament.repeats_allowed(FULL)
    assert new_tournament(NOW, ("climate", "climate", "climate"), SeededDice(1)).team == ("climate",) * 3


# ── 진행 ──

def test_wins_move_through_six_stages():
    t = new_tournament(FULL, MINE, SeededDice(1), bosses=BOSSES)
    assert (t.stage, t.opponent, t.is_boss, t.finished) == (0, t.opponents[0], False, False)
    for _ in range(TEAM_STAGES):
        t = t.won()
    assert t.is_boss and t.opponent == ("boss_finance",) and not t.finished
    t = t.won()
    assert t.is_boss and t.opponent == ("boss_budget",) and not t.finished
    assert t.won().finished
    assert new_tournament(FULL, MINE, SeededDice(1)).won().won().won().won().finished   # 보스가 없으면 네 판


def test_reordering_keeps_the_members():
    t = new_tournament(NOW, ("climate", "climate", "defense"), SeededDice(1))
    assert t.reordered((2, 0, 1)).team == ("defense", "climate", "climate")
    for order in ((0, 0, 1), (0, 1), (0, 1, 3)):
        with pytest.raises(ValueError):
            t.reordered(order)


def test_a_loss_keeps_the_rivals_already_beaten():
    """진 겨루기 이어 하기(2026-11-14 사용자 결정): 다시 겨룰 때는 상대 팀의 남은 사람부터 나온다."""
    team, rivals = ("climate", "defense", "climate"), (("m00", "m01", "m02"),) * TEAM_STAGES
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


def test_losing_to_a_boss_retries_at_full_health():
    """진화 보스 설계 5절: 보스 회전에서 지면 그 보스전부터 다시(보스는 늘 남은 사람, 체력 가득)."""
    rivals = (("m03", "m04", "m05"),) * TEAM_STAGES + (("boss_finance",), ("boss_budget",))
    t = Tournament(MINE, rivals, TEAM_STAGES)
    for knocked in (0, 1, 3):
        assert (t.lost(knocked).beaten, t.lost(knocked).remaining) == (0, ("boss_finance",))


def test_stage_names():
    assert [labels.stage_name(stage, 4) for stage in range(6)] == [
        "1회전", "2회전", "3회전", "4회전", "중간 보스", "최종 보스 · 예산 심의"]
    assert [labels.stage_name(stage, 5) for stage in range(7)] == [            # 2026-11-26 전의 다섯 판 저장
        "1회전", "2회전", "3회전", "4회전", "5회전", "중간 보스", "최종 보스 · 예산 심의"]


def _raw(teams: int, bosses: int, stage: int = 0) -> dict:
    """세 명 팀 teams개 + 보스 bosses개짜리 대회 저장(모양만)."""
    rivals = [[f"m{3 + 3 * index + member:02d}" for member in range(3)] for index in range(teams)]
    return {"team": list(MINE), "opponents": rivals + [[boss] for boss in BOSSES[:bosses]], "stage": stage,
            "beaten": 0, "arenas": []}


def test_old_five_round_save_reaches_the_bosses():
    """4판 대회 설계 5.2: 2026-11-26 전의 '세 명 팀 다섯 + 보스 둘' 저장은 5회전까지 일반, 그 뒤 보스로 끝까지."""
    t = tournament.from_dict(_raw(5, 2, stage=4))
    assert t.team_stages == 5 and not t.is_boss and t.won().is_boss and t.won().opponent == ("boss_finance",)
    assert labels.stage_name(4, t.team_stages) == "5회전"
    assert labels.stage_name(5, t.team_stages) == "중간 보스"
    assert labels.stage_name(6, t.team_stages) == "최종 보스 · 예산 심의"
    old_free = tournament.from_dict(_raw(5, 0, stage=4))               # 보스 없는 연도판의 옛 다섯 판
    assert old_free.team_stages == 5 and not old_free.is_boss and old_free.won().finished


def test_saved_team_counts_four_and_five_load_but_three_does_not():
    for count in (4, 5):
        for bosses in (0, 2):
            assert tournament.from_dict(_raw(count, bosses)).team_stages == count
    for count in (3, 6):
        with pytest.raises(tournament.TournamentError):
            tournament.from_dict(_raw(count, 2))


def test_old_five_round_progress_keeps_the_tournament():
    """옛 다섯 판 대회가 든 저장(같은 보스 차례)은 대회를 버리지 않고 그대로 읽는다(저장 보존)."""
    data = _good(BOSSES)
    data["tournament"]["opponents"] = [["climate", "defense", "climate"]] * 5 + [["boss_finance"], ["boss_budget"]]
    data["tournament"]["stage"], data["tournament"]["arenas"] = 5, []
    loaded, dropped = progress.from_dict(data, NOW, 2026, BOSSES)
    assert not dropped and loaded.tournament.team_stages == 5 and loaded.tournament.is_boss
    # v5.0 로컬본이 쓰는 모양 그대로: 무대도 일곱(일반 다섯 + 보스 둘)이면 저장된 무대를 회전마다 쓴다
    arenas = ["gym", "river", "parade", "sejong", "assembly", "cyber", "cyber"]
    data["tournament"]["arenas"], data["tournament"]["stage"] = arenas, 3
    saved = progress.from_dict(data, NOW, 2026, BOSSES)[0].tournament
    assert saved.arenas == tuple(arenas)
    assert [tournament.arena_of(Tournament(saved.team, saved.opponents, stage, arenas=saved.arenas), ARENAS, "cyber")
            for stage in (3, 4, 5, 6)] == ["sejong", "assembly", "cyber", "cyber"]


# ── 저장 내용 ──

def _good(bosses: tuple = ()) -> dict:
    t = new_tournament(NOW, ("climate", "defense", "climate"), SeededDice(5), bosses=bosses)
    return progress.to_dict(Progress(tournament=t), 2026)


def test_progress_round_trip():
    t = new_tournament(NOW, ("climate", "defense", "climate"), SeededDice(5), bosses=BOSSES).won()
    for saved in (Progress(), Progress(level="hard", tournament=t), Progress(tournament=t.lost(2))):
        data = json.loads(json.dumps(progress.to_dict(saved, 2026)))       # 파일에 쓰는 모양 그대로
        assert data["edition"] == 2026 and data["home"] is None and data["endings"] == []
        assert progress.from_dict(data, NOW, 2026, BOSSES) == (saved, False)
    assert progress.to_dict(Progress(tournament=t.lost(2)), 2026)["tournament"]["beaten"] == 2


def test_a_save_without_beaten_rivals_starts_the_rival_team_in_full():
    """'beaten'이 없는 저장(3단계·4단계 첫 묶음)은 상대 팀 첫 사람부터다."""
    data = _good()
    data["tournament"].pop("beaten", None)
    loaded, dropped = progress.from_dict(data, NOW, 2026)
    assert not dropped and loaded.tournament.beaten == 0


@pytest.mark.parametrize("change", [
    lambda d: d.update(level="x"), lambda d: d.update(endings="a"), lambda d: d.update(home=3),
    lambda d: d["tournament"].update(stage=7), lambda d: d["tournament"].update(stage="1"),
    lambda d: d["tournament"].update(opponents=d["tournament"]["opponents"][:3]),       # 세 명 팀은 넷이나 다섯
    lambda d: d["tournament"].update(team=["climate", "defense"]),
    lambda d: d.update(tournament=[1, 2]), lambda d: d.update(edition="2026"),
    lambda d: d["tournament"].update(beaten=3), lambda d: d["tournament"].update(beaten=-1),
    lambda d: d["tournament"].update(beaten="1"), lambda d: d["tournament"].update(beaten=True),
    lambda d: d["tournament"].update(beaten=1.0),
    lambda d: d["tournament"]["opponents"].__setitem__(5, ["boss_finance", "climate"]),   # 보스 회전은 한 명
    lambda d: d["tournament"]["opponents"].append(["boss_x"]),                          # 보스 회전은 둘까지
    lambda d: d["tournament"].update(stage=5, beaten=1),                                # 보스는 늘 남은 사람
])
def test_progress_rejects_bad_shapes(change):
    data = _good(BOSSES)
    change(data)
    with pytest.raises(ProgressError):
        progress.from_dict(data, NOW, 2026, BOSSES)
    with pytest.raises(ProgressError):
        progress.from_dict([1, 2, 3], NOW, 2026, BOSSES)


def test_unknown_characters_or_another_year_drop_only_the_tournament():
    data = _good()
    data["level"] = "hard"
    data["tournament"]["opponents"][0][0] = "nobody"
    assert progress.from_dict(data, NOW, 2026) == (Progress(level="hard"), True)
    other = _good()
    other["edition"] = 2027
    assert progress.from_dict(other, NOW, 2026) == (Progress(), True)


def test_old_five_round_saves_drop_only_the_tournament():
    """검토 초점 1: 보스 자료가 들어온 뒤 다섯 판 대회가 든 저장(옛 저장)·보스 구성이 다른 저장은 대회만 버리고 난이도는
    잇는다. 같은 구성은 그대로 읽고, 보스를 내 팀에 넣은 저장은 버린다."""
    old = _good()
    old["level"] = "hard"
    assert progress.from_dict(old, NOW, 2026, BOSSES) == (Progress(level="hard"), True)
    seven = _good(BOSSES)
    assert progress.from_dict(seven, NOW, 2026, BOSSES)[1] is False
    assert progress.from_dict(seven, NOW, 2026, ("boss_finance",))[1] is True
    assert progress.from_dict(seven, NOW, 2026, ("boss_budget", "boss_finance"))[1] is True
    assert progress.from_dict(seven, NOW, 2026)[1] is True
    seven["tournament"]["team"][0] = "boss_finance"
    assert progress.from_dict(seven, NOW, 2026, BOSSES)[1] is True


def test_twenty_characters_fill_four_rival_teams():
    """검토 초점 3: 실제 명단으로 대회를 짜면 1~4회전 상대 팀마다 세 명이 서로 다르다(남은 열일곱 명으로 열두 자리를 채운다)."""
    edition = content.load_edition(content.data_folder())
    roster = tuple(edition.characters)
    assert len(roster) == 20
    for seed in range(6):
        for team in (("climate", "defense", "labor"), ("budget", "science", "veterans")):
            t = new_tournament(roster, team, SeededDice(seed), bosses=tuple(edition.bosses))
            assert t.stages == TEAM_STAGES + len(edition.bosses)
            assert all(len(set(rival)) == 3 for rival in t.opponents[:TEAM_STAGES]), t.opponents


# ── 회전마다 무대(무대 설계 9절, 진화 보스 설계 5절) ──

def test_few_arenas_repeat_across_rounds():
    one = new_tournament(FULL, MINE, SeededDice(1), arenas=("river",))
    assert one.arenas == ("river",) * TEAM_STAGES
    two = new_tournament(FULL, MINE, SeededDice(1), arenas=("a", "b"), bosses=BOSSES)
    first, second = two.arenas[:2]
    assert {first, second} == {"a", "b"} and two.arenas == (first, second, first, second, first, second)


def test_arenas_do_not_change_who_the_rivals_are():
    """무대는 상대 팀을 다 뽑은 뒤에 뽑는다: 같은 씨앗이면 상대 팀이 무대가 없을 때와 같다."""
    for seed in range(6):
        plain = new_tournament(FULL, MINE, SeededDice(seed), bosses=BOSSES)
        staged = new_tournament(FULL, MINE, SeededDice(seed), bosses=BOSSES, arenas=ARENAS, boss_arena="cyber")
        assert plain.arenas == () and plain.opponents == staged.opponents


def test_saved_arenas_round_trip():
    t = new_tournament(FULL, MINE, SeededDice(3), bosses=BOSSES, arenas=ARENAS, boss_arena="cyber")
    t = t.won().lost(2)
    assert tournament.from_dict(tournament.to_dict(t)) == t
    assert tournament.from_dict(tournament.to_dict(t)).arenas == t.arenas


@pytest.mark.parametrize("stored", [None, ["river"], ["a", "b", "c", "d", "e", ""], "river", [1, 2, 3, 4, 5, 6]])
def test_a_save_without_arenas_reads_and_falls_back_to_round_numbers(stored):
    """검토 초점 1(무대): 무대가 없던 때의 저장·모양이 틀린 무대 목록은 막지 않고 회전 번호로 무대를 정한다."""
    raw = tournament.to_dict(new_tournament(FULL, MINE, SeededDice(3), bosses=BOSSES, arenas=ARENAS,
                                            boss_arena="cyber"))
    if stored is None:
        raw.pop("arenas")
    else:
        raw["arenas"] = stored
    read = tournament.from_dict(raw)
    assert read.arenas == ()
    rounds = [tournament.arena_of(Tournament(read.team, read.opponents, stage), ARENAS, "cyber")
              for stage in range(read.stages)]
    assert rounds == ["assembly", "sejong", "parade", "river", "cyber", "cyber"]


def test_unknown_arenas_in_a_save_fall_back_round_by_round():
    """다른 연도판의 무대처럼 명단에 없는 무대는 그 회전만 회전 번호로 정한다."""
    rivals = tuple(("m03", "m04", "m05") for _ in range(TEAM_STAGES)) + (("boss_finance",), ("boss_budget",))
    t = Tournament(MINE, rivals, 1, arenas=("gym", "moon", "river", "parade", "cyber", "cyber"))
    assert tournament.arena_of(t, ARENAS, "cyber") == "sejong"
    assert tournament.arena_of(Tournament(t.team, t.opponents, 2, arenas=t.arenas), ARENAS, "cyber") == "river"
    assert tournament.arena_of(t, (), None) is None
    assert tournament.arena_of(Tournament(t.team, t.opponents, 4), ARENAS, None) == "gym"
    assert tournament.arena_of(Tournament(t.team, t.opponents, 5), ARENAS, None) == "assembly"   # 보스전 무대가 없으면
    assert tournament.arena_of(Tournament(t.team, t.opponents, 6), ARENAS, "cyber") == "cyber"


def test_saves_without_the_boss_flag_read_closed():
    """진화 보스 설계 13절: '보스 열림'이 없는 저장은 닫힘, 참·거짓이 아니면 모양이 틀린 저장이다."""
    data = _good()
    data.pop("bosses_open", None)
    assert progress.from_dict(data, NOW, 2026)[0].bosses_open is False
    opened = progress.to_dict(Progress(bosses_open=True), 2026)
    assert opened["bosses_open"] is True and progress.from_dict(opened, NOW, 2026) == (Progress(bosses_open=True), False)
    for wrong in ("yes", 1, None):
        bad = dict(opened, bosses_open=wrong)
        with pytest.raises(ProgressError):
            progress.from_dict(bad, NOW, 2026)


# ── 보스 열림 알림과 본 엔딩(엔딩 계획 과제 6) ──

def test_unlock_notice_round_trips_and_defaults_to_false():
    data = progress.to_dict(Progress(), 2026)
    data.pop("unlock_notice", None)                                    # 엔딩 전 저장
    assert progress.from_dict(data, NOW, 2026)[0].unlock_notice is False
    noticed = progress.to_dict(Progress(bosses_open=True, unlock_notice=True), 2026)
    assert noticed["unlock_notice"] is True
    assert progress.from_dict(noticed, NOW, 2026) == (Progress(bosses_open=True, unlock_notice=True), False)


def test_a_bad_unlock_notice_is_a_bad_save():
    bad = dict(progress.to_dict(Progress(), 2026), unlock_notice="yes")
    with pytest.raises(progress.ProgressError, match="보스 열림 알림이 맞지 않습니다"):
        progress.from_dict(bad, NOW, 2026)


def test_with_ending_adds_each_captain_once():
    once = progress.with_ending(Progress(), "climate")
    assert progress.with_ending(once, "climate").endings == ("climate",)
    assert progress.with_ending(once, "defense").endings == ("climate", "defense")


def test_unknown_ending_ids_load():
    """다음 판·4·5묶음 캐릭터의 엔딩이 저장에 있어도 읽는다(엔딩 모음이 세지 않을 뿐)."""
    data = dict(progress.to_dict(Progress(), 2026), endings=["future_ministry"])
    assert progress.from_dict(data, NOW, 2026)[0].endings == ("future_ministry",)
