"""정부대전 음악의 곡 자료: 표준 미디 파일(SMF) 읽기·쓰기(음악 설계 6절). Qt·외부 패키지를 쓰지 않는다.

- 읽는 것은 음(켬·끔), 템포(메타 0x51), 표식(메타 0x06, 되풀이 자리 `loop_start`·`loop_end`), 트랙 끝(0x2F)뿐이다.
  프로그램 바꾸기·조절 신호·SysEx 같은 나머지는 건너뛴다. 채널이 곧 악기다(합성은 synth가 채널로 목소리를 정한다).
- 시간은 틱이다(박당 ppq틱). 초는 seconds_at이 템포 바꿈을 따라 셈한다.
- 같은 채널·같은 음높이가 겹치면 먼저 켠 음부터 끈다. 끄지 않은 음은 그 트랙 끝에서 끈다.
- 쓰기는 형식 1이다: 0번 트랙에 템포·표식·끝, 쓰인 채널마다 한 트랙. 같은 틱에서는 끔을 켬보다 먼저 쓴다.
"""
from dataclasses import dataclass
import struct

PPQ = 480                       # 곡 짓는 도구가 쓰는 박자 분해능(박당 틱)
LOOP_START, LOOP_END = "loop_start", "loop_end"
DEFAULT_TEMPO = 500_000         # 템포가 없으면 박당 0.5초(미디 기본, 120BPM)


class MidiError(ValueError):
    """미디 파일 모양이 틀렸다(읽기), 또는 쓸 수 없는 값이다(쓰기)."""


@dataclass(frozen=True)
class Note:
    channel: int     # 0~15(미디 채널 1 = 0)
    pitch: int       # 0~127
    velocity: int    # 1~127
    start: int       # 틱
    length: int      # 틱


@dataclass(frozen=True)
class Song:
    ppq: int
    tempos: tuple    # ((틱, 박당 마이크로초), …), 맨 앞은 틱 0
    notes: tuple     # (Note, …), (start, channel, pitch, length, velocity) 차례
    end: int         # 곡 끝 틱
    loop: tuple | None   # (loop_start 틱, loop_end 틱), 없으면 한 번만


def seconds_at(song: Song, tick: int) -> float:
    """틱 → 초(템포 바꿈을 따라)."""
    seconds, last_tick, tempo = 0.0, 0, DEFAULT_TEMPO
    for at, value in song.tempos:
        if at >= tick:
            break
        seconds += (at - last_tick) * tempo / song.ppq / 1_000_000
        last_tick, tempo = at, value
    return seconds + (tick - last_tick) * tempo / song.ppq / 1_000_000


# ── 읽기 ──
class _Reader:
    def __init__(self, data: bytes, start: int, end: int):
        self.data, self.at, self.end = data, start, end

    def byte(self) -> int:
        if self.at >= self.end:
            raise MidiError("미디 트랙이 이벤트 도중에 끝났습니다")
        value = self.data[self.at]
        self.at += 1
        return value

    def take(self, count: int) -> bytes:
        if self.at + count > self.end:
            raise MidiError("미디 트랙이 이벤트 도중에 끝났습니다")
        piece = self.data[self.at:self.at + count]
        self.at += count
        return piece

    def number(self) -> int:
        """가변 길이 수(최대 4바이트)."""
        value = 0
        for _ in range(4):
            part = self.byte()
            value = (value << 7) | (part & 0x7F)
            if not part & 0x80:
                return value
        raise MidiError("미디 가변 길이 수가 너무 깁니다")


def _chunks(data: bytes):
    at = 0
    while at < len(data):
        if at + 8 > len(data):
            raise MidiError("미디 조각 머리가 잘렸습니다")
        kind, size = data[at:at + 4], struct.unpack(">I", data[at + 4:at + 8])[0]
        if at + 8 + size > len(data):
            raise MidiError("미디 조각 길이가 파일보다 깁니다")
        yield kind, at + 8, at + 8 + size
        at += 8 + size


def _track(reader: _Reader, notes: list, tempos: list, markers: dict) -> int:
    """트랙 하나를 읽어 notes·tempos·markers에 더하고 트랙 끝 틱을 돌려준다."""
    tick, status = 0, None
    playing: dict = {}                       # (채널, 음높이) → [(켠 틱, 셈여림), …]
    while True:
        if reader.at >= reader.end:
            raise MidiError("미디 트랙에 끝 표시가 없습니다")
        tick += reader.number()
        first = reader.byte()
        if first < 0x80:
            if status is None:
                raise MidiError("미디 이벤트에 상태 바이트가 없습니다")
            data = [first]
        else:
            status, data = first, []
        if status == 0xFF:
            kind, size = reader.byte(), reader.number()
            body = reader.take(size)
            status = None                    # 메타 이벤트는 running status를 끊는다
            if kind == 0x2F:
                break
            if kind == 0x51:
                if size != 3:
                    raise MidiError("미디 템포 길이가 3이 아닙니다")
                tempo = int.from_bytes(body, "big")
                if tempo <= 0:
                    raise MidiError("미디 템포가 0입니다")
                tempos.append((tick, tempo))
            elif kind == 0x06:
                markers.setdefault(body.decode("latin-1"), tick)
            continue
        if status in (0xF0, 0xF7):
            reader.take(reader.number())
            status = None
            continue
        if status >= 0xF0:
            raise MidiError("미디 파일에 올 수 없는 상태 바이트입니다")
        need = 1 if status & 0xF0 in (0xC0, 0xD0) else 2
        while len(data) < need:
            data.append(reader.byte())
        kind, channel = status & 0xF0, status & 0x0F
        if kind == 0x90 and data[1] > 0:
            playing.setdefault((channel, data[0]), []).append((tick, data[1]))
        elif kind in (0x80, 0x90):
            started = playing.get((channel, data[0]))
            if started:
                begin, velocity = started.pop(0)
                notes.append(Note(channel, data[0], velocity, begin, tick - begin))
    for (channel, pitch), started in playing.items():
        for begin, velocity in started:
            notes.append(Note(channel, pitch, velocity, begin, tick - begin))
    return tick


def read(data: bytes) -> Song:
    """미디 파일 바이트 → Song. 모양이 틀리면 MidiError."""
    chunks = list(_chunks(bytes(data)))
    if not chunks or chunks[0][0] != b"MThd" or chunks[0][2] - chunks[0][1] < 6:
        raise MidiError("미디 파일 머리(MThd)가 없습니다")
    kind, _count, division = struct.unpack(">HHH", data[chunks[0][1]:chunks[0][1] + 6])
    if kind not in (0, 1):
        raise MidiError("미디 형식 0·1만 읽습니다")
    if division & 0x8000 or division == 0:
        raise MidiError("박자 분해능이 맞지 않습니다(SMPTE 시간은 읽지 않습니다)")
    notes, tempos, markers, end = [], [], {}, 0
    for name, start, stop in chunks[1:]:
        if name == b"MTrk":                  # 모르는 조각은 건너뛴다(SMF 규칙)
            end = max(end, _track(_Reader(data, start, stop), notes, tempos, markers))
    ordered: dict = {}
    for at, tempo in sorted(tempos, key=lambda item: item[0]):
        ordered[at] = tempo
    if 0 not in ordered:
        ordered = {0: DEFAULT_TEMPO, **ordered}
    loop = (markers[LOOP_START], markers[LOOP_END]) if LOOP_START in markers and LOOP_END in markers else None
    if loop is not None and loop[0] >= loop[1]:
        loop = None
    return Song(division, tuple(sorted(ordered.items())),
                tuple(sorted(notes, key=lambda n: (n.start, n.channel, n.pitch, n.length, n.velocity))), end, loop)


# ── 쓰기 ──
def _number(value: int) -> bytes:
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(out))


def _chunk(events: list, end: int) -> bytes:
    """(틱, 차례, 바이트) 목록 → MTrk 조각(끝 표시는 end 틱에)."""
    body, last = bytearray(), 0
    for tick, _order, payload in sorted(events, key=lambda item: (item[0], item[1])):
        body += _number(tick - last) + payload
        last = tick
    body += _number(end - last) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def write(song: Song) -> bytes:
    """Song → 형식 1 미디 파일 바이트. 쓸 수 없는 값이면 MidiError."""
    if not 0 < song.ppq < 0x8000:
        raise MidiError("박자 분해능이 맞지 않습니다")
    if not song.tempos or song.tempos[0][0] != 0:
        raise MidiError("템포는 틱 0부터 있어야 합니다")
    head: list = []
    for tick, tempo in song.tempos:
        if not (0 <= tick <= song.end and 0 < tempo < 1 << 24):
            raise MidiError("템포 값이 맞지 않습니다")
        head.append((tick, 0, b"\xff\x51\x03" + tempo.to_bytes(3, "big")))
    if song.loop is not None:
        start, stop = song.loop
        if not 0 <= start < stop <= song.end:
            raise MidiError("되풀이 자리가 곡 밖입니다")
        for tick, text in ((start, LOOP_START), (stop, LOOP_END)):
            head.append((tick, 1, b"\xff\x06" + _number(len(text)) + text.encode("ascii")))
    tracks: dict = {}
    for note in song.notes:
        if not (0 <= note.channel < 16 and 0 <= note.pitch < 128 and 0 < note.velocity < 128):
            raise MidiError("음 값이 맞지 않습니다")
        if note.start < 0 or note.length < 1 or note.start + note.length > song.end:
            raise MidiError("음이 곡 밖에 있거나 길이가 없습니다")
        events = tracks.setdefault(note.channel, [])
        events.append((note.start, 1, bytes([0x90 | note.channel, note.pitch, note.velocity])))
        events.append((note.start + note.length, 0, bytes([0x80 | note.channel, note.pitch, 0])))
    body = [_chunk(head, song.end)] + [_chunk(tracks[channel], song.end) for channel in sorted(tracks)]
    return b"MThd" + struct.pack(">IHHH", 6, 1, len(body), song.ppq) + b"".join(body)
