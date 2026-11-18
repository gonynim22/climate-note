"""국회의사당 앞 무대 곡: 열혈 — 단조로 웅장하게. 앞 2마디(풍금 화음·북) → 32마디 되풀이(약 51초).

C단조 150BPM. 되풀이는 A(8, 몰아치는 단조 선율)·B(8, E♭장조 영웅 후렴)·C(8, 반으로 늘인 장엄한 다리)·A'(8, 반짝이)다.
선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, SPARKLE, Score

BPM = 150
INTRO = 8
END = INTRO + 128

CHORDS = {   # 베이스 낮은·높은, 파워 코드, 받침, 아르페지오
    "Cm": ("C2", "C3", "C4+G4", "Eb4+G4", "C6 Eb6 G6 Eb6"), "Ab": ("Ab1", "Ab2", "Ab3+Eb4", "C4+Eb4", "Ab5 C6 Eb6 C6"),
    "Bb": ("Bb1", "Bb2", "Bb3+F4", "D4+F4", "Bb5 D6 F6 D6"), "G": ("G1", "G2", "G3+D4", "B3+D4", "G5 B5 D6 B5"),
    "Eb": ("Eb2", "Eb3", "Eb4+Bb4", "G4+Bb4", "Eb6 G6 Bb6 G6"), "Fm": ("F2", "F3", "F3+C4", "Ab3+C4", "F5 Ab5 C6 Ab5"),
    "Db": ("Db2", "Db3", "Db4+Ab4", "F4+Ab4", "Db6 F6 Ab6 F6"),
}
SECTIONS = {
    "A": ["Cm", "Cm", "Ab", "Bb", "Cm", "Cm", "Ab", "G"],
    "B": ["Eb", "Bb", "Cm", "Ab", "Eb", "Bb", "Ab", "G"],
    "C": ["Fm", "Cm", "Ab", "Bb", "Fm", "Cm", "Db", "G"],
}
MELODY_A = ("C5:.5 G4:.5 C5:.5 Eb5:.5 D5:.5 C5:.5 G4:1 | C5:.5 D5:.5 Eb5:.5 F5:.5 G5:1.5 r:.5 | "
            "Ab5:.5 G5:.5 F5:.5 Eb5:.5 C5:1 Eb5:1 | D5:.5 Eb5:.5 F5:.5 D5:.5 Bb4:1.5 r:.5 | "
            "C5:.5 G4:.5 C5:.5 Eb5:.5 G5:.5 F5:.5 Eb5:1 | Eb5:.5 F5:.5 G5:.5 Bb5:.5 C6:1.5 r:.5 | "
            "C6:.5 Bb5:.5 Ab5:.5 G5:.5 F5:.5 Eb5:.5 C5:1 | D5:.5 Eb5:.5 F5:.5 G5:.5 B4:1 D5:1")
MELODY = {
    "A": MELODY_A,
    "B": ("G5:1.5 Bb5:.5 Eb6:2 | D6:1 C6:.5 Bb5:.5 F5:2 | Eb6:1.5 D6:.5 C6:1 G5:1 | "
          "Ab5:.5 Bb5:.5 C6:.5 Eb6:.5 C6:2 | G5:1.5 Bb5:.5 Eb6:2 | F6:1 Eb6:.5 D6:.5 Bb5:2 | "
          "Ab5:.5 C6:.5 Eb6:.5 F6:.5 Eb6:1 C6:1 | D6:1.5 B5:.5 G5:2"),
    "C": ("F5:2 Ab5:2 | G5:3 Eb5:1 | C6:2 Bb5:1 Ab5:1 | Bb5:3 F5:1 | F5:2 C6:2 | Eb6:3 D6:.5 C6:.5 | "
          "Db6:2 C6:1 Bb5:1 | B5:2 D6:1 G6:1"),
    "A2": MELODY_A,
}
DRUMS = {"A": ("k.k.s.h.k.k.s.h.", "k.s.k.s.ssssSSSS"), "B": ("k.o.s.o.k.o.s.o.", "k.s.k.s.ssssSSSS"),
         "C": ("k...h...s...h...", "k...s...k.s.SSSS"), "A2": ("k.k.s.h.k.k.s.h.", "k.h.s.h.k.h.sSsS")}


def song():
    s = Score(BPM)
    s.chord(HARMONY, "C4+Eb4+G4", 0, 4, velocity=70, gate=0.97)        # 풍금처럼 여는 화음
    s.chord(HARMONY, "Bb3+D4+F4", 4, 2, velocity=70, gate=0.95)
    s.chord(HARMONY, "G3+B3+D4", 6, 2, velocity=74, gate=0.95)
    s.line(SPARKLE, "C6:1 G5:1 Eb6:1 C6:1 D6:1 F6:1 G6:2", 0, velocity=50, gate=0.9)
    parts.pulse_bass(s, "C2", 0, 4, step=1, gate=0.9)
    parts.pulse_bass(s, "G1", 4, 4, step=0.5, gate=0.6)
    s.drums("k...k...k...k...", 0, velocity=90)
    s.drums("k...k...ssssSSSS", 4, velocity=90)
    at = INTRO
    for name in ("A", "B", "C", "A2"):
        s.line(LEAD, MELODY[name], at, velocity=104, gate=0.88 if name != "C" else 0.95)
        chords = SECTIONS["A" if name == "A2" else name]
        for index, chord in enumerate(chords):
            low, high, power, pad, arpeggio = CHORDS[chord]
            bar = at + 4 * index
            if name == "C":
                s.line(BASS, f"{low}:2 {high}:1 {low}:1", bar, velocity=112, gate=0.9)
                parts.pad(s, pad, bar)
                parts.arp(s, arpeggio, bar, step=0.5, velocity=48)
            else:
                parts.octave_bass(s, low, high, bar)
                if name == "B":
                    parts.pad(s, pad, bar)
                else:
                    parts.stabs(s, power, bar, [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5], velocity=70, gate=0.55)
                if name == "A2":
                    parts.arp(s, arpeggio, bar, velocity=50)
        main, fill = DRUMS[name]
        parts.drum_bars(s, at, 8, main, fill=fill)
        at += 32
    return s.song(END, loop=(INTRO, END))
