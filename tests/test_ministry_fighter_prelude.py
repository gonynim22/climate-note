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
