"""체육관 안쪽 무대 곡: 열혈 — 튀는 16분 리듬(펑크풍). 앞 1마디(북) → 24마디 되풀이(약 46초).

E단조 124BPM. 되풀이는 A(8, 쉼이 많은 엇박 선율)·B(8, 노래하는 후렴)·C(8, 짧게 묻고 답하기)다. 베이스는 마디마다 같은
무늬를 화음 근음으로 옮긴다. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, LEAD, SPARKLE, Score

BPM = 124
INTRO = 4
END = INTRO + 96

BASS_RIFF = "E2:.5 r:.25 E2:.25 r:.25 E3:.25 r:.25 D3:.25 E2:.5 r:.25 E2:.25 G2:.25 A2:.25 B2:.25 D3:.25"
CHORDS = {   # 베이스 무늬를 옮길 반음 수, 뒷박 긁기 두 음
    "Em7": (0, "G4+D5"), "A7": (5, "C#4+G4"), "C7": (-4, "E4+Bb4"), "B7": (-5, "D#4+A4"), "G": (3, "B4+D5"),
    "A": (5, "C#4+E4"), "Em": (0, "G4+B4"), "C": (-4, "E4+G4"), "D": (-2, "F#4+A4"), "Am7": (5, "C4+G4"),
    "D7": (-2, "F#4+C5"),
}
SECTIONS = {
    "A": ["Em7", "Em7", "A7", "A7", "Em7", "Em7", "C7", "B7"],
    "B": ["G", "A", "Em", "Em", "C", "D", "B7", "B7"],
    "C": ["Am7", "D7", "Em7", "Em7", "Am7", "D7", "C7", "B7"],
}
A_TWO_BARS = ("r:.5 E5:.25 G5:.25 r:.25 A5:.5 G5:.25 E5:.5 D5:.5 E5:1 | "
              "r:.5 B5:.25 A5:.25 r:.25 G5:.5 E5:.25 G5:1 r:1 | ")
A_ON_A7 = ("r:.5 A5:.25 C#6:.25 r:.25 E6:.5 C#6:.25 A5:.5 G5:.5 A5:1 | "
           "r:.5 G5:.25 E5:.25 r:.25 C#5:.5 E5:.25 A4:1 r:1 | ")
C_TWO_BARS = ("A5:.25 r:.25 A5:.25 r:.25 C6:.5 A5:.5 G5:.5 E5:.5 G5:1 | "
              "F#5:.25 r:.25 F#5:.25 r:.25 A5:.5 C6:.5 D6:1 r:1 | ")
MELODY = {
    "A": A_TWO_BARS + A_ON_A7 + A_TWO_BARS + "G5:.5 Bb5:.5 C6:.5 Bb5:.25 G5:.25 E5:1 r:1 | "
         "F#5:.5 A5:.5 B5:.5 D#6:.5 F#6:1 r:1",
    "B": ("B5:1 D6:.5 B5:.5 G5:1 A5:1 | C#6:1.5 B5:.5 A5:1 E5:1 | G5:.5 A5:.5 B5:.5 D6:.5 E6:2 | "
          "D6:.5 B5:.5 A5:.5 G5:.5 E5:2 | E6:1 D6:.5 C6:.5 G5:1 E5:1 | F#5:1 A5:.5 D6:.5 F#6:2 | "
          "D#6:1 B5:.5 A5:.5 F#5:1 D#5:1 | F#5:.5 A5:.5 B5:.5 D#6:.5 B5:1 r:1"),
    "C": (C_TWO_BARS + "r:1 E6:.25 D6:.25 B5:.25 G5:.25 A5:.5 B5:.5 E5:1 | r:1 G5:.25 A5:.25 B5:.25 D6:.25 E6:2 | "
          + C_TWO_BARS + "G5:.5 C6:.5 E6:.5 G6:.5 Bb5:1 G5:1 | D#6:.5 F#6:.5 D#6:.5 B5:.5 F#5:1 r:1"),
}
DRUMS = {"A": ("k.h.sh.kh.k.s.hs", "k.h.s.h.kSsSsSSS"), "B": ("k.h.sh.kh.k.s.oh", "k.h.s.h.kSsSsSSS"),
         "C": ("k.h.s.hkk.hks.hS", "k.h.s.h.kSsSsSSS")}


def song():
    s = Score(BPM)
    s.drums("k.h.sh.kh.k.ssSS", 0, velocity=92)
    at = INTRO
    for name in ("A", "B", "C"):
        s.line(LEAD, MELODY[name], at, velocity=106, gate=0.8)
        for index, chord in enumerate(SECTIONS[name]):
            shift, scratch = CHORDS[chord]
            bar = at + 4 * index
            s.line(BASS, BASS_RIFF, bar, velocity=112, gate=0.75, shift=shift)
            parts.stabs(s, scratch, bar, [0.75, 1.5, 2.75, 3.5], length=0.25, velocity=70, gate=0.6)
            if name == "A":
                s.line(SPARKLE, "r:1 E6:.25 r:.75 r:1 E6:.25 r:.75", bar, velocity=46, gate=0.5)
        main, fill = DRUMS[name]
        parts.drum_bars(s, at, 8, main, fill=fill)
        at += 32
    return s.song(END, loop=(INTRO, END))
