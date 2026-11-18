"""제목 곡(오프닝·제목·안내·엔딩 모음): 관공서 익살 — 행사 개막 팡파르 4마디 → 경쾌한 행진 24마디 되풀이.

B♭장조 132BPM. 되풀이는 A(8)·B(8, 버금딸림조 E♭)·A'(8, 반짝이 아르페지오)이고 약 43.6초다. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, SPARKLE, Score

BPM = 132
INTRO = 16                       # 박(4마디)
END = INTRO + 96                 # 되풀이 24마디

# 화음: (베이스 근음, 베이스 5음, 뒷박 찌르기 두 음, 반짝이 아르페지오 넷)
CHORDS = {
    "Bb": ("Bb2", "F3", "D4+F4", "Bb5 D6 F6 D6"),
    "Bb7": ("Bb2", "F3", "D4+Ab4", "Bb5 D6 F6 Ab6"),
    "F": ("F2", "C3", "A3+C4", "A5 C6 F6 C6"),
    "F7": ("F2", "C3", "A3+Eb4", "A5 C6 Eb6 C6"),
    "Eb": ("Eb2", "Bb2", "Eb4+G4", "G5 Bb5 Eb6 Bb5"),
    "Gm": ("G2", "D3", "Bb3+D4", "G5 Bb5 D6 Bb5"),
    "C7": ("C3", "G2", "E4+G4", "E5 G5 Bb5 G5"),
    "Ab": ("Ab2", "Eb3", "C4+Eb4", "Ab5 C6 Eb6 C6"),
}
# 마디마다 화음(둘이면 반 마디씩)
A = ["Bb", "F7", "Bb", "Eb F", "Bb", "Gm", "C7", "F7"]
B = ["Eb", "Bb7", "Eb", "Ab", "Eb", "C7", "F7", "Bb7"]
A2 = ["Bb", "F7", "Bb", "Eb F", "Bb", "Gm", "Eb F7", "Bb"]

MELODY_A = ("F5:.75 D5:.25 Bb4:1 D5:.5 F5:.5 Bb5:1 | A5:.75 G5:.25 F5:.5 Eb5:.5 C5:1 r:1 | "
            "D5:.5 Eb5:.5 F5:.5 G5:.5 F5:1 D5:1 | G5:.5 F5:.5 Eb5:.5 G5:.5 F5:1.5 r:.5 | "
            "F5:.75 D5:.25 Bb4:1 D5:.5 F5:.5 Bb5:1 | Bb5:.75 A5:.25 G5:1 D5:1 G5:1 | ")
MELODY = {
    "A": MELODY_A + "E5:.5 F5:.5 G5:.5 Bb5:.5 A5:1 G5:1 | F5:1 C5:.5 D5:.5 Eb5:1 r:1",
    "B": ("G5:.5 G5:.5 G5:.5 Ab5:.5 Bb5:2 | Ab5:.5 Ab5:.5 Ab5:.5 G5:.5 F5:2 | "
          "Eb5:.5 F5:.5 G5:.5 Eb5:.5 Bb5:1 G5:1 | C6:1.5 Bb5:.5 Ab5:1 Eb5:1 | "
          "G5:.5 G5:.5 G5:.5 Ab5:.5 Bb5:2 | Bb5:.5 G5:.5 E5:.5 G5:.5 C6:2 | "
          "A5:.5 C6:.5 A5:.5 F5:.5 Eb5:1 C5:1 | D5:.5 Eb5:.5 F5:.5 Ab5:.5 F5:1 r:1"),
    "A2": MELODY_A + "G5:.5 A5:.5 Bb5:.5 C6:.5 A5:1 F5:1 | Bb5:1.5 F5:.5 Bb4:1 r:1",
}
FANFARE = ("Bb4:.75 Bb4:.25 D5:.75 D5:.25 F5:2 Eb5:.75 Eb5:.25 G5:.75 G5:.25 Bb5:2 "
           "A5:.75 A5:.25 C6:.75 A5:.25 F5:1 G5:.5 A5:.5 Bb5:3 r:1")      # 여는 팡파르 4마디(엔딩 크레딧도 쓴다)
# B 절에서 주선율이 길게 끌 때 반짝이가 짧게 대꾸한다
ANSWER_B = ("r:2.5 G6:.25 F6:.25 Eb6:.5 r:.5 | r:2.5 F6:.25 Eb6:.25 D6:.5 r:.5 | r:4 | r:4 | "
            "r:2.5 G6:.25 F6:.25 Eb6:.5 r:.5 | r:2.5 E6:.25 F6:.25 G6:.5 r:.5 | r:4 | r:4")
# 절 끝 마디의 베이스는 다음 절로 걸어 올라간다
WALKS = {7: "F2:1 A2:1 C3:1 Eb3:1", 15: "Bb2:1 D3:1 F3:1 Ab3:1", 23: "Bb2:1 F2:1 Bb2:1 r:1"}


def _line(text: str) -> str:
    return text.replace("|", " ")


def accompany(s: Score, bars: list, at: float, *, sparkle: bool, first_bar: int) -> None:
    for index, spec in enumerate(bars):
        names = spec.split()
        half = 4 / len(names)
        bar = at + 4 * index
        if first_bar + index in WALKS:
            s.line(BASS, WALKS[first_bar + index], bar, velocity=112, gate=0.9)
        for part, name in enumerate(names):
            root, fifth, stab, arpeggio = CHORDS[name]
            start = bar + part * half
            if first_bar + index not in WALKS:
                if len(names) == 1:
                    s.line(BASS, f"{root}:2 {fifth}:2", start, velocity=112, gate=0.9)
                else:
                    s.line(BASS, f"{root}:{half}", start, velocity=112, gate=0.9)
            for beat in range(int(half)):                        # 오-파: 베이스 앞박, 찌르기 뒷박
                if beat % 2 == 1:
                    s.chord(HARMONY, stab, start + beat, 0.5, velocity=72, gate=0.5)
            if sparkle:
                s.line(SPARKLE, " ".join(f"{n}:.5" for n in (arpeggio.split() * 2)[: int(half * 2)]), start,
                       velocity=56, gate=0.8)


def song():
    s = Score(BPM)
    # ── 팡파르(한 번) ──
    s.line(LEAD, FANFARE, 0, velocity=108, gate=0.9)
    s.line(HARMONY, FANFARE, 0, velocity=78, gate=0.9, shift=-12)
    s.line(SPARKLE, "Bb5:.25 D6:.25 F6:.25 Bb6:.25 " * 3 + "r:1", 12, velocity=60, gate=0.8)
    s.line(BASS, "Bb2:2 F2:2 Eb3:2 Bb2:2 F2:2 C3:2 Bb2:3 r:1", 0, velocity=112, gate=0.9)
    for bar, pattern in enumerate(("k...s...k...s...", "k...s...k...s.s.", "k.s.k.s.ssssSSSS", "x...........s.ss")):
        s.drums(pattern, 4 * bar, velocity=88)
    # ── 행진(되풀이) ──
    at = INTRO
    for name, bars, answer in (("A", A, None), ("B", B, ANSWER_B), ("A2", A2, None)):
        first = (at - INTRO) // 4
        s.line(LEAD, _line(MELODY[name]), at, velocity=104, gate=0.88)
        if answer:
            s.line(SPARKLE, _line(answer), at, velocity=60, gate=0.8)
        accompany(s, bars, at, sparkle=name == "A2", first_bar=int(first))
        for bar in range(8):
            pattern = "k.h.s.h.k.h.s.h." if bar < 7 else "k.h.s.h.k.h.sSsS"
            s.drums(("x" + pattern[1:]) if bar == 0 else pattern, at + 4 * bar, velocity=88)
        at += 32
    return s.song(END, loop=(INTRO, END))
