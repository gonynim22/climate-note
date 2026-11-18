"""사이버 공간 무대 곡(최종 보스): 열혈 — 아주 빠른 아르페지오와 긴장. 앞 2마디(아르페지오·베이스) → 36마디 되풀이(약 50초).

B단조(화성 단음계) 172BPM. 되풀이는 A(8, 날카로운 선율)·B(8, 치솟는 후렴)·C(8, 반음 위 C장조로 비트는 긴장)·
B 다시(8)·D(4, 작은북을 몰아치며 다시 A로)다. 반짝이 채널이 처음부터 끝까지 16분음표로 돈다. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import LEAD, Score

BPM = 172
INTRO = 8
END = INTRO + 144

CHORDS = {
    "Bm": ("B1", "B2", "B3+F#4", "D4+F#4", "B5 D6 F#6 D6"), "G": ("G1", "G2", "G3+D4", "B3+D4", "G5 B5 D6 B5"),
    "F#": ("F#1", "F#2", "F#3+C#4", "A#3+C#4", "F#5 A#5 C#6 A#5"), "Em": ("E2", "E3", "E3+B3", "G3+B3", "E6 G6 B6 G6"),
    "C": ("C2", "C3", "C4+G4", "E4+G4", "C6 E6 G6 E6"), "A": ("A1", "A2", "A3+E4", "C#4+E4", "A5 C#6 E6 C#6"),
    "F#7": ("F#1", "F#2", "F#3+E4", "A#3+E4", "F#5 A#5 C#6 E6"),
}
SECTIONS = {
    "A": ["Bm", "Bm", "G", "F#", "Bm", "Bm", "G", "F#"],
    "B": ["Em", "F#", "Bm", "G", "Em", "F#", "G", "F#"],
    "C": ["Bm", "C", "Bm", "C", "G", "A", "F#", "F#"],
    "D": ["Em", "F#", "G", "F#7"],
}
CHORUS = ("G5:1.5 B5:.5 E6:2 | F#6:1.5 E6:.5 C#6:2 | D6:1.5 C#6:.5 B5:1 F#5:1 | G5:.5 B5:.5 D6:.5 G6:.5 F#6:2 | "
          "E6:1.5 F#6:.5 G6:2 | F#6:1 E6:.5 C#6:.5 A#5:2 | B5:1 D6:1 G6:2 | F#6:2 r:2")
MELODY = {
    "A": ("B4:.25 D5:.25 F#5:.25 B5:.25 A#5:.5 B5:.5 F#5:1 D5:1 | E5:.5 F#5:.5 D5:.5 B4:.5 C#5:1 r:1 | "
          "D5:.25 G5:.25 B5:.25 D6:.25 C#6:.5 B5:.5 G5:1 B5:1 | A#5:1 C#6:1 F#6:1.5 r:.5 | "
          "B5:.25 F#5:.25 D5:.25 F#5:.25 B5:.5 C#6:.5 D6:1 B5:1 | D6:.5 C#6:.5 B5:.5 A#5:.5 B5:2 | "
          "G5:.5 B5:.5 D6:.5 G6:.5 F#6:1 D6:1 | C#6:.5 A#5:.5 F#5:.5 A#5:.5 C#6:1 E6:1"),
    "B": CHORUS,
    "C": ("B5:.5 B5:.5 C6:.5 B5:.5 F#5:2 | C6:.5 C6:.5 D6:.5 C6:.5 G5:2 | B5:.5 B5:.5 C6:.5 B5:.5 F#5:1 D5:1 | "
          "E5:.5 G5:.5 C6:.5 E6:.5 G6:2 | G6:1 F#6:.5 E6:.5 D6:1 B5:1 | A5:.5 C#6:.5 E6:.5 A6:.5 G6:1 E6:1 | "
          "F#6:2 C#6:1 A#5:1 | F#5:.25 A#5:.25 C#6:.25 F#6:.25 C#6:.25 A#5:.25 F#5:.25 A#5:.25 C#6:1 r:1"),
    "B2": CHORUS,
    "D": ("E5:1 G5:1 B5:1 E6:1 | F#5:1 A#5:1 C#6:1 F#6:1 | G5:.5 B5:.5 D6:.5 G6:.5 B6:2 | "
          "A#6:1 F#6:.5 E6:.5 C#6:.5 A#5:.5 F#5:1"),
}
DRUMS = {"A": ("k.h.s.hkk.h.s.hk", "k.s.k.s.ssssSSSS"), "B": ("k.o.s.o.kko.s.o.", "k.s.k.s.ssssSSSS"),
         "C": ("k.k.s.k.k.k.s.ss", "SsSsSsSsSSSSSSSS"), "B2": ("k.o.s.o.kko.s.o.", "k.s.k.s.ssssSSSS")}
D_DRUMS = ("k.s.k.s.k.s.k.s.", "k.s.s.s.k.s.s.s.", "ssssssssssssssss", "SSSSSSSSSSSSSSSS")


def song():
    s = Score(BPM)
    for bar, chord in enumerate(("Bm", "F#")):
        low, _high, _power, _pad, arpeggio = CHORDS[chord]
        parts.arp(s, arpeggio, 4 * bar, velocity=52)
        parts.pulse_bass(s, low, 4 * bar, 4, step=0.5, gate=0.6)
        s.drums("..h...h...h...h." if bar == 0 else "..h...h...h.ssSS", 4 * bar, velocity=88)
    at = INTRO
    for name in ("A", "B", "C", "B2", "D"):
        s.line(LEAD, MELODY[name], at, velocity=106, gate=0.86)
        chords = SECTIONS["B" if name == "B2" else name]
        for index, chord in enumerate(chords):
            low, high, power, pad, arpeggio = CHORDS[chord]
            bar = at + 4 * index
            parts.arp(s, arpeggio, bar, velocity=52)
            parts.octave_bass(s, low, high, bar)
            if name in ("B", "B2"):
                parts.pad(s, pad, bar)
            else:
                parts.stabs(s, power, bar, [x / 2 for x in range(8)], velocity=70, gate=0.5)
        if name == "D":
            for index, pattern in enumerate(D_DRUMS):
                s.drums(pattern, at + 4 * index, velocity=90)
        else:
            main, fill = DRUMS[name]
            parts.drum_bars(s, at, 8, main, fill=fill)
        at += 4 * len(chords)
    return s.song(END, loop=(INTRO, END))
