"""대진 소개 곡: 열혈 — 3초 안의 짧은 긴장(작은북 몰아치기·반음씩 오르기) → 터짐. 한 번만.

D단조 150BPM, 7박(2.8초). 선율은 새로 지었다.
"""
from tools.ministry_fighter_music import parts
from tools.ministry_fighter_music.score import BASS, HARMONY, LEAD, Score

BPM = 150
END = 7


def song():
    s = Score(BPM)
    s.line(LEAD, "D5:.25 D#5:.25 E5:.25 F5:.25 F#5:.25 G5:.25 G#5:.25 A5:.25 A#5:.25 B5:.25 C6:.25 C#6:.25 "
                 "A5:1 D6:2 D5:.5 r:.5", 0, velocity=108, gate=0.85)
    s.line(BASS, "D2:.5 " * 8 + "D2:2 D2:.5 r:.5", 0, velocity=112, gate=0.6)
    s.chord(HARMONY, "F5+A5", 4, 2, velocity=88, gate=0.95)
    s.chord(HARMONY, "D5+A5", 6, 0.5, velocity=88, gate=0.6)
    parts.arp(s, "D6 F6 A6 D7", 4, 1, velocity=60)
    s.drums("sssssssssSSSSSSS" + "x......." + "k.S.", 0, velocity=86)
    return s.song(END)
