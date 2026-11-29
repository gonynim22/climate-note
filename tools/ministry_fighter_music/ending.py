"""우승·엔딩 곡: 관공서 익살과 감동 — 행사 마무리. 처음 한 번 30마디(정확히 75초: 엔딩 96.5초 가운데 크레딧 중간 예고 21.5초는 일시정지라 곡으로는 75초) → 우승 화면에서 8마디 되풀이.

B♭장조 96BPM(1마디 2.5초). 엔딩 장면(ending.json scenes)에 맞춘 차례:
깨어남(0초~, 1~4마디: 조용한 반짝임) → 노을(9초~, 5~10마디: 제목 곡 선율을 느리게) → 겨울밤(24초~, 11~14마디: 눈송이
종소리와 긴 음) → 내민 손(35초~, 15~18마디: 낮고 조용한 받침 위 혼잣말 같은 선율이 마지막 마디에 밝은 화음으로 올라간다,
2026-11-27) → 주장(45초~, 19~22마디: 북이 돌아오며 올라간다) → 봄(55초~, 23~26마디: 밝게 다 함께) → 크레딧
(66초~, 27~30마디: 제목 곡의 여는 팡파르) → 우승 화면(31~38마디: 제목 곡 행진을 부드럽게 되풀이).
제목 곡(tools/ministry_fighter_music/title.py)의 선율·팡파르를 다시 쓴다. 새로 지은 부분도 모두 새 선율이다.
"""
from tools.ministry_fighter_music import parts, title
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, SPARKLE, Score

BPM = 96
FIRST = 120                      # 처음 한 번(30마디 = 75초)
END = FIRST + 32                 # 우승 화면 되풀이 8마디

CHORDS = {   # 베이스 근음·5음, 받침, 반짝이(느린 8분), 찌르기
    "Bb": ("Bb2", "F3", "D4+F4", "Bb5 D6 F6 D6"), "Gm": ("G2", "D3", "Bb3+D4", "G5 Bb5 D6 Bb5"),
    "Eb": ("Eb2", "Bb2", "Eb4+G4", "G5 Bb5 Eb6 Bb5"), "F": ("F2", "C3", "A3+C4", "A5 C6 F6 C6"),
    "F7": ("F2", "C3", "A3+Eb4", "A5 C6 Eb6 C6"), "Cm": ("C3", "G2", "Eb4+G4", "G5 C6 Eb6 C6"),
}
WAKE = ["Bb", "Gm", "Eb", "F"]
DUSK = ["Bb", "F7", "Bb", "Eb F", "Bb", "Gm"]
NIGHT = ["Eb", "Bb", "Cm", "F"]
COMFORT = ["Gm", "Eb", "Cm", "F7"]       # 내민 손: 단조로 머물다 마지막 마디가 딸림화음으로 열려 주장 장면의 B♭로 풀린다
CAPTAIN = ["Bb", "Gm", "Eb", "F"]
SPRING = ["Bb", "F", "Eb", "F"]


def _bars(s: Score, bars: list, at: float, *, bass: str, harmony: str | None, sparkle_step: float | None,
          sparkle_velocity: int = 44) -> None:
    for index, spec in enumerate(bars):
        names = spec.split()
        for part, name in enumerate(names):
            root, fifth, pad, bells = CHORDS[name]
            beats = 4 / len(names)
            start = at + 4 * index + part * beats
            if bass == "whole":
                s.line(BASS, f"{root}:{beats}", start, velocity=100, gate=0.97)
            elif bass == "half":
                s.line(BASS, f"{root}:{beats / 2} {fifth}:{beats / 2}", start, velocity=104, gate=0.95)
            else:                                                        # 오-파
                s.line(BASS, " ".join([f"{root}:1", "r:1", f"{fifth}:1", "r:1"][: int(beats)]), start,
                       velocity=108, gate=0.8)
            if harmony == "pad":
                parts.pad(s, pad, start, beats, velocity=54)
            elif harmony == "stabs":
                parts.stabs(s, pad, start, [1, 3][: int(beats / 2)], velocity=64, gate=0.5)
            if sparkle_step:
                parts.arp(s, bells, start, beats, step=sparkle_step, velocity=sparkle_velocity, gate=0.9)


def song():
    s = Score(BPM)
    # 깨어남(1~4마디)
    _bars(s, WAKE, 0, bass="whole", harmony="pad", sparkle_step=0.5, sparkle_velocity=40)
    s.line(LEAD, "r:4 r:4 G5:2 F5:1 Eb5:1 | F5:3 r:1", 0, velocity=76, gate=0.95)
    # 노을(5~10마디): 제목 곡 선율을 느리게
    _bars(s, DUSK, 16, bass="half", harmony="pad", sparkle_step=None)
    s.line(LEAD, title.MELODY_A, 16, velocity=92, gate=0.9)
    # 겨울밤(11~14마디): 눈송이 종소리
    _bars(s, NIGHT, 40, bass="whole", harmony=None, sparkle_step=0.5, sparkle_velocity=38)
    s.line(LEAD, "G5:2 Bb5:2 | F5:4 | Eb5:2 G5:2 | F5:2 A5:2", 40, velocity=80, gate=0.97)
    # 내민 손(15~18마디, 2026-11-27): 낮은 받침과 느린 반짝임 위에 조용한 선율, 마지막 마디에 올라가며 열린다
    _bars(s, COMFORT, 56, bass="whole", harmony="pad", sparkle_step=1.0, sparkle_velocity=32)
    s.line(LEAD, "D5:2 Bb4:2 | G4:4 | Eb5:2 D5:1 C5:1 | C5:1 D5:1 Eb5:1 F5:1", 56, velocity=72, gate=0.97)
    # 주장(19~22마디): 북이 돌아오며 올라간다
    _bars(s, CAPTAIN, 72, bass="oompah", harmony="stabs", sparkle_step=None)
    s.line(LEAD, "D5:.5 F5:.5 Bb5:1 A5:1 F5:1 | G5:.5 Bb5:.5 D6:1 C6:1 Bb5:1 | Bb5:.5 C6:.5 Eb6:1 D6:1 C6:1 | "
                 "C6:2 A5:1 F5:1", 72, velocity=98, gate=0.9)
    for index, pattern in enumerate(("k...h...s...h...", "k...h...s...h...", "k...h...s...h...", "k...s...k.s.ssSS")):
        s.drums(pattern, 72 + 4 * index, velocity=72)
    # 봄(23~26마디): 밝게 다 함께
    _bars(s, SPRING, 88, bass="oompah", harmony="stabs", sparkle_step=0.25, sparkle_velocity=48)
    s.line(LEAD, "F5:1 Bb5:1 D6:1.5 C6:.5 | C6:1 A5:1 F5:2 | G5:1 Bb5:1 Eb6:1.5 D6:.5 | C6:1.5 D6:.5 C6:1 A5:1", 88,
           velocity=104, gate=0.9)
    parts.drum_bars(s, 88, 4, "k.h.s.h.k.h.s.h.", fill="k.h.s.h.k.h.sSsS", velocity=84)
    # 크레딧(27~30마디): 제목 곡의 여는 팡파르
    s.line(LEAD, title.FANFARE, 104, velocity=108, gate=0.9)
    s.line(HARMONY, title.FANFARE, 104, velocity=76, gate=0.9, shift=-12)
    s.line(SPARKLE, "Bb5:.25 D6:.25 F6:.25 Bb6:.25 " * 3 + "r:1", 116, velocity=58, gate=0.8)
    s.line(BASS, "Bb2:2 F2:2 Eb3:2 Bb2:2 F2:2 C3:2 Bb2:3 r:1", 104, velocity=112, gate=0.9)
    for index, pattern in enumerate(("x...s...k...s...", "k...s...k...s.s.", "k.s.k.s.ssssSSSS", "x...........s.ss")):
        s.drums(pattern, 104 + 4 * index, velocity=86)
    # 우승 화면(31~38마디, 되풀이): 제목 곡 행진을 부드럽게
    s.line(LEAD, title.MELODY["A"], FIRST, velocity=96, gate=0.88)
    title.accompany(s, title.A, FIRST, sparkle=False, first_bar=0)
    parts.drum_bars(s, FIRST, 8, "k.h.s.h.k.h.s.h.", fill="k.h.s.h.k.h.sSsS", velocity=72)
    return s.song(END, loop=(FIRST, END))
