"""보스 진화 곡: 열혈 — 심장박동(0~1.5초) 위에 기운·그림자·변함(1.5~5초) 동안 반음씩 오르며 긴장을 쌓다가 흰 번쩍
(5.0초)에 터지고, 이름 띠(5.5초)에 금관 세 음, 한마디(6.5초~) 동안 버틴다. 한 번만, 16.5박(8.25초, 진화 장면 8.5초 안,
손질 다섯 2026-11-25에 6초 → 8.5초로 다시 지음).

C단조 120BPM(1박 = 0.5초). 선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, Score

BPM = 120
END = 16.5
HIT, BAND = 10, 11          # 번쩍(5.0초)·이름 띠(5.5초)의 박(evolution.FLASH_START 300틱·band 330틱)


def song():
    s = Score(BPM)
    s.line(LEAD, "r:3 C5:1 Db5:1 D5:1 Eb5:1 E5:.5 F5:.5 F#5:.5 G5:.5 G5:1 C6:3 Ab5:.5 Bb5:.5 C6:2 r:.5", 0,
           velocity=110, gate=0.92)
    s.line(BASS, "C2:.5 r:.5 C2:.5 r:.5 C2:.5 r:.5 C2:.5 r:.5 C2:.5 r:.5 C2:.5 r:.5 C2:1 Db2:1 D2:1 Eb2:.5 G1:.5 "
           "C2:3 Ab1:.5 Bb1:.5 C2:2 r:.5", 0, velocity=118, gate=0.9)
    s.chord(HARMONY, "Eb5+G5", HIT, 1, velocity=84, gate=0.95)
    s.chord(HARMONY, "F5+Ab5", BAND, 0.5, velocity=84, gate=0.9)
    s.chord(HARMONY, "G5+Bb5", BAND + 0.5, 0.5, velocity=84, gate=0.9)
    s.chord(HARMONY, "Eb5+G5", BAND + 1, 4, velocity=62, gate=0.95)
    parts.arp(s, "C6 Eb6 G6 C7", HIT, 1, velocity=56)
    parts.arp(s, "C6 Eb6 G6 C7", BAND + 1, 4, velocity=38)
    marks = {**{n: "k" for n in range(0, 32, 4)}, 30: "k", **{n: "S" for n in range(32, 40)}, 40: "X", 44: "k",
             48: "k", 52: "k", 56: "k", 60: "x"}                     # 끝 심벌은 7.5초(울림이 장면 안에 끝나게)
    s.drums(parts.sixteenths(marks, END), 0, velocity=90)
    return s.song(END)
