"""군대 연병장 무대 곡: 열혈 + 군악풍 작은북 행진. 앞 2마디(작은북 독주) → 32마디 되풀이(약 50초).

G단조 152BPM. 되풀이는 A(8, 나팔처럼 화음을 오르내리는 선율)·B(8, B♭장조 영웅 나팔)·C(8, 낮은 금관 리프와 몰아치는
작은북)·A'(8, 반짝이)다. 선율은 새로 지었다(나팔 신호곡을 쓰지 않았다).
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import LEAD, Score

BPM = 152
INTRO = 8
END = INTRO + 128

CHORDS = {
    "Gm": ("G1", "G2", "G3+D4", "Bb3+D4", "G5 Bb5 D6 Bb5"), "F": ("F1", "F2", "F3+C4", "A3+C4", "F5 A5 C6 A5"),
    "Eb": ("Eb2", "Eb3", "Eb3+Bb3", "G3+Bb3", "Eb6 G6 Bb6 G6"), "D": ("D2", "D3", "D3+A3", "F#3+A3", "D6 F#6 A6 F#6"),
    "Bb": ("Bb1", "Bb2", "Bb3+F4", "D4+F4", "Bb5 D6 F6 D6"), "Cm": ("C2", "C3", "C4+G4", "Eb4+G4", "C6 Eb6 G6 Eb6"),
}
SECTIONS = {
    "A": ["Gm", "F", "Eb", "D", "Gm", "F", "Eb", "D"],
    "B": ["Bb", "F", "Gm", "Eb", "Bb", "F", "Eb F", "Bb"],
    "C": ["Gm", "Gm", "Cm", "D", "Gm", "Gm", "Eb", "D"],
}
MELODY_A = ("G4:.5 Bb4:.5 D5:.5 G5:.5 F5:.5 D5:.5 Bb4:1 | A4:.5 C5:.5 F5:.5 A5:.5 G5:.5 F5:.5 C5:1 | "
            "Bb4:.5 Eb5:.5 G5:.5 Bb5:.5 A5:.5 G5:.5 Eb5:1 | F#5:1 A5:1 D6:1.5 r:.5 | "
            "G5:.5 G5:.25 G5:.25 D5:.5 D5:.25 D5:.25 Bb4:.5 D5:.5 G5:1 | "
            "F5:.5 F5:.25 F5:.25 C5:.5 C5:.25 C5:.25 A4:.5 C5:.5 F5:1 | "
            "Eb5:.5 G5:.5 Bb5:.5 Eb6:.5 D6:.5 C6:.5 Bb5:1 | A5:.5 F#5:.5 D5:.5 F#5:.5 A5:1 r:1")
MELODY = {
    "A": MELODY_A,
    "B": ("F5:.75 F5:.25 Bb5:1 D6:1.5 C6:.25 Bb5:.25 | C6:1.5 A5:.5 F5:2 | "
          "G5:.75 G5:.25 Bb5:1 D6:1.5 C6:.25 Bb5:.25 | C6:1 Bb5:.5 G5:.5 Eb5:2 | "
          "F5:.75 F5:.25 Bb5:1 D6:1 F6:1 | Eb6:1 D6:.5 C6:.5 A5:2 | G5:.5 Bb5:.5 Eb6:1 F5:.5 A5:.5 C6:1 | Bb5:2 r:2"),
    "C": ("G4:.75 G4:.25 Bb4:.5 G4:.5 D5:1 C5:.5 Bb4:.5 | A4:.75 A4:.25 Bb4:.5 A4:.5 G4:2 | "
          "C5:.75 C5:.25 Eb5:.5 C5:.5 G5:1 F5:.5 Eb5:.5 | D5:.75 D5:.25 F#5:.5 A5:.5 D6:2 | "
          "G4:.75 G4:.25 Bb4:.5 G4:.5 D5:1 C5:.5 Bb4:.5 | A4:.75 A4:.25 Bb4:.5 A4:.5 G4:2 | "
          "Bb4:.5 Eb5:.5 G5:.5 Bb5:.5 C6:1 Bb5:1 | A5:.5 F#5:.5 A5:.5 C6:.5 D6:2"),
    "A2": MELODY_A,
}
DRUMS = {"A": ("k.ssS.s.k.ssS.s.", "k.s.k.s.ssssSSSS"), "B": ("k.s.S.s.k.s.S.ss", "k.s.k.s.ssssSSSS"),
         "C": ("k.ssk.ssk.ssk.ss", "SsSsSsSsSSSSSSSS"), "A2": ("k.ssS.s.k.ssS.s.", "k.h.s.h.k.h.sSsS")}


def song():
    s = Score(BPM)
    s.drums("S.ss.ss.S.ss.ss.", 0, velocity=90)                         # 작은북 독주로 여는 행진
    s.drums("S.ssS.ssSsSsSSSS", 4, velocity=90)
    parts.pulse_bass(s, "G1", 4, 4, step=1, gate=0.6)
    at = INTRO
    for name in ("A", "B", "C", "A2"):
        s.line(LEAD, MELODY[name], at, velocity=104, gate=0.85)
        for index, spec in enumerate(SECTIONS["A" if name == "A2" else name]):
            bar = at + 4 * index
            names = spec.split()
            for part, chord in enumerate(names):
                low, high, power, pad, arpeggio = CHORDS[chord]
                start, beats = bar + part * 4 / len(names), 4 / len(names)
                if name == "C":
                    parts.pulse_bass(s, low, start, beats, step=0.5, gate=0.65)
                    parts.stabs(s, power, start, [x / 2 for x in range(int(beats * 2))], velocity=72, gate=0.5)
                else:
                    parts.octave_bass(s, low, high, start, beats)
                    if name == "B":
                        parts.pad(s, pad, start, beats)
                    else:
                        parts.stabs(s, power, start, [0.5, 1.5, 2.5, 3.5][: int(beats)], velocity=68)
                if name == "A2":
                    parts.arp(s, arpeggio, start, beats, velocity=50)
        main, fill = DRUMS[name]
        parts.drum_bars(s, at, 8, main, fill=fill)
        at += 32
    return s.song(END, loop=(INTRO, END))
