"""「정부대전」 미디 파일 읽기·쓰기(ministry_fighter/midi, 음악 설계 6절): 표준 미디 파일 형식 1, 템포·표식·음만."""
import struct

import pytest

from ministry_fighter.midi import LOOP_END, LOOP_START, PPQ, MidiError, Note, Song, read, seconds_at, write


def _file(*tracks: bytes, ppq: int = PPQ, kind: int = 1) -> bytes:
    head = b"MThd" + struct.pack(">IHHH", 6, kind, len(tracks), ppq)
    return head + b"".join(b"MTrk" + struct.pack(">I", len(body)) + body for body in tracks)


def test_round_trip_keeps_notes_tempo_and_loop():
    song = Song(PPQ, ((0, 500_000), (960, 400_000)), (Note(0, 72, 100, 0, 240), Note(9, 38, 90, 480, 60)),
                1920, (480, 1920))
    assert read(write(song)) == song


def test_round_trip_many_channels_and_overlapping_notes():
    notes = (Note(0, 60, 100, 0, 480), Note(0, 64, 90, 0, 240), Note(2, 36, 127, 0, 960), Note(3, 79, 70, 240, 30),
             Note(0, 60, 80, 480, 480))
    song = Song(PPQ, ((0, 500_000),), notes, 960, None)
    assert read(write(song)) == song


def test_reads_running_status_and_velocity_zero_as_note_off():
    # 델타 0 note on C4(64) → 델타 120 running status C4 velocity 0(끔) → 끝
    body = bytes([0x00, 0x90, 0x3C, 0x40, 0x78, 0x3C, 0x00, 0x00, 0xFF, 0x2F, 0x00])
    song = read(_file(body, kind=0))
    assert song.notes == (Note(0, 60, 64, 0, 120),)
    assert song.tempos == ((0, 500_000),)     # 템포가 없으면 박당 0.5초(미디 기본)
    assert song.end == 120


def test_skips_controllers_program_change_and_sysex():
    body = bytes([0x00, 0xC1, 0x05,             # 프로그램 바꾸기(데이터 1바이트)
                  0x00, 0xB1, 0x07, 0x64,       # 조절 신호(데이터 2바이트)
                  0x00, 0xF0, 0x02, 0x7E, 0xF7,  # SysEx(길이 2)
                  0x00, 0x91, 0x40, 0x50, 0x60, 0x81, 0x40, 0x00,  # 채널 2 note on/off
                  0x00, 0xFF, 0x2F, 0x00])
    assert read(_file(body, kind=0)).notes == (Note(1, 64, 80, 0, 96),)


def test_seconds_follow_tempo_changes():
    song = Song(PPQ, ((0, 500_000), (960, 250_000)), (), 1920, None)
    assert seconds_at(song, 0) == 0.0
    assert seconds_at(song, 960) == pytest.approx(1.0)
    assert seconds_at(song, 1920) == pytest.approx(1.5)      # 960틱 = 두 박 × 0.25초
    assert seconds_at(song, 1440) == pytest.approx(1.25)


def test_no_markers_means_no_loop():
    song = Song(PPQ, ((0, 500_000),), (Note(0, 60, 100, 0, 480),), 480, None)
    assert read(write(song)).loop is None


def test_loop_markers_are_the_named_ones():
    marker = lambda delta, text: bytes([delta, 0xFF, 0x06, len(text)]) + text.encode()   # noqa: E731
    body = marker(0, "verse") + marker(0x60, LOOP_START) + marker(0x60, LOOP_END) + bytes([0x00, 0xFF, 0x2F, 0x00])
    song = read(_file(body, kind=0))
    assert song.loop == (96, 192)


def test_note_left_open_closes_at_track_end():
    body = bytes([0x00, 0x90, 0x3C, 0x40, 0x83, 0x60, 0xFF, 0x2F, 0x00])   # 끄지 않은 음, 480틱 뒤 끝
    assert read(_file(body, kind=0)).notes == (Note(0, 60, 64, 0, 480),)


@pytest.mark.parametrize("data", [
    b"",
    b"MThd\x00\x00",
    b"RIFF" + bytes(20),
    _file(bytes([0x00, 0x90, 0x3C])),                    # 잘린 이벤트
    _file(bytes([0x00, 0xFF, 0x2F])),                    # 잘린 메타 이벤트
    b"MThd" + struct.pack(">IHHH", 6, 1, 1, PPQ) + b"MTrk" + struct.pack(">I", 99) + b"\x00",   # 길이 넘침
    _file(bytes([0x00, 0x3C, 0x40, 0x00, 0xFF, 0x2F, 0x00])),   # 첫 이벤트에 상태 바이트 없음
    _file(bytes([0x00, 0xFF, 0x2F, 0x00]), ppq=0),       # 박자 분해능 0
    b"MThd" + struct.pack(">IHHH", 6, 1, 1, 0x8000 | 0x1978) + b"MTrk\x00\x00\x00\x04\x00\xff\x2f\x00",  # SMPTE 시간
])
def test_broken_file_raises_midi_error(data):
    with pytest.raises(MidiError):
        read(data)


def test_write_rejects_bad_values():
    with pytest.raises(MidiError):
        write(Song(PPQ, ((0, 500_000),), (Note(16, 60, 100, 0, 10),), 10, None))   # 채널 넘침
    with pytest.raises(MidiError):
        write(Song(PPQ, ((0, 500_000),), (Note(0, 60, 0, 0, 10),), 10, None))      # 셈여림 0은 끔과 같다
