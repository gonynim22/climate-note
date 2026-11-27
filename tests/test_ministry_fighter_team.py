"""「정부대전」 3대3 한 겨루기(3단계): 진 쪽은 다음 사람이 나오고, 이긴 사람은 체력을 조금 되찾고, 기력은 팀이 이어 받는다."""
import ast
from pathlib import Path

import pytest

from ministry_fighter import content, team
from ministry_fighter.inputs import InputFrame
from ministry_fighter.team import ROUND_GAP, TeamBout

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"
NEUTRAL = InputFrame()
MINE = ("climate", "defense", "climate")
THEIRS = ("defense", "climate", "defense")


@pytest.fixture(scope="module")
def characters():
    return content.load_edition(DATA).characters


def tick(bout: TeamBout, count: int = 1) -> None:
    for _ in range(count):
        bout.step(NEUTRAL, NEUTRAL)


def fighting(bout: TeamBout) -> TeamBout:
    """등장을 지나 겨루는 상태로."""
    for _ in range(600):                              # 무대 변신 + 보스 말풍선(285틱) + 등장
        if bout.match.phase == "fight":
            return bout
        tick(bout)
    raise AssertionError("등장이 끝나지 않았다")


def finish_round(bout: TeamBout, *, left: bool = False, right: bool = False) -> None:
    """지금 판을 끝내고(쓰러뜨릴 쪽의 체력을 0으로) 다음 판이 될 때까지 돌린다."""
    fighting(bout)
    for side, out in ((0, left), (1, right)):
        if out:
            bout.match.fighters[side].health = 0
    tick(bout, ROUND_GAP)


def test_team_module_does_not_use_qt_clock_or_random():
    tree = ast.parse(Path(team.__file__).read_text(encoding="utf-8"))
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert not names & {"PySide6", "time", "random", "security", "database"}


def test_a_bout_starts_with_both_first_members_entering(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    assert (bout.round, bout.slots, bout.finished, bout.result) == (0, (0, 0), False, None)
    assert [f.character.id for f in bout.match.fighters] == ["climate", "defense"]
    assert bout.match.phase == "intro" and all(f.state == "intro" for f in bout.match.fighters)
    assert bout.marks(0) == bout.marks(1) == (True, True, True)


def test_the_loser_is_replaced_and_the_winner_stays(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    finish_round(bout, right=True)
    assert (bout.round, bout.slots) == (1, (0, 1))
    assert [f.character.id for f in bout.match.fighters] == ["climate", "climate"]


@pytest.mark.parametrize("health, expected", [(100, 118), (130, 144)])
def test_the_winner_recovers_an_eighth_of_its_health(characters, health, expected):
    bout = fighting(TeamBout(characters, (MINE, THEIRS)))
    bout.match.fighters[0].health = health
    finish_round(bout, right=True)
    assert bout.match.fighters[0].health == expected            # 최대 체력 144의 1/8 = 18, 최대를 넘지 않는다


def test_meter_carries_over_for_both_teams(characters):
    bout = fighting(TeamBout(characters, (MINE, THEIRS)))
    bout.match.fighters[0].meter, bout.match.fighters[1].meter = 70, 30
    finish_round(bout, right=True)
    assert [f.meter for f in bout.match.fighters] == [70, 30]   # 진 팀의 다음 사람이 30을 이어 받는다


def test_only_the_newcomer_plays_its_intro(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    finish_round(bout, right=True)
    left, right = bout.match.fighters
    assert bout.match.phase == "intro" and left.state != "intro" and right.state == "intro"


def test_the_next_round_waits_two_seconds(characters):
    bout = fighting(TeamBout(characters, (MINE, THEIRS)))
    first = bout.match
    first.fighters[1].health = 0
    tick(bout)                                                  # 이 틱에 판이 끝난다
    assert first.phase == "over"
    tick(bout, ROUND_GAP - 2)
    assert bout.match is first                                  # 이긴 쪽이 기뻐하는 2초
    tick(bout)
    assert bout.match is not first and bout.round == 1


def test_a_drawn_round_sends_both_out(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    finish_round(bout, left=True, right=True)
    assert (bout.round, bout.slots) == (1, (1, 1))
    assert bout.match.phase == "intro" and all(f.state == "intro" for f in bout.match.fighters)


def test_the_bout_ends_when_a_team_runs_out(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    for _ in range(3):
        finish_round(bout, right=True)
    assert (bout.finished, bout.result) == (True, "left")
    assert bout.marks(0) == (True, True, True) and bout.marks(1) == (False, False, False)
    last, clock = bout.match, bout.match.tick
    tick(bout, 30)
    assert bout.match is last and bout.match.tick == clock      # 끝난 뒤에는 아무것도 하지 않는다


def test_both_teams_running_out_together_is_a_drawn_bout(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    for _ in range(3):
        finish_round(bout, left=True, right=True)
    assert (bout.finished, bout.result) == (True, "draw")


def test_the_outcome_is_known_on_the_deciding_knockout(characters):
    """겨루기를 끝내는 판이 끝난 그 틱에 결과가 정해진다(끝난 화면으로 가는 것은 ROUND_GAP 뒤). 창을 닫아도 남게."""
    bout = TeamBout(characters, (MINE, THEIRS))
    finish_round(bout, right=True)
    finish_round(bout, right=True)
    fighting(bout)
    bout.match.fighters[1].health = 0
    tick(bout)
    assert bout.match.phase == "over" and bout.decided == "left"
    assert (bout.finished, bout.result) == (False, None)
    tick(bout, ROUND_GAP - 1)
    assert (bout.finished, bout.result, bout.decided) == (True, "left", "left")


def test_a_knockout_that_does_not_end_the_bout_decides_nothing(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    fighting(bout)
    bout.match.fighters[0].health = 0
    tick(bout)
    assert bout.match.phase == "over" and bout.decided is None
    tick(bout, ROUND_GAP)
    assert (bout.round, bout.decided, bout.finished) == (1, None, False)
    drawn = TeamBout(characters, (MINE, THEIRS))
    for _ in range(2):
        finish_round(drawn, left=True, right=True)
    fighting(drawn)
    drawn.match.fighters[0].health = drawn.match.fighters[1].health = 0
    tick(drawn)
    assert drawn.decided == "draw" and not drawn.finished


def test_marks_follow_the_slots_even_with_repeated_characters(characters):
    bout = TeamBout(characters, (("climate", "climate", "defense"), THEIRS))
    finish_round(bout, left=True)
    assert bout.marks(0) == (False, True, True) and bout.slots == (1, 0)
    assert bout.match.fighters[0].character.id == "climate"


# ── 진 겨루기 이어 하기(2026-11-14 사용자 결정): 다시 겨룰 때 상대 팀은 이미 이긴 사람 다음부터 나온다 ──
def test_a_retried_bout_starts_past_the_rivals_already_beaten(characters):
    bout = TeamBout(characters, (MINE, ("climate", "climate", "defense")), start=(0, 2))
    assert bout.slots == (0, 2) and bout.teams[1] == ("climate", "climate", "defense")
    assert [f.character.id for f in bout.match.fighters] == ["climate", "defense"]
    assert bout.marks(0) == (True, True, True) and bout.marks(1) == (False, False, True)
    finish_round(bout, right=True)                              # 남은 한 사람만 이기면 끝난다
    assert (bout.finished, bout.result) == (True, "left")


@pytest.mark.parametrize("start", [(0, 3), (3, 0), (0, -1)])
def test_a_bout_cannot_start_with_nobody_left(characters, start):
    with pytest.raises(ValueError):
        TeamBout(characters, (MINE, THEIRS), start=start)


def test_knocked_out_counts_the_rivals_down_including_the_deciding_round(characters):
    bout = TeamBout(characters, (MINE, THEIRS), start=(0, 1))
    assert bout.knocked_out(1) == 1                             # 앞서 이긴 사람
    finish_round(bout, right=True)
    assert bout.knocked_out(1) == 2 and bout.knocked_out(0) == 0
    for _ in range(2):
        finish_round(bout, left=True)
    fighting(bout)
    bout.match.fighters[0].health = 0
    tick(bout)                                                  # 겨루기를 끝내는 판이 끝난 틱(아직 판 사이 2초)
    assert bout.decided == "right" and not bout.finished
    assert (bout.knocked_out(0), bout.knocked_out(1)) == (3, 2)
    tick(bout, ROUND_GAP)
    assert bout.finished and (bout.knocked_out(0), bout.knocked_out(1)) == (3, 2)


def test_knocked_out_counts_both_on_a_drawn_last_round(characters):
    bout = TeamBout(characters, (MINE, THEIRS), start=(0, 2))
    finish_round(bout, left=True)
    finish_round(bout, left=True)
    fighting(bout)
    bout.match.fighters[0].health = bout.match.fighters[1].health = 0
    tick(bout)
    assert bout.decided == "draw" and (bout.knocked_out(0), bout.knocked_out(1)) == (3, 3)


def test_a_normal_bout_takes_one_to_two_minutes():
    """보통 컴퓨터끼리 3대3 한 겨루기(등장·판 사이 2초 포함)가 1~2분.

    기후부·국방부 짝으로 지킨다. 체력 144(손질 2묶음 2026-11-17)에서 평균 6,199틱(약 1.7분)을 쟀다. 체력 240 때는
    10,995틱(약 3.1분)이라 2~3.5분을 지켰다. 대회 한 번(어림 21.8분)이 설계 3절 20~30분 안에 든다.
    """
    from tools import dev_ministry_fighter_balance as balance
    ticks = balance.bout_ticks("normal", 8, 0, ids=("climate", "defense"))
    assert 3600 <= sum(ticks) / len(ticks) <= 7200, ticks


# ── 진화 보스(진화 보스 설계 7절): 보스 쪽은 판을 이겨도 체력을 되찾지 않는다 ──

@pytest.mark.parametrize("recover, expected", [((True, True), 118), ((True, False), 100)])
def test_a_side_without_recovery_keeps_its_damage(characters, recover, expected):
    """3:1 보스전: 보스 쪽(recover 거짓)은 판을 이겨도 입은 피해가 남는다. 기력은 그대로 잇는다. 팀 표는 한 칸이다."""
    bout = fighting(TeamBout(characters, (MINE, ("defense",)), recover=recover))
    bout.match.fighters[1].health, bout.match.fighters[1].meter = 100, 40
    finish_round(bout, left=True)
    assert (bout.round, bout.slots) == (1, (1, 0))
    assert (bout.match.fighters[1].health, bout.match.fighters[1].meter) == (expected, 40)
    assert bout.marks(1) == (True,)


def test_bout_carries_health_with_the_new_maximum(characters):
    """손질 2묶음(체력 144) Review Focus 1: 이긴 사람은 18(144 // 8)을 되찾되 최대를 넘지 않고, 진 쪽 새 사람은 144로
    나온다. 3대1 보스(recover 거짓)는 되찾지 않고 이어 싸운다(372에서 깎인 그대로)."""
    bout = TeamBout(characters, (MINE, THEIRS))
    fighting(bout)
    bout.match.fighters[0].health = 100
    finish_round(bout, right=True)
    assert [fighter.health for fighter in bout.match.fighters] == [118, 144]
    fighting(bout)
    bout.match.fighters[0].health = 140
    finish_round(bout, right=True)
    assert [fighter.health for fighter in bout.match.fighters] == [144, 144]

    edition = content.load_edition(DATA)
    boss = TeamBout({**edition.characters, **edition.bosses}, (MINE, ("boss_finance",)), recover=(True, False))
    fighting(boss)
    assert boss.match.fighters[1].health == 372
    boss.match.fighters[1].health = 300
    finish_round(boss, left=True)
    assert [fighter.health for fighter in boss.match.fighters] == [144, 300]



# ── 팀 표를 얼굴로(2026-11-20 설계): 자리마다 (캐릭터, 지금·기다림·나감) ──
def test_lineup_starts_with_the_first_member_fighting(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    assert bout.lineup(0) == (("climate", "now"), ("defense", "wait"), ("climate", "wait"))
    assert bout.lineup(1) == (("defense", "now"), ("climate", "wait"), ("defense", "wait"))


def test_lineup_marks_the_loser_out_as_soon_as_the_round_ends(characters):
    """판 사이 2초(다음 사람이 아직 안 나온 때)에도 진 사람은 바로 나감, 다음 사람은 아직 기다림."""
    bout = fighting(TeamBout(characters, (MINE, THEIRS)))
    bout.match.fighters[0].health = 0
    tick(bout)
    assert bout.match.phase == "over" and bout.slots == (0, 0)
    assert [state for _, state in bout.lineup(0)] == ["out", "wait", "wait"]
    assert [state for _, state in bout.lineup(1)] == ["now", "wait", "wait"]
    tick(bout, ROUND_GAP)
    assert [state for _, state in bout.lineup(0)] == ["out", "now", "wait"]


def test_lineup_after_a_lost_bout_is_all_out(characters):
    bout = TeamBout(characters, (MINE, THEIRS))
    for _ in range(3):
        finish_round(bout, left=True)
    assert (bout.finished, bout.result) == (True, "right")
    assert [state for _, state in bout.lineup(0)] == ["out", "out", "out"]
    assert [state for _, state in bout.lineup(1)] == ["now", "wait", "wait"]


def test_lineup_follows_slots_with_repeated_characters(characters):
    bout = TeamBout(characters, (("climate", "climate", "defense"), THEIRS))
    finish_round(bout, left=True)
    assert bout.lineup(0) == (("climate", "out"), ("climate", "now"), ("defense", "wait"))


def test_lineup_of_a_retried_bout_shows_the_skipped_rivals_out(characters):
    bout = TeamBout(characters, (MINE, ("climate", "climate", "defense")), start=(0, 2))
    assert bout.lineup(1) == (("climate", "out"), ("climate", "out"), ("defense", "now"))


def test_lineup_of_a_boss_side_has_one_member(characters):
    bout = TeamBout(characters, (MINE, ("defense",)), recover=(True, False))
    assert bout.lineup(1) == (("defense", "now"),)


# ── 맞수 연출(손질 다섯 설계 6.2절, 2026-11-25) ──
def _rival_bout(characters, teams, **options):
    from ministry_fighter import content as content_module
    edition = content_module.load_edition(DATA)
    return TeamBout(characters, teams, rivals=edition.rivals, **options)


@pytest.mark.parametrize("teams, first_side", [
    ((("climate", "defense", "budget"), ("industry", "labor", "sme")), 0),
    ((("industry", "defense", "budget"), ("climate", "labor", "sme")), 1),    # 먼저 말하는 쪽은 자리와 무관하게 기후부
])
def test_rival_prelude_on_first_meeting(characters, teams, first_side):
    bout = _rival_bout(characters, teams)
    show = bout.match.prelude
    assert show is not None and show.kind == "rival"
    assert show.speakers == ((first_side, "굴뚝 연기부터 줄이시죠!"), (1 - first_side, "공장은 돌아가야죠!"))


def test_rival_prelude_once_per_bout_even_for_a_staying_fighter(characters):
    """판을 이겨 남은 기후부가 새로 나온 산업부를 만나도 한 번 나온다. 거울판(같은 캐릭터끼리)과 맞수 아닌 판은 없다."""
    bout = _rival_bout(characters, (("climate", "defense", "budget"), ("defense", "industry", "industry")))
    assert bout.match.prelude is None                                    # 기후부 대 국방부: 맞수 아님
    finish_round(bout, right=True)                                       # 기후부가 남고 산업부가 나온다
    assert bout.match.prelude is not None and bout.match.prelude.kind == "rival"
    finish_round(bout, left=True)                                        # 국방부가 나와 산업부와: 맞수 아님
    assert bout.match.prelude is None


def test_the_same_pair_does_not_repeat_in_a_bout(characters):
    bout = _rival_bout(characters, (("climate", "climate", "budget"), ("industry", "defense", "sme")))
    assert bout.match.prelude is not None
    finish_round(bout, left=True)                                        # 둘째 기후부가 산업부를 다시 만난다
    assert bout.match.prelude is None


def test_mirror_and_no_rivals_mean_no_prelude(characters):
    assert _rival_bout(characters, (("climate",) * 3, ("climate",) * 3)).match.prelude is None
    assert TeamBout(characters, (("climate", "defense", "budget"), ("industry", "labor", "sme"))).match.prelude is None


# ── 무대 변신(손질 다섯 설계 7.1절, 2026-11-25) ──
def test_evolve_prelude_only_on_the_first_round():
    """보스 회전 첫 판에만: 오른쪽(보스 자리)에 원래 모습(기획처)이 0~104틱, 105틱부터 보스. 다음 판에는 없다.
    맞수 짝이 겹쳐도(복지부 ↔ 기획처는 보스가 아니라 바탕) 무대 변신이 이긴다."""
    from ministry_fighter import content as content_module, prelude
    edition = content_module.load_edition(DATA)
    bout = TeamBout(edition.fighters, (("welfare", "defense", "climate"), ("boss_budget",)),
                    recover=(True, False), rivals=edition.rivals, evolve=edition.characters["budget"])
    show = bout.match.prelude
    assert show.kind == "evolve" and show.side == 1 and show.base.id == "budget"
    boss = bout.match.fighters[1]
    assert boss.character.id == "boss_budget" and boss.shown.id == "budget"
    tick(bout, prelude.EVOLVE_SWAP - 1)
    assert boss.shown.id == "budget"
    tick(bout)
    assert boss.shown.id == "boss_budget"
    finish_round(bout, left=True)
    assert bout.match.prelude is None


# ── 보스 말풍선(보스 말풍선 설계 5.1절, 2026-11-27) ──
BOSS_TALK = ((1, "이 대회의 마지막 결재는 제가 합니다."), (0, "복지 예산부터 결재요!"))


def _boss_bout(evolve: bool):
    from ministry_fighter import content as content_module
    edition = content_module.load_edition(DATA)
    return TeamBout(edition.fighters, (("welfare", "defense", "climate"), ("boss_budget",)), recover=(True, False),
                    rivals=edition.rivals, evolve=edition.characters["budget"] if evolve else None, talk=BOSS_TALK)


def test_boss_talk_after_evolve_on_the_first_round():
    show = _boss_bout(evolve=True).match.prelude
    assert show.kind == "evolve" and show.base.id == "budget" and show.speakers == BOSS_TALK and show.length == 285


def test_boss_talk_without_evolve_on_retry():
    show = _boss_bout(evolve=False).match.prelude
    assert show.kind == "talk" and show.speakers == BOSS_TALK and show.length == 180


@pytest.mark.parametrize("evolve", [True, False])
def test_boss_talk_only_on_the_first_round(evolve):
    bout = _boss_bout(evolve)
    finish_round(bout, left=True)                        # 첫 사람이 지고 둘째 사람이 나온다
    assert bout.match.prelude is None
