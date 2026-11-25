"""예고 곡: 엔딩 크레딧 중간 2027 예고(21.5초) 동안 멈춘 엔딩 곡 위에 아주 작게 깔리는 미스터리(2026-11-19 사용자 '멈춘
구간이 어색하다, 미스터리한 음악이라도 아주 작게'). 한 번만, 21박(21초).

60BPM이라 1박 = 1초 = 예고 60틱. 예고 화면 시간표(ending_scenes)에 맞춘다: 0~2.5초 화면이 깨지는 동안 잡음 지직(손질 다섯
2026-11-25에 1.5 → 2.5초) → 3초부터 낮은 D 울림(삼각파)과 엇나간 화음(D·F → D·Ab 세 온음 → C#·E·G 감화음)이 천천히 →
6초 그림이 떠오르면 오르골 같은 가는 네모파 선율(D단조, 메아리 하나) → 그림 동안 네 번 짧은 지직(GLITCHES 8.2·10.2·11.7·
14.3초) → 16초 다시 깨짐 지직 → 17초 끝 문구에 낮은 쿵 하나와 D단조 화음, 높은 D 한 번 → 20초부터 조용(크레딧이 다시
굴러가며 엔딩 곡이 이어질 때 겹치지 않게). 셈여림을 낮게 두어 엔딩 곡보다 훨씬 작다. 선율은 새로 지었다.
"""
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, SPARKLE, Score

BPM = 60
END = 21
GLITCH_BEATS = tuple(tick / 60 for tick in (490, 610, 700, 860))     # ending_scenes.GLITCHES 시작 틱 / 60


def song():
    s = Score(BPM)
    s.drums("hh.h..hhh.h.hh.hhh.h", 0, step=0.125, velocity=44)       # 화면이 깨지는 동안 지직(2.5초)
    for beat in GLITCH_BEATS:
        s.drums("hh", beat, step=0.125, velocity=34)                    # 그림이 잠깐 깨질 때
    s.drums("h.hh", 16, step=0.125, velocity=40)                        # 그림이 다시 깨질 때
    s.line(BASS, "D2:4!24 D2:4!28 D2:5!32", 3, gate=0.99)                 # 낮은 울림, 조금씩 커진다
    s.chord(HARMONY, "D3+F3", 3, 4, velocity=18, gate=0.98)
    s.chord(HARMONY, "D3+Ab3", 7, 4, velocity=20, gate=0.98)
    s.chord(HARMONY, "C#3+E3+G3", 11, 5, velocity=20, gate=0.96)
    box = "A5:1 F5:1 D5:1 C#5:1 | D5:2 r:1 Bb5:1 | A5:.5 E5:.5 C#5:1"
    s.line(SPARKLE, box, 6, velocity=46, gate=0.45)                      # 오르골
    s.line(LEAD, box, 6.5, velocity=12, gate=0.35)                       # 반 박 늦은 메아리
    s.drums("k", 17, velocity=36)                                        # 끝 문구에 낮은 쿵
    s.line(BASS, "D2:2.6!32", 17, gate=1.0)
    s.chord(HARMONY, "D3+F3+A3", 17, 2.6, velocity=18, gate=1.0)
    s.line(SPARKLE, "r:.5 D6:1!36 A5:1!24", 17, gate=0.5)
    return s.song(END)
