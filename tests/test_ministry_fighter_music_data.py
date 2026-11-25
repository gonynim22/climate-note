"""「정부대전」 곡 자료(ministry_fighter/data/music, 음악 설계 4·6절): 저장소의 .mid가 곡 짓는 도구의 결과와 같고,
모두 읽히고 구워지며, 길이가 설계 범위 안이다."""
from pathlib import Path

import pytest

from ministry_fighter import midi, synth
from tools import dev_ministry_fighter_music as music_tool
from tools.ministry_fighter_music import SONGS

ROOT = Path(__file__).resolve().parents[1]
MUSIC = ROOT / "ministry_fighter" / "data" / "music"

# 되풀이 곡: 되풀이 구간 길이(초) 범위. 한 번 트는 곡: 곡 길이(초) 범위(설계 4절 표)
LOOPED = {"title": (40, 60), "pick": (30, 45), "stage_assembly": (45, 75), "stage_sejong": (45, 75),
          "stage_parade": (45, 75), "stage_river": (45, 75), "stage_gym": (45, 75), "stage_cyber": (45, 75)}
ONCE = {"versus": (1.0, 3.0), "evolve": (6.0, 8.5), "win": (3.0, 4.0), "lose": (3.0, 4.0), "teaser": (19.5, 21.5)}


def test_music_files_match_compose_script(capsys):
    assert music_tool.main(["--check"]) == 0, capsys.readouterr().out


def test_every_music_file_reads_and_renders():
    files = sorted(MUSIC.glob("*.mid"))
    assert {path.stem for path in files} == set(SONGS)
    for path in files:
        song = midi.read(path.read_bytes())
        pcm = synth.render(song)
        assert pcm.intro, path.name
        assert (song.loop is not None) == (path.stem in LOOPED or path.stem == "ending"), path.name


@pytest.mark.parametrize("ident", sorted(SONGS))
def test_song_lengths_in_spec_range(ident):
    song = SONGS[ident]()
    if ident in LOOPED:
        low, high = LOOPED[ident]
        start, end = song.loop
        assert low <= midi.seconds_at(song, end) - midi.seconds_at(song, start) <= high
    elif ident in ONCE:
        low, high = ONCE[ident]
        assert low <= midi.seconds_at(song, song.end) <= high


def test_channels_are_the_chip_voices():
    for ident, make in SONGS.items():
        assert {note.channel for note in make().notes} <= set(synth.VOICES) | {synth.DRUM_CHANNEL}, ident
        drums = {note.pitch for note in make().notes if note.channel == synth.DRUM_CHANNEL}
        assert drums <= set(synth.DRUMS), ident


def test_preview_writes_wav(tmp_path):
    assert music_tool.main(["--preview", str(tmp_path), "title"]) == 0
    wav = tmp_path / "title.wav"
    assert wav.read_bytes()[:4] == b"RIFF"
    song = SONGS["title"]()
    start, end = song.loop
    expected = midi.seconds_at(song, end) + midi.seconds_at(song, end) - midi.seconds_at(song, start)   # 첫 판 + 되풀이 한 번 더
    assert abs((wav.stat().st_size - 44) / 2 / synth.RATE - expected) < 0.01


def test_every_track_of_the_cue_table_has_a_song():
    from ministry_fighter.cues import TRACKS
    assert set(SONGS) == set(TRACKS)


def test_ending_first_pass_matches_the_ending_scene():
    """엔딩 곡: 처음 한 번(되풀이 앞)이 엔딩 장면 길이(ending.json length, 60틱 = 1초)와 3초 안으로 같고, 그 뒤는
    우승 화면에서 되풀이한다(음악 설계 4절)."""
    import json
    from ministry_fighter.ending import TEASER_TICKS
    raw = json.loads((ROOT / "ministry_fighter" / "data" / "2026" / "ending" / "ending.json").read_text(encoding="utf-8"))
    length = (raw["length"] - (TEASER_TICKS if "teaser" in raw else 0)) / 60     # 2027 예고 동안 엔딩 곡은 멈춰 있다
    song = SONGS["ending"]()
    assert song.loop is not None
    assert abs(midi.seconds_at(song, song.loop[0]) - length) <= 3
    assert 15 <= midi.seconds_at(song, song.loop[1]) - midi.seconds_at(song, song.loop[0]) <= 45


def test_evolve_song_hits_on_the_flash():
    """진화 곡(손질 다섯 7.2절 8.5초 장면): 가장 큰 1/10초가 번쩍(5.0~5.5초) 안이고, 장면 안에 끝난다."""
    import numpy as np
    from ministry_fighter import evolution
    pcm = synth.render(SONGS["evolve"]())
    samples = np.frombuffer(pcm.intro, "<i2").astype(float)
    window = synth.RATE // 10
    loudness = [np.sqrt((samples[start:start + window] ** 2).mean()) for start in range(0, len(samples) - window, window)]
    loudest = loudness.index(max(loudness)) * 0.1
    assert evolution.FLASH_START / 60 - 0.05 <= loudest <= evolution.FLASH_END / 60 + 0.25, loudest
    assert len(samples) / synth.RATE <= evolution.LENGTH / 60


def test_teaser_song_crackles_with_the_picture_glitches():
    """예고 곡의 짧은 지직이 화면의 그림 깨짐(ending_scenes.GLITCHES, 1박 = 60틱)과 같은 박에 난다(손질 다섯 8절)."""
    from ministry_fighter import ending_scenes
    from tools.ministry_fighter_music import teaser
    assert teaser.GLITCH_BEATS == tuple(start / 60 for start, _ in ending_scenes.GLITCHES)


def test_teaser_song_fits_the_teaser_and_stays_quiet():
    """예고 곡(2026-11-19 '미스터리한 곡을 아주 작게'): 예고 구간 안에 끝나고(크레딧이 다시 굴러갈 때 엔딩 곡과 겹치지 않게
    마지막 1초는 조용), 소리는 엔딩 곡의 절반 아래(RMS)."""
    import numpy as np
    from ministry_fighter.ending import TEASER_TICKS
    teaser, ending = (synth.render(SONGS[ident]()) for ident in ("teaser", "ending"))
    samples = np.frombuffer(teaser.intro, "<i2").astype(float)
    assert teaser.loop is None and TEASER_TICKS / 60 - 1 <= len(samples) / synth.RATE <= TEASER_TICKS / 60
    assert not np.abs(samples[-synth.RATE:]).max() > 0
    loud = np.frombuffer(ending.intro, "<i2").astype(float)
    assert 0 < np.sqrt((samples ** 2).mean()) < 0.5 * np.sqrt((loud ** 2).mean())
