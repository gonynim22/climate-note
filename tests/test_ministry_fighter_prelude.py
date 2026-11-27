"""「정부대전」 겨루기 앞 연출(ministry_fighter/prelude, 손질 다섯 설계 5~7절): 시간표·그릴 캐릭터와 장·말풍선 글·소리."""
from pathlib import Path

import pytest

from ministry_fighter import content, prelude
from ministry_fighter.content import STATE_FRAMES

DATA = Path(__file__).resolve().parent.parent / "ministry_fighter" / "data"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(DATA)


def _rival(first_side: int = 0) -> prelude.Prelude:
    return prelude.rival(((first_side, "굴뚝 연기부터 줄이시죠!"), (1 - first_side, "공장은 돌아가야죠!")))


def test_prelude_length():
    assert _rival().length == prelude.RIVAL_TICKS == 150
    assert prelude.evolve(1, None).length == prelude.EVOLVE_TICKS == 150


def test_rival_timeline():
    """15틱 전에는 말풍선이 없고, 15~79 첫째, 80~144 둘째, 145부터 없다. 글은 2틱에 한 글자씩 나온다."""
    show = _rival(first_side=1)
    assert prelude.speech(show, 14, True) is None
    assert prelude.speech(show, 15, True) == (1, "굴")
    assert prelude.speech(show, 17, True) == (1, "굴뚝")
    assert prelude.speech(show, 79, True) == (1, "굴뚝 연기부터 줄이시죠!")
    assert prelude.speech(show, 80, True) == (0, "공")
    assert prelude.speech(show, 144, True) == (0, "공장은 돌아가야죠!")
    assert prelude.speech(show, 145, True) is None


def test_rival_speech_comes_whole_without_motion():
    assert prelude.speech(_rival(), 15, False) == (0, "굴뚝 연기부터 줄이시죠!")
    assert prelude.speech(_rival(), 80, False) == (1, "공장은 돌아가야죠!")


def test_rival_poses_speaker_in_win():
    """말하는 쪽은 승리 자세(지금 있는 win 그림), 듣는 쪽은 서 있기. 말이 끝나면 둘 다 서 있기."""
    show = _rival(first_side=0)
    assert prelude.pose(show, 0, 20) == ("win", (20 - prelude.FIRST_FROM) // 5 % STATE_FRAMES["win"])
    assert prelude.pose(show, 1, 20)[0] == "idle"
    assert prelude.pose(show, 1, 90) == ("win", (90 - prelude.SECOND_FROM) // 5 % STATE_FRAMES["win"])
    assert prelude.pose(show, 0, 90)[0] == "idle"
    assert prelude.pose(show, 0, 146)[0] == prelude.pose(show, 1, 146)[0] == "idle"
    assert prelude.pose(show, 0, 3) == ("idle", 0)


def test_rival_looks_stay_themselves():
    assert all(prelude.look(_rival(), side, tick) is None for side in (0, 1) for tick in range(0, 150, 7))


def test_evolve_look_swaps_at_105(edition):
    base = edition.characters["budget"]
    show = prelude.evolve(1, base)
    assert prelude.EVOLVE_SWAP == 105
    assert prelude.look(show, 1, 0) is base and prelude.look(show, 1, 104) is base
    assert prelude.look(show, 1, 105) is None and prelude.look(show, 0, 50) is None
    assert prelude.pose(show, 1, 50)[0] == prelude.pose(show, 0, 50)[0] == "idle"
    assert prelude.speech(show, 50, True) is None


def test_prelude_sounds():
    show = _rival()
    heard = {tick: prelude.sounds(show, tick) for tick in range(150) if prelude.sounds(show, tick)}
    assert heard == {prelude.FIRST_FROM: ("taunt",), prelude.SECOND_FROM: ("taunt",)}
    evolved = prelude.evolve(1, None)
    heard = {tick: prelude.sounds(evolved, tick) for tick in range(150) if prelude.sounds(evolved, tick)}
    assert heard == {prelude.EVOLVE_SWAP: ("transform",)}


def test_rival_needs_two_speakers_on_both_sides():
    with pytest.raises(ValueError):
        prelude.rival(((0, "가"), (0, "나")))
    with pytest.raises(ValueError):
        prelude.rival(((0, "가"),))


def test_glow_shape_is_shared_with_the_ending():
    """무대 변신과 엔딩 장면 ①(보스 → 원래 모습)은 같은 빛 모양을 쓴다(설계 7.1, 상수는 한 곳)."""
    from ministry_fighter import ending_scenes
    assert ending_scenes.GLOW_SHAPE is prelude.GLOW_SHAPE and ending_scenes.GLOW_PEAK == prelude.GLOW_PEAK


# ── 보스 말풍선(보스 말풍선 설계 5절, 2026-11-27) ──

FINANCE_LINE = "여기까지 오셨군요. 이제 제대로 셈해 봅시다."
BUDGET_LINE = "이 대회의 마지막 결재는 제가 합니다."


def test_talk_timeline():
    show = prelude.talk(((1, FINANCE_LINE), (0, "제 주판이 더 빠릅니다!")))
    assert show.kind == "talk" and show.length == prelude.TALK_TICKS == 200
    assert prelude.speech(show, 14, True) is None
    assert prelude.speech(show, 15, True) == (1, "여")
    assert prelude.speech(show, 129, True) == (1, FINANCE_LINE)
    assert prelude.speech(show, 130, True) == (0, "제")
    assert prelude.speech(show, 194, True) == (0, "제 주판이 더 빠릅니다!")
    assert prelude.speech(show, 195, True) is None
    assert prelude.pose(show, 1, 20)[0] == "win" and prelude.pose(show, 0, 20)[0] == "idle"
    assert prelude.pose(show, 0, 140)[0] == "win" and prelude.pose(show, 1, 140)[0] == "idle"
    assert prelude.look(show, 1, 0) is None and prelude.look(show, 0, 0) is None


def test_evolve_with_talk_speaks_after_the_glow_starts_to_fade(edition):
    base = edition.characters["budget"]
    show = prelude.evolve(1, base, ((1, BUDGET_LINE), (0, "그 결재, 제가 올렸죠!")))
    assert show.length == prelude.EVOLVE_TALK_TICKS == 305
    assert prelude.speech(show, 119, True) is None and prelude.speech(show, 120, True) == (1, "이")
    assert prelude.speech(show, 234, True)[0] == 1 and prelude.speech(show, 235, True) == (0, "그")
    assert prelude.speech(show, 299, True)[0] == 0 and prelude.speech(show, 300, True) is None
    assert prelude.look(show, 1, 104) is base and prelude.look(show, 1, 105) is None
    assert prelude.pose(show, 1, 130)[0] == "win"


def test_evolve_without_talk_is_unchanged(edition):
    show = prelude.evolve(1, edition.characters["budget"])
    assert show.length == prelude.EVOLVE_TICKS == 150
    assert all(prelude.speech(show, tick, True) is None for tick in range(show.length))


def test_talk_with_one_speaker():
    show = prelude.talk(((1, BUDGET_LINE),))
    assert prelude.speech(show, 129, True)[0] == 1
    assert prelude.speech(show, 130, True) is None and prelude.pose(show, 0, 140)[0] == "idle"
    assert [t for t in range(show.length) if prelude.sounds(show, t)] == [prelude.TALK_FIRST]


def test_split_line():
    assert prelude.split_line("제 주판이 더 빠릅니다!") == ("제 주판이 더 빠릅니다!",)
    assert prelude.split_line(FINANCE_LINE) == ("여기까지 오셨군요.", "이제 제대로 셈해 봅시다.")
    assert prelude.split_line(BUDGET_LINE) == ("이 대회의 마지막", "결재는 제가 합니다.")


def test_bubble_lines_follow_the_split():
    assert prelude.bubble_lines(FINANCE_LINE, "여기") == ("여기",)
    assert prelude.bubble_lines(FINANCE_LINE, "여기까지 오셨군요.") == ("여기까지 오셨군요.",)
    assert prelude.bubble_lines(FINANCE_LINE, "여기까지 오셨군요. ") == ("여기까지 오셨군요.",)
    assert prelude.bubble_lines(FINANCE_LINE, "여기까지 오셨군요. 이") == ("여기까지 오셨군요.", "이")
    assert prelude.bubble_lines(FINANCE_LINE, FINANCE_LINE) == ("여기까지 오셨군요.", "이제 제대로 셈해 봅시다.")
    assert prelude.bubble_lines("공장은 돌아가야죠!", "공장") == ("공장",)


def test_boss_bubble_without_motion_shows_both_lines_whole():
    show = prelude.talk(((1, FINANCE_LINE), (0, "제 주판이 더 빠릅니다!")))
    assert prelude.speech(show, prelude.TALK_FIRST, False) == (1, FINANCE_LINE)
    assert show.length == prelude.TALK_TICKS


def test_talk_sounds():
    show = prelude.talk(((1, BUDGET_LINE), (0, "그 결재, 제가 올렸죠!")))
    assert [t for t in range(show.length) if prelude.sounds(show, t)] == [prelude.TALK_FIRST, prelude.TALK_SECOND]
    assert prelude.sounds(show, prelude.TALK_FIRST) == ("speak",)
    evolved = prelude.evolve(1, None, ((1, BUDGET_LINE), (0, "그 결재, 제가 올렸죠!")))
    heard = {t: prelude.sounds(evolved, t) for t in range(evolved.length) if prelude.sounds(evolved, t)}
    assert heard == {prelude.EVOLVE_SWAP: ("transform",), prelude.EVOLVE_TALK_FIRST: ("speak",),
                     prelude.EVOLVE_TALK_SECOND: ("speak",)}


@pytest.mark.parametrize("speakers", [(), ((1, "가"), (1, "나")), ((0, "가"), (1, "나"), (0, "다"))])
def test_talk_needs_one_or_two_speakers_on_both_sides(speakers):
    with pytest.raises(ValueError):
        prelude.talk(speakers)


@pytest.mark.parametrize("line, rows", [
    ("가나다라마바사아자차카타파하. ", ("가나다라마바사아자차카타파하.",)),          # '. '로 끝나도 빈 줄이 없다(검토 사소 1)
    ("가. 나다라마바사 아자차카타파하거너더러", ("가. 나다라마바사", "아자차카타파하거너더러")),   # 앞쪽 '. '는 가운데로
    ("가나다라마바사아자차카타파하거너", ("가나다라마바사아자차카타파하거너",)),          # 띄어쓰기 없으면 한 줄
    ("가나다라마바사아자차카타파하", ("가나다라마바사아자차카타파하",)),              # 딱 14자
])
def test_split_line_edges(line, rows):
    assert prelude.split_line(line) == rows


def test_reading_time_after_the_longest_shipped_boss_line(edition):
    """가장 긴 보스 대사도 글이 다 나온 뒤 1초(48틱) 넘게 머문다(검토 사소 3)."""
    longest = max(len(line) for line in edition.boss_lines.values())
    typed = (longest - 1) * prelude.CHAR_TICKS + 1
    assert prelude.TALK_SECOND - prelude.TALK_FIRST - typed > 48
    assert prelude.EVOLVE_TALK_SECOND - prelude.EVOLVE_TALK_FIRST - typed > 48
