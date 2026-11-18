"""세종청사 앞 무대 곡: 열혈 — 경쾌한 장조 록. 앞 2마디(베이스·북) → 32마디 되풀이(약 48초).

D장조 160BPM. 되풀이는 A(8, 노래)·B(8, 후렴)·C(8, 단조 쪽 다리)·B'(8, 후렴 + 아르페지오)이고 마지막 마디가 A의 첫 음으로
이어진다. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, SPARKLE, Score

BPM = 160
INTRO = 8
END = INTRO + 128

# 화음: (베이스 근음 낮은·높은, 찌르기·파워 코드, 후렴 받침 두 음, 아르페지오 넷)
CHORDS = {
    "D": ("D2", "D3", "D4+A4", "F#4+A4", "D6 F#6 A6 F#6"),
    "C": ("C2", "C3", "C4+G4", "E4+G4", "C6 E6 G6 E6"),
    "G": ("G2", "G3", "G3+D4", "B3+D4", "G5 B5 D6 B5"),
    "A": ("A2", "A3", "A3+E4", "C#4+E4", "A5 C#6 E6 C#6"),
    "F#m": ("F#2", "F#3", "F#3+C#4", "A3+C#4", "F#5 A5 C#6 A5"),
    "Bm": ("B1", "B2", "B3+F#4", "D4+F#4", "B5 D6 F#6 D6"),
    "F#": ("F#2", "F#3", "F#3+C#4", "A#3+C#4", "F#5 A#5 C#6 A#5"),
    "E": ("E2", "E3", "E3+B3", "G#3+B3", "E5 G#5 B5 G#5"),
}
SECTIONS = {
    "A": ["D", "D", "C", "G", "D", "D", "C", "A"],
    "B": ["G", "A", "F#m", "Bm", "G", "A", "D", "D"],
    "C": ["Bm", "G", "A", "F#", "Bm", "G", "E", "A"],
    "B2": ["G", "A", "F#m", "Bm", "G", "A", "D", "A"],
}
CHORUS = ("B5:1.5 A5:.5 G5:1 D5:1  E5:.5 F#5:.5 G5:.5 A5:1.5 C#6:1  C#6:1.5 B5:.5 A5:1 F#5:1  "
          "D5:.5 F#5:.5 B5:1 A5:1 F#5:1  B5:1.5 A5:.5 G5:1 B5:1  C#6:1.5 B5:.5 A5:1 E6:1  ")
BRIDGE_HALF = "F#5:.75 F#5:.75 F#5:.5 E5:.5 D5:.5 B4:1  D5:.75 D5:.75 D5:.5 E5:.5 D5:.5 B4:1  "
MELODY = {
    "A": ("A4:.5 D5:.5 F#5:.5 A5:1 F#5:.5 E5:.5 D5:.5  E5:.5 F#5:.5 E5:.5 D5:.5 B4:1 A4:1  "
          "G4:.5 C5:.5 E5:.5 G5:1 E5:.5 D5:.5 C5:.5  D5:1.5 B4:.5 G4:1 r:1  "
          "A4:.5 D5:.5 F#5:.5 A5:1 B5:.5 A5:.5 F#5:.5  A5:.5 B5:.5 A5:.5 F#5:.5 D5:1 E5:1  "
          "G5:.5 E5:.5 C5:.5 E5:.5 G5:1 A5:1  A5:1.5 E5:.5 C#5:.5 E5:.5 G5:.5 G#5:.5"),
    "B": CHORUS + "D6:3 A5:.5 F#5:.5  D6:2 r:2",
    "C": (BRIDGE_HALF + "E5:.75 E5:.75 E5:.5 F#5:.5 G5:.5 A5:1  A#5:2 C#6:1 F#5:1  " + BRIDGE_HALF
          + "G#5:.75 G#5:.75 G#5:.5 A5:.5 B5:.5 G#5:1  A5:1 B5:.5 C#6:.5 E6:2"),
    "B2": CHORUS + "D6:3 r:1  A5:.5 G5:.5 F#5:.5 E5:.5 C#5:.5 E5:.5 A4:1",
}
DRUMS = {
    "A": ("k.h.s.h.k.k.s.h.", "k.h.s.h.k.h.sSsS"),
    "B": ("k.o.s.o.k.k.s.o.", "k.s.k.s.ssssSSSS"),
    "C": ("k..k..s.k..k..s.", "k.s.k.s.sssSSSSS"),
    "B2": ("k.o.s.o.k.k.s.o.", "k.h.s.h.k.h.sSsS"),
}


def _accompany(s: Score, name: str, at: float) -> None:
    for index, chord in enumerate(SECTIONS[name]):
        low, high, power, pad, arpeggio = CHORDS[chord]
        bar = at + 4 * index
        if name == "C":
            s.line(BASS, f"{low}:.5 " * 8, bar, velocity=110, gate=0.7)
            for eighth in range(8):
                s.chord(HARMONY, power, bar + eighth / 2, 0.5, velocity=74, gate=0.55)
        else:
            s.line(BASS, f"{low}:.5 {high}:.5 " * 4, bar, velocity=110, gate=0.8)
        if name == "A":
            for beat in range(4):                                   # 뒷박 찌르기(록의 '앤')
                s.chord(HARMONY, power, bar + beat + 0.5, 0.5, velocity=70, gate=0.5)
        elif name in ("B", "B2"):
            s.chord(HARMONY, pad, bar, 4, velocity=62, gate=0.97)
        if name in ("C", "B2"):
            s.line(SPARKLE, " ".join(f"{n}:.25" for n in arpeggio.split() * 4), bar, velocity=52, gate=0.7)
        main, fill = DRUMS[name]
        pattern = fill if index == 7 else main
        s.drums(("x" + pattern[1:]) if index == 0 else pattern, bar, velocity=92)


def song():
    s = Score(BPM)
    # ── 앞 2마디(한 번): 베이스와 북이 먼저 달린다 ──
    s.line(BASS, "D2:.5 D3:.5 " * 4 + "D2:.5 D3:.5 D2:.5 D3:.5 A2:.5 B2:.5 C3:.5 C#3:.5", 0, velocity=110, gate=0.8)
    s.drums("k.h.h.h.k.h.h.h.", 0, velocity=92)
    s.drums("k.h.s.h.k.h.ssSS", 4, velocity=92)
    # ── 되풀이 ──
    at = INTRO
    for name in ("A", "B", "C", "B2"):
        s.line(LEAD, MELODY[name], at, velocity=104, gate=0.88)
        _accompany(s, name, at)
        at += 32
    return s.song(END, loop=(INTRO, END))
