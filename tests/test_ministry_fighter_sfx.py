"""「정부대전」 효과음 합성(ministry_fighter/sfx, 효과음 설계 4.4절): 열두 가지 이름·우선, 길이·최고 크기·딸깍 없음·같은 출력."""
import numpy as np
import pytest

from ministry_fighter import sfx
from ministry_fighter.synth import PEAK, RATE


def _samples(data: bytes) -> np.ndarray:
    return np.frombuffer(data, dtype="<i2").astype(np.int64)


def test_priorities_follow_the_design_table():
    assert sfx.NAMES == ("hit_light", "hit_heavy", "block", "throw", "down", "counter", "shot", "special", "crash", "bell",
                         "taunt", "transform", "speak")              # 겨루기 앞 연출 셋(손질 다섯 2026-11-25, 보스 말풍선 11-27)
    assert sfx.PRIORITY == {"hit_light": 2, "hit_heavy": 3, "block": 1, "throw": 3, "down": 2, "counter": 4, "shot": 1,
                            "special": 4, "crash": 5, "bell": 5, "taunt": 2, "transform": 4,
                            "speak": 2}


def test_prelude_sounds_are_known_effects():
    """앞 연출이 내는 소리 이름(prelude.sounds)은 모두 굽는 효과음이다."""
    from ministry_fighter import prelude
    heard = {name for show in (prelude.rival(((0, "가"), (1, "나"))), prelude.evolve(1, None, ((1, "가"), (0, "나"))),
                               prelude.talk(((1, "가"),)))
             for tick in range(show.length) for name in prelude.sounds(show, tick)}
    assert heard == {"taunt", "transform", "speak"} and heard <= set(sfx.NAMES)


@pytest.mark.parametrize("name", sfx.NAMES)
@pytest.mark.parametrize("gain", [1.0, 0.55])
def test_every_sound_renders_short_and_within_peak(name, gain):
    pcm = sfx.render(name, gain)
    wave = _samples(pcm.intro)
    assert pcm.loop is None and pcm.rate == RATE
    assert 0 < sfx.seconds(pcm) <= 0.8 and sfx.seconds(pcm) == len(wave) / RATE
    assert np.abs(wave).max() <= round(PEAK * gain * 32767) + 1
    assert np.abs(wave).max() >= 0.2 * PEAK * gain * 32767            # 들릴 만큼은 크다
    assert abs(wave[0]) <= 64 and abs(wave[-1]) <= 64                 # 딸깍 없이 0에서 시작해 0으로 사라진다


def test_taunt_crackles_like_lightning():
    """맞수 말풍선 소리(설계 6.4): 앞 0.15초에 번개 잡음 '지지직'이 섞여 영점 교차가 많고(초당 6,000 넘게) 0.3초 이상 간다."""
    pcm = sfx.render("taunt")
    head = _samples(pcm.intro)[: int(0.15 * RATE)]
    crossings = np.count_nonzero(np.diff(np.signbit(head))) / 0.15
    assert crossings > 6000 and sfx.seconds(pcm) >= 0.3


def test_sounds_are_the_same_bytes_each_time():
    assert sfx.render_all(0.55) == sfx.render_all(0.55)
    assert set(sfx.render_all()) == set(sfx.NAMES)


def test_sounds_differ_from_each_other():
    baked = sfx.render_all()
    assert len({pcm.intro for pcm in baked.values()}) == len(sfx.NAMES)


def test_an_unknown_name_is_refused():
    with pytest.raises(KeyError):
        sfx.render("whoosh")
