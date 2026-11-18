"""곡 짓기 도우미: 박 단위로 음표를 적어 midi.Song을 만든다(음악 설계 6절 채널 표).

    s = Score(bpm=132)
    s.line(LEAD, "F5:.75 D5:.25 Bb4:1 r:1 C5+E5:2!90", at=0)     # 음:박[!셈여림], r = 쉼, + = 함께 누름, | = 마디 구분
    s.drums("k.h.s.h.k.h.s.h.", at=0)                            # 16분 칸: k 큰북 s 작은북 h 닫힌 심벌 o 열린 심벌
                                                                 # c 크래시 x 큰북+크래시, 대문자는 세게
    song = s.song(end=96, loop=(16, 96))

- 채널: LEAD(1, 네모파 25%), HARMONY(2, 네모파 50%), BASS(3, 삼각파), SPARKLE(4, 네모파 12.5%), 북 10.
- gate는 음 길이 중 실제로 누르는 몫(0.9면 박의 90%를 누르고 띄운다).
"""
from ministry_fighter.midi import PPQ, Note, Song

LEAD, HARMONY, BASS, SPARKLE, DRUM = 0, 1, 2, 3, 9
_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_DRUM_KEYS = {"k": (36,), "s": (38,), "h": (42,), "o": (46,), "c": (49,), "x": (36, 49)}


def pitch(name: str) -> int:
    """"C4" → 60, "Bb3" → 58, "F#5" → 78."""
    letter, rest = name[0].upper(), name[1:]
    shift = 0
    while rest and rest[0] in "#b":
        shift += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    return 12 * (int(rest) + 1) + _NAMES[letter] + shift


def _tick(beat: float) -> int:
    return round(beat * PPQ)


class Score:
    def __init__(self, bpm: float):
        self.tempo = round(60_000_000 / bpm)
        self.notes: list[Note] = []

    def note(self, channel: int, pitch_number: int, at: float, length: float, velocity: int = 100) -> None:
        start = _tick(at)
        self.notes.append(Note(channel, pitch_number, max(1, min(127, velocity)), start, max(1, _tick(at + length) - start)))

    def line(self, channel: int, text: str, at: float, *, velocity: int = 100, gate: float = 0.9, shift: int = 0) -> float:
        """음표 줄을 at 박부터 적고 끝 박을 돌려준다."""
        for token in text.split():
            if token == "|":                       # 마디 구분(읽기 쉽게만)
                continue
            head, _, beats = token.partition(":")
            loud = velocity
            if "!" in beats:
                beats, _, loud_text = beats.partition("!")
                loud = int(loud_text)
            length = float(beats)
            if head != "r":
                for name in head.split("+"):
                    self.note(channel, pitch(name) + shift, at, length * gate, loud)
            at += length
        return at

    def chord(self, channel: int, names: str, at: float, length: float, *, velocity: int = 80, gate: float = 0.9) -> None:
        for name in names.split("+"):
            self.note(channel, pitch(name), at, length * gate, velocity)

    def drums(self, pattern: str, at: float, *, step: float = 0.25, velocity: int = 96) -> float:
        for index, key in enumerate(pattern):
            if key == ".":
                continue
            loud = min(127, velocity + 24) if key.isupper() else velocity
            for number in _DRUM_KEYS[key.lower()]:
                self.note(DRUM, number, at + index * step, step, loud)
        return at + len(pattern) * step

    def song(self, end: float, loop: tuple | None = None) -> Song:
        notes = tuple(sorted(self.notes, key=lambda n: (n.start, n.channel, n.pitch, n.length, n.velocity)))
        return Song(PPQ, ((0, self.tempo),), notes, _tick(end), None if loop is None else (_tick(loop[0]), _tick(loop[1])))
