"""보스 진화 곡: 열혈 — 무겁게 쌓아 올리다(0~2초 심장박동·반음 오르기) 흰 번쩍(2.25초)에 터지고, 이름 띠(3.5초)에
금관 세 음, 한마디(4.5초) 동안 버틴다. 한 번만, 12박(6초, 진화 장면 6.5초 안).

C단조 120BPM(1박 = 0.5초). 선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, Score

BPM = 120
END = 12
HIT, BAND = 4.5, 7          # 번쩍(2.25초)·이름 띠(3.5초)의 박


def song():
    s = Score(BPM)
    s.line(LEAD, "r:1.5 C5:.5 Db5:.5 D5:.5 Eb5:.5 E5:.5 F#5:.25 G5:.25 C6:2.5 Ab5:.5 Bb5:.5 C6:2.5 r:1.5", 0,
           velocity=110, gate=0.92)
    s.line(BASS, "C2:.5 r:.5 C2:.5 r:.5 C2:.5 r:.5 C2:.5 G1:.5 r:.5 C2:2.5 Ab1:.5 Bb1:.5 C2:3 r:1", 0,
           velocity=118, gate=0.9)
    s.chord(HARMONY, "Eb5+G5", HIT, 2.5, velocity=84, gate=0.95)
    s.chord(HARMONY, "F5+Ab5", BAND, 0.5, velocity=84, gate=0.9)
    s.chord(HARMONY, "G5+Bb5", BAND + 0.5, 0.5, velocity=84, gate=0.9)
    s.chord(HARMONY, "Eb5+G5", BAND + 1, 2.5, velocity=80, gate=0.95)
    parts.arp(s, "C6 Eb6 G6 C7", HIT, 2.5, velocity=56)
    parts.arp(s, "C6 Eb6 G6 C7", BAND + 1, 2.5, velocity=50)
    marks = {0: "k", 4: "k", 8: "k", **{n: "S" for n in range(12, 18)}, 18: "x", 22: "k", 26: "k", 28: "K", 30: "K",
             32: "x"}
    s.drums(parts.sixteenths(marks, END), 0, velocity=90)
    return s.song(END)
