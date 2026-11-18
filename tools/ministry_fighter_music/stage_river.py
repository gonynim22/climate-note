"""얕은 강물 무대 곡: 열혈 — 흐르는 아르페지오(물살)와 5음 음계 맛의 선율. 앞 2마디(물살·베이스) → 32마디 되풀이(약 53초).

A단조 144BPM. 되풀이는 A(8, A단조 5음 선율)·B(8, C장조 5음 후렴)·C(8, 반으로 늘인 잔잔한 다리)·A'(8)다.
반짝이 채널이 처음부터 끝까지 16분음표로 흐른다. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, LEAD, Score

BPM = 144
INTRO = 8
END = INTRO + 128

CHORDS = {   # 베이스 근음·5음·옥타브, 찌르기, 받침, 물살 아르페지오
    "Am": ("A1", "E2", "A2", "C4+E4", "C4+E4", "A5 C6 E6 C6"), "G": ("G1", "D2", "G2", "B3+D4", "B3+D4", "G5 B5 D6 B5"),
    "F": ("F1", "C2", "F2", "A3+C4", "A3+C4", "F5 A5 C6 A5"), "C": ("C2", "G2", "C3", "E4+G4", "E4+G4", "C6 E6 G6 E6"),
    "Em": ("E2", "B2", "E3", "G3+B3", "G3+B3", "E5 G5 B5 G5"), "Dm": ("D2", "A2", "D3", "F4+A4", "F4+A4", "D6 F6 A6 F6"),
}
SECTIONS = {
    "A": ["Am", "Am", "G", "G", "F", "G", "Am", "Am"],
    "B": ["C", "G", "Am", "Em", "F", "G", "Am", "Am"],
    "C": ["Dm", "Am", "Dm", "Em", "F", "C", "Dm", "Em"],
}
MELODY_A = ("E5:.5 G5:.5 A5:1 G5:.5 E5:.5 D5:1 | C5:.5 D5:.5 E5:.5 G5:.5 E5:2 | D5:.5 E5:.5 G5:1 A5:.5 G5:.5 E5:1 | "
            "D5:1.5 C5:.5 D5:2 | C5:.5 D5:.5 E5:.5 G5:.5 A5:1 C6:1 | D6:.5 C6:.5 A5:.5 G5:.5 A5:2 | "
            "E6:1 D6:.5 C6:.5 A5:1 G5:1 | A5:2 r:2")
MELODY = {
    "A": MELODY_A,
    "B": ("G5:1 A5:.5 G5:.5 E5:1 C5:1 | D5:1 E5:.5 G5:.5 D6:2 | C6:1 A5:.5 G5:.5 E5:1 G5:1 | G5:1.5 E5:.5 D5:2 | "
          "A5:1 C6:.5 A5:.5 G5:1 E5:1 | D5:.5 E5:.5 G5:.5 A5:.5 D6:2 | E6:1.5 D6:.5 C6:1 A5:1 | A5:1.5 G5:.5 A5:2"),
    "C": ("D5:2 F5:1 A5:1 | E5:3 C5:1 | D5:1 F5:1 A5:1 C6:1 | B5:3 G5:1 | A5:2 C6:2 | E6:2 D6:1 C6:1 | "
          "D6:2 C6:1 A5:1 | B5:2 E6:2"),
    "A2": MELODY_A,
}
DRUMS = {"A": ("k.h.s.h.kkh.s.h.", "k.h.s.h.k.ssSSSS"), "B": ("k.o.s.o.k.o.s.oo", "k.s.k.s.ssssSSSS"),
         "C": ("k.......s.....h.", "k.......s.s.SSSS"), "A2": ("k.h.s.h.kkh.s.h.", "k.h.s.h.k.h.sSsS")}


def _flow_bass(s: Score, chord: str, at: float) -> None:
    root, fifth, octave = CHORDS[chord][:3]
    s.line(BASS, f"{root}:.5 {fifth}:.5 {octave}:.5 {fifth}:.5 " * 2, at, velocity=108, gate=0.8)


def song():
    s = Score(BPM)
    for bar, chord in enumerate(("Am", "G")):                        # 물살과 베이스가 먼저 흐른다
        parts.arp(s, CHORDS[chord][5], 4 * bar, velocity=50)
        _flow_bass(s, chord, 4 * bar)
        s.drums("..h...h...h...h." if bar == 0 else "..h...h...h.sSSS", 4 * bar, velocity=86)
    at = INTRO
    for name in ("A", "B", "C", "A2"):
        s.line(LEAD, MELODY[name], at, velocity=104, gate=0.9 if name != "C" else 0.96)
        for index, chord in enumerate(SECTIONS["A" if name == "A2" else name]):
            root, fifth, _octave, stab, pad, water = CHORDS[chord]
            bar = at + 4 * index
            parts.arp(s, water, bar, velocity=50 if name != "C" else 44)
            if name == "C":
                s.line(BASS, f"{root}:2 {fifth}:2", bar, velocity=108, gate=0.95)
                parts.pad(s, pad, bar, velocity=56)
            else:
                _flow_bass(s, chord, bar)
                if name == "B":
                    parts.pad(s, pad, bar)
                else:
                    parts.stabs(s, stab, bar, [1.5, 3], velocity=66)
        main, fill = DRUMS[name]
        parts.drum_bars(s, at, 8, main, fill=fill, crash=name != "C")
        at += 32
    return s.song(END, loop=(INTRO, END))
