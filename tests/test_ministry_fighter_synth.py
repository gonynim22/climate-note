"""「정부대전」 칩튠 합성(ministry_fighter/synth, 음악 설계 7절): 길이·되풀이 이음매·최고 크기·딸깍 없음·같은 출력."""
import sys

import numpy as np
import pytest

from ministry_fighter.midi import PPQ, Note, Song
from ministry_fighter.synth import PEAK, RATE, RELEASE, Pcm, SynthError, render

TEMPO = 500_000          # 박당 0.5초 → 1틱 = 1/960초


def _ticks(seconds: float) -> int:
    return round(seconds * 960)


def _samples(pcm_bytes: bytes) -> np.ndarray:
    return np.frombuffer(pcm_bytes, dtype="<i2").astype(np.int64)


def song_with_loop(intro_seconds: float, loop_seconds: float, notes=()) -> Song:
    start, end = _ticks(intro_seconds), _ticks(intro_seconds + loop_seconds)
    return Song(PPQ, ((0, TEMPO),), tuple(notes), end, (start, end))


def one_shot(notes, seconds: float) -> Song:
    return Song(PPQ, ((0, TEMPO),), tuple(notes), _ticks(seconds), None)


def test_intro_holds_first_pass_and_loop_holds_the_repeat():
    pcm = render(song_with_loop(0.5, 1.0, [Note(0, 72, 100, 0, 240), Note(2, 45, 100, 480, 480)]))
    assert isinstance(pcm, Pcm) and pcm.rate == RATE
    assert len(pcm.intro) == 2 * round(1.5 * RATE)      # 앞부분 + 첫 되풀이(설계 7절, 이음매를 잇는 판단)
    assert len(pcm.loop) == 2 * round(1.0 * RATE)


def test_peak_stays_under_limit():
    loud = [Note(channel, pitch, 127, 0, 960) for channel, pitch in ((0, 76), (1, 72), (2, 40), (3, 84))]
    loud += [Note(9, drum, 127, 0, 120) for drum in (36, 38, 42, 46, 49)]
    samples = _samples(render(one_shot(loud, 1.0)).intro)
    assert np.abs(samples).max() <= PEAK * 32767 + 1
    assert np.abs(samples).max() > 0.2 * 32767          # 눌러도 소리는 남는다


def test_loop_seam_has_no_jump():
    # 삼각파 음 하나가 되풀이 구간을 꼭 채운다: 끝 → 처음(첫 판 → 되풀이, 되풀이 → 되풀이)이 이웃 표본처럼 이어진다
    pcm = render(song_with_loop(0.25, 1.0, [Note(2, 45, 110, _ticks(0.25), _ticks(1.0))]))
    first, loop = _samples(pcm.intro), _samples(pcm.loop)
    inside = np.abs(np.diff(loop)).max()
    assert abs(loop[0] - loop[-1]) <= inside
    assert abs(loop[0] - first[-1]) <= inside


def test_tail_past_loop_end_wraps_to_loop_start():
    # 되풀이 끝에서 울린 큰북 꼬리는 되풀이 처음에 이어 들린다(되풀이 처음 0.1초는 다른 음이 없다)
    pcm = render(song_with_loop(0.0, 1.0, [Note(9, 49, 120, _ticks(0.98), 10), Note(0, 72, 100, _ticks(0.5), 100)]))
    head = _samples(pcm.loop)[: round(0.1 * RATE)]
    assert np.abs(head).max() > 100


def test_intro_tail_does_not_repeat_in_loop():
    # 앞부분 마지막 크래시의 꼬리는 첫 판에만 있고 되풀이에는 없다
    crash = Note(9, 49, 127, _ticks(0.45), 40)
    pcm = render(song_with_loop(0.5, 1.0, [crash, Note(0, 72, 100, _ticks(1.0), 100)]))
    assert np.abs(_samples(pcm.intro)[round(0.5 * RATE): round(0.6 * RATE)]).max() > 100
    assert np.abs(_samples(pcm.loop)[: round(0.1 * RATE)]).max() == 0


def test_notes_start_and_end_without_click():
    samples = _samples(render(one_shot([Note(0, 69, 120, _ticks(0.1), _ticks(0.3))], 0.6)).intro)
    start, stop = round(0.1 * RATE), round(0.4 * RATE)
    assert np.abs(samples[:start]).max() == 0
    assert abs(samples[start]) < 0.02 * 32767                     # 어택은 0에서 시작한다
    assert np.abs(samples[stop + round(RELEASE * RATE) + 2:]).max() == 0
    assert np.abs(np.diff(samples[stop - 5: stop + round(RELEASE * RATE)])).max() < 0.5 * 32767


def test_pitch_is_equal_temperament():
    samples = _samples(render(one_shot([Note(0, 69, 100, 0, _ticks(1.0))], 1.0)).intro)   # A4 = 440Hz
    middle = samples[round(0.25 * RATE): round(0.75 * RATE)]
    rising = np.count_nonzero((middle[:-1] < 0) & (middle[1:] >= 0))
    assert 215 <= rising <= 225


def test_same_song_same_bytes():
    notes = [Note(9, drum, 100, index * 120, 60) for index, drum in enumerate((36, 38, 42, 46, 49))]
    notes.append(Note(3, 80, 90, 0, 480))
    song = song_with_loop(0.25, 0.75, notes)
    assert render(song) == render(song)


def test_one_shot_has_no_loop_and_keeps_its_tail():
    pcm = render(one_shot([Note(9, 49, 120, _ticks(0.9), 50)], 1.0))   # 크래시가 곡 끝 뒤로 울린다
    assert pcm.loop is None
    assert len(pcm.intro) > 2 * round(1.0 * RATE)


def test_unknown_channel_and_drum_are_ignored():
    base = [Note(0, 72, 100, 0, 480)]
    noisy = base + [Note(5, 60, 100, 0, 480), Note(9, 40, 100, 0, 120)]
    assert render(one_shot(noisy, 0.6)) == render(one_shot(base, 0.6))


def test_missing_numpy_raises_synth_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "numpy", None)
    with pytest.raises(SynthError):
        render(one_shot([Note(0, 72, 100, 0, 480)], 0.6))


def test_drums_need_no_numpy_random(monkeypatch):
    """북 잡음은 numpy.random 없이 정수 섞기로 만든다(EXE에 숨은 의존을 늘리지 않는다, 최종 검토 I2)."""
    song = one_shot([Note(9, drum, 100, index * 120, 60) for index, drum in enumerate((36, 38, 42, 46, 49))], 1.0)
    before = render(song)
    monkeypatch.setattr(np, "random", None)
    assert render(song) == before
    noise = np.frombuffer(render(one_shot([Note(9, 49, 127, 0, 60)], 0.7)).intro, "<i2")
    assert np.abs(noise).max() > 1000 and abs(float(noise.mean())) < 200       # 잡음답게 고르게 흩어진다
