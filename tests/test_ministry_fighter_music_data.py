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
ONCE = {"versus": (1.0, 3.0), "evolve": (3.0, 6.5), "win": (3.0, 4.0), "lose": (3.0, 4.0)}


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
