"""짐 곡: 관공서 익살 — '반려' 도장 두 번 '쿵쿵' 뒤 맥 빠지게 내려앉음(긴 음이 떨며 엇나간 베이스 위에 남는다).
한 번만, 6박(3.6초). 짐·비김에 같이 쓴다.

A단조 쪽 100BPM. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, Score

BPM = 100
END = 6


def song():
    s = Score(BPM)
    s.drums("K.S.", 0, velocity=96)
    s.line(LEAD, "r:1 E5:.5 C5:.5 A4:.5 Ab4:.5 G4:2.5 r:.5", 0, velocity=100, gate=0.95)
    s.chord(HARMONY, "A3+C4", 1, 1, velocity=66, gate=0.9)
    s.chord(HARMONY, "F3+A3", 2, 1, velocity=62, gate=0.9)
    s.line(BASS, "r:1 A2:1 F2:1 Db2:2.5 r:.5", 0, velocity=108, gate=0.95)
    return s.song(END)
