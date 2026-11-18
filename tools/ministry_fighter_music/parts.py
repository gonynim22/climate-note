"""곡 짓기 반주 도우미: 마디 단위로 베이스·찌르기·받침·아르페지오·북을 깐다(곡 모듈이 화음 표와 함께 쓴다)."""
from tools.ministry_fighter_music.score import BASS, HARMONY, SPARKLE, Score


def octave_bass(s: Score, low: str, high: str, at: float, beats: float = 4, *, velocity: int = 110,
                gate: float = 0.8) -> None:
    """8분음표로 낮은 근음·높은 근음을 번갈아(록·칩튠 베이스)."""
    s.line(BASS, f"{low}:.5 {high}:.5 " * int(beats), at, velocity=velocity, gate=gate)


def pulse_bass(s: Score, note: str, at: float, beats: float = 4, *, step: float = 0.5, velocity: int = 110,
               gate: float = 0.7) -> None:
    """같은 음을 step박마다(밀어붙이는 베이스)."""
    s.line(BASS, f"{note}:{step} " * int(beats / step), at, velocity=velocity, gate=gate)


def stabs(s: Score, chord: str, at: float, positions, *, length: float = 0.5, velocity: int = 72,
          gate: float = 0.5, channel: int = HARMONY) -> None:
    """마디 안 positions(박)마다 짧게 찌른다."""
    for offset in positions:
        s.chord(channel, chord, at + offset, length, velocity=velocity, gate=gate)


def pad(s: Score, chord: str, at: float, beats: float = 4, *, velocity: int = 62) -> None:
    s.chord(HARMONY, chord, at, beats, velocity=velocity, gate=0.97)


def arp(s: Score, notes: str, at: float, beats: float = 4, *, step: float = 0.25, velocity: int = 52,
        gate: float = 0.7, channel: int = SPARKLE) -> None:
    """notes를 되풀이하며 step박마다(반짝이 아르페지오)."""
    names = notes.split()
    count = round(beats / step)
    s.line(channel, " ".join(f"{names[i % len(names)]}:{step}" for i in range(count)), at, velocity=velocity,
           gate=gate)


def drum_bars(s: Score, at: float, bars: int, main: str, *, fill: str | None = None, crash: bool = True,
              velocity: int = 92) -> None:
    """bars마디 북: 첫 마디 첫 박은 크래시(crash면), 마지막 마디는 fill."""
    for index in range(bars):
        pattern = fill if fill is not None and index == bars - 1 else main
        if index == 0 and crash:
            pattern = "x" + pattern[1:]
        s.drums(pattern, at + 4 * index, velocity=velocity)


def sixteenths(marks: dict, beats: float) -> str:
    """{16분 칸 번호: 글자} → 북 무늬 문자열(나머지는 쉼)."""
    return "".join(marks.get(index, ".") for index in range(round(beats * 4)))
