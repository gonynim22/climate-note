"""이김 곡: 관공서 익살 — '승인되었습니다' 팡파르, 끝에 결재 도장 '쿵'. 한 번만, 8박(약 3.6초).

B♭장조 132BPM(제목 곡과 같은 조·빠르기). 선율은 새로 지었다.
"""
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, SPARKLE, Score

BPM = 132
END = 8
FANFARE = "Bb4:.25 D5:.25 F5:.25 Bb5:.75 A5:.25 Bb5:.25 C6:.5 D6:2 r:.5 Bb5:.5 F5:.5 Bb5:1 r:1"


def song():
    s = Score(BPM)
    s.line(LEAD, FANFARE, 0, velocity=110, gate=0.9)
    s.line(HARMONY, FANFARE, 0, velocity=76, gate=0.9, shift=-5)          # 4도 아래로 겹쳐 금관처럼
    s.line(BASS, "Bb2:1.5 F2:1 Bb2:2 r:.5 F2:1 Bb2:1 r:1", 0, velocity=112, gate=0.85)
    s.line(SPARKLE, "r:2.5 D6:.25 F6:.25 Bb6:.25 D7:.25 r:4.5", 0, velocity=56, gate=0.8)
    s.drums("ssssss....x.............x...K...", 0, velocity=88)
    s.drums("............................S...", 0, velocity=110)          # 도장: 큰북과 작은북을 함께
    return s.song(END)
