"""팀 짜기 곡: 관공서 익살 — 서류 넘기는 듯 가벼운 행진. 16마디 되풀이(약 33초).

F장조 116BPM. 스타카토 주선율에 오-파 베이스, 반짝이는 타자기 소리(뒷박 똑딱)와 네 마디마다 '땡'(줄 바꿈 종).
선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, LEAD, SPARKLE, Score

BPM = 116
END = 64

CHORDS = {   # 베이스 근음, 5음, 뒷박 찌르기
    "F": ("F2", "C3", "A3+C4"), "C7": ("C3", "G2", "E4+Bb4"), "Bb": ("Bb2", "F3", "D4+F4"),
    "Dm": ("D3", "A2", "F4+A4"), "G7": ("G2", "D3", "B3+F4"),
}
BARS = ["F", "C7", "F", "Bb C7", "F", "Dm", "G7", "C7", "Bb", "F", "C7", "F", "Bb", "F", "C7", "F"]
MELODY = ("C5:.5 F5:.25 r:.25 A5:.5 F5:.25 r:.25 C6:1 A5:1 | Bb5:.5 G5:.25 r:.25 E5:.5 G5:.25 r:.25 C5:1 r:1 | "
          "A4:.5 C5:.5 F5:.5 A5:.5 G5:.25 F5:.25 E5:.25 F5:.25 G5:1 | Bb5:1 A5:.5 G5:.5 E5:1 C5:1 | "
          "C5:.5 F5:.25 r:.25 A5:.5 F5:.25 r:.25 C6:1 A5:1 | D6:.5 A5:.25 r:.25 F5:.5 A5:.25 r:.25 D5:1 F5:1 | "
          "B5:.5 G5:.25 r:.25 D5:.5 F5:.25 r:.25 B4:1 D5:1 | C5:.25 D5:.25 E5:.25 F5:.25 G5:.5 Bb5:.5 C6:1 r:1 | "
          "D5:1 F5:.5 Bb5:1.5 A5:.5 G5:.5 | A5:1 F5:.5 C5:1.5 r:1 | G5:.5 A5:.5 Bb5:.5 G5:.5 E5:1 C5:1 | "
          "F5:.5 G5:.5 A5:.5 C6:.5 A5:1 F5:1 | D6:1 C6:.5 Bb5:1.5 A5:.5 G5:.5 | A5:1 C6:.5 F5:1.5 r:1 | "
          "G5:.5 r:.5 G5:.5 r:.5 Bb5:.5 A5:.5 G5:.5 E5:.5 | F5:.5 C5:.5 A4:.5 C5:.5 F5:1 r:1")


def song():
    s = Score(BPM)
    s.line(LEAD, MELODY, 0, velocity=100, gate=0.75)
    for index, spec in enumerate(BARS):
        bar = 4 * index
        names = spec.split()
        for part, name in enumerate(names):
            root, fifth, stab = CHORDS[name]
            start, half = bar + part * 4 / len(names), 4 / len(names)
            s.line(BASS, f"{root}:1 r:1 {fifth}:1 r:1" if half == 4 else f"{root}:1 r:1", start, velocity=110, gate=0.6)
            parts.stabs(s, stab, start, [1, 3] if half == 4 else [1], velocity=64, gate=0.4)
        if index < 8:                                      # 타자기: 뒷박 똑딱
            s.line(SPARKLE, "r:.75 C7:.25 r:1 r:.75 C7:.25 r:1", bar, velocity=40, gate=0.3)
        if index % 4 == 3:                                 # 네 마디마다 줄 바꿈 종
            s.line(SPARKLE, "r:3 F6:1", bar, velocity=58, gate=0.95)
        s.drums("k.h.s.h.k.h.s.h." if index % 8 != 7 else "k.h.s.h.k.h.sSs.", bar, velocity=76)
    return s.song(END, loop=(0, END))
