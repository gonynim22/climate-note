"""화면 글자 따기: 겹낫표 『 』 복원 보강(2026-11-24, corner_brackets).

1. 모델이 겹낫표를 닮은 글자 목록 밖 글자(s » 7 a 등)로 읽은 자리: 한글 음절이 아닌 조각이고 괄호 안쪽 이웃이 한글(』 앞 ')'·『 뒤
   숫자 포함)이며 그 조각에 가장 가까운 덩어리 하나가 엄격 판정으로 겹낫표일 때만 바꾼다. CTC 위치가 괄호 밖 다른 글자의 왼쪽 끝에
   더 가까우면('』('를 '('로 읽음) 바꾸지 않는다.
2. 틈이 메워진 『 』: ┌ 테두리이고 높이 8화소 이상인 꺾임의 획 단면 절반 이상에 회색 골(진함–옅음–진함)이 있으면 겹낫표다.

시험 그림은 평가 자료에서 잘라 온 실제 화면의 회색 값이다(SLICES, 출처는 항목마다 적었다. output/screen_text_lab 의 실행 자료).
글자 픽셀 문턱(가장 진한 값의 0.15배)과 회색 골은 그림의 진하기에 달려 있어 그린 그림으로는 실제와 다른 이유로 통과한다.
조각 위치(CTC 위치를 화소로 옮긴 값)도 모델이 낸 그대로다.
"""
import base64
import zlib

import numpy as np
import pytest

import screen_text.corner_brackets as cb
from screen_text.corner_brackets import restore_corner_brackets

# 실제 화면 조각: 이름 → (높이, 폭, zlib+base64 회색 값, [(모델 글자, 화소 위치)], 출처 "자료:사례 줄 열")
SLICES = {
    "s_after_hangul": (14, 80, (
        "eNqVlIEKwCAIBe//f9rBKlNT14TRLD30GSGCvAbjh+XNjXl8GNXuxiALYnLocFqErvOENJ+uDnO+vwseVLyVZNaWV+vnpM54iX5u"
        "Ps0wsHTy+RruF89VZHjVPVAuZEHIT15sywcF8Wseah2PeHl891JVEHk+iS3kJe+tE6muEtrpLe8IYWuiwxpOFEy8H56Hj7k9bKmD"
        "pw=="
    ), [('연', 12.513274336283189), ('감', 28.86725663716814), ('s', 40.54867256637169), ('(', 56.90265486725664), ('2', 63.91150442477877), ('0', 70.9203539823009)], "brk2:gdi-0021 열 130~210"),
    "raquo_after_paren": (13, 74, (
        "eNq9klEOwCAIQ2/F/W/2lixj1Fim/oxEQkQKrUT8ZywfMN/gva2m2mB6Y3wzFIkIe0gtP7TKpStDZLtPJJkJLS4kiVFl+o9glK87"
        "QlZolU2YojJrJP9192Sv1hJn9+jYYWk+VDUeRwsj9NGOu7WJU6RduwDZ6Er3"
    ), [('~', 2.7924528301886937), ('2', 11.169811320754718), ('0', 17.452830188679258), ('2', 23.735849056603797), ('6', 30.01886792452831), (')', 34.207547169811335), ('»', 40.490566037735874), (' ', 48.8679245283019), ('1', 57.24528301886795), ('부', 65.62264150943398)], "brk2:gdi-0381 열 148~222"),
    "seven_before_digits": (13, 58, (
        "eNq9klEOwCAIQw/17n8s/hc1ViVl8WMZCUiUUqpG/Grgd2kHPZioIoPsXkU1d5y94SuyrZaTI0OTbOVz/INbSGIhE9BSSjzJt1mh"
        "ULoYETWVOMusuxk5JJ015XzVkXPU8/U3urMHEHhyPQ=="
    ), [('-', 2.080808080808081), (' ', 8.323232323232324), ('7', 18.727272727272727), ('2', 22.88888888888889), ('0', 29.13131313131313), ('2', 35.37373737373738), ('2', 41.61616161616162), ('환', 54.101010101010104)], "brk2:gdi-0684 열 0~58"),
    "a_mid_bracket": (27, 80, (
        "eNr7/5+64P1X7OIvzz4nyzyGFCTOz59wZj9DJw4dn4vfQRg3Fy88/Acm+ufE4gV7f6CZx8VH2Lxf9gzJIPqQHgMQyK2AiC6VA/EE"
        "W/+QbF41g/UXILWFiTFuzdpCLoZ+kGAvA2fB2o3VIgyRpJr3mI39AZB6xM+wEsS9wMN69///B6xsp8GSQFeSaN50hkQQtZEvE8Iv"
        "Zaj7/7+ZIQnCm4dqHrsAQfNCGdaD6Y/QSFnNEP//fzzDdAjvDop5vxgkCZonz/gOhd/NUPL/fyTDPGhooJh3lUEfRBUyAgEDdvO+"
        "Mcig8P9oMOzHad4cBk9wIAQDgR528+4xmKPw+xms/uEy758DA9MpAv49w+CFzD3Cynn1Py7zVjBoMuh+w27ep3fv3oEyzz6GCGTX"
        "ijIs/Y/LvAf8rDdLGHx/YTXPDZj6NwDpHaDohIEPWgzV/3GZ91SNYcL/X54MoT+xmhd1CmzeNlhKA4LfHgwhf9HNW30GwrqlzFAG"
        "ij8nBrdP2Mwr+s8IMm87JDmDQS6DCbRwQjLvG8Q564QYKv6BE4Qvg+ZV3OYdRYTfFAbpp/8xzGPIhuRy5on/oIm6iHEpbvNuMXhA"
        "RXYwc52FySbA8sdtmHn/riD03sDj3+8MutC0z8ewFi7byhANYUyFmYcBcJj3X4nzB4h6pcjQhpB9zs20DUSfFyJs3qkUEJCGmRfP"
        "sBtEFTMw2dhCQBioOGVmjJg5P4WDoYigeSsYokBgCdS8FZDSuUocDkxB/MPmoPJZZfE/wuYxQUUg5n0WZ7uEVcOjbZuuAqOUCPcZ"
        "QwA4Pf//v5xB8Qm++o2QeZfrYOA6RCCLIQ6PeVrN2MUPlezDoePv9O//6QcAHBbs4A=="
    ), [('서', 17.5), ('a', 40.0), ('(', 49.0), ('2', 58.0), ('0', 71.5)], "brk2:pdf-p01-z150-l14 열 176~256"),
    "paren_after_bracket": (18, 60, (
        "eNrdUjkOwDAMehT/f5b3DoldwI46ZGukqLYAHzQRNwfI74oyL5xBCQYuLN2cdVOwsyqMqZaxOVBu176ZaPuMG/Jqtl8Z5JWPfQct"
        "DB3ZBbLWptN1IKYgVFvect1JC+6VrsTXDrqHCtTVozuwH9VU6jYgDegNJXzW9pfQmfPM3Cl+dB6tlTxo"
    ), [('차', 13.06024096385542), ('(', 30.554216867469876), ('2', 39.3012048192771), ('0', 48.04819277108433), ('2', 56.79518072289156)], "brk2:gdi-0028 열 54~114"),
    "digit_after_bracket": (17, 60, (
        "eNrFUgkKwDAIy/8/ncEkrLZxuINNaC3FxCOS/xjCHlF4znjoI4UeCWHJED4dUZ3l3TNTgUiEuop+McRU2HoAGIu6iwVXrHq3VU9j"
        "XLDsCAt6bF/4S/3O2sGV0F1Zs1d4YaG/tg3mO3W1"
    ), [('은', 0.8347107438016508), (' ', 10.409090909090907), ('2', 30.925619834710744), ('0', 41.867768595041326), ('1', 47.3388429752066), ('9', 55.54545454545453)], "brk2:gdi-0204 열 125~185"),
    "square_and_paren": (28, 60, (
        "eNrtlC9PxDAUwJ+bwdSh5rHHB7hcQoKaIEEj7gMgzqFmSbAkCFIzUYudQVWdQ5AgyEKCwy85caL0vb6yru1gwcITa9f29/71vRrz"
        "L2PZn2+nNzUMUqdoBQ2OjyuAo8Yt3R3b+XUfnHpfwbrPaCZ9V6ihFWvSVjxYXWIxkJewfM54XB18DBo0KGNkQUF0go+gR0WTWjW7"
        "8gyH9qT3f6zNjvbzem/BiyfEl7dvEdsJFWnaV4ves/rwi3i5OQUVh6ui4EP2e+HgvFn79zvWXldt5rD2INg0SZcYkg0uBGwJidTM"
        "KjlmJRCU2vUrgd2I1eDvZjbr4+0Ez+azmold6S9rxNL2FMu14VI8Sj3VpC622TwTyzXpUux3hl5IWUn5JtZsMEN4YU7IuxZ7kKo/"
        "wzr/iNWZng6KdMIuALvbzHs34lb46c35U/IJSVWfEQ=="
    ), [('준', 5.5869565217391255), (']', 19.44565217391306), ('(', 30.99456521739131), ('2', 37.92391304347828), ('0', 51.782608695652186)], "brk2:gdi-0331 열 133~193"),
    "paren_hugging_bracket": (25, 60, (
        "eNrtlCFPxDAUx+tmzuwDcA4B4gQ4DCEhwVBBMoO9D3Ci7kJytYhTGNQMYhaLQTWIOQR2IZkgqb+koqLsvXbdG9sCQRKeWNrX9+v7"
        "999mzv3Hr+Nl9+PS1cnWDwQLkZT9is3bJJxfkfFyuK4kfJ+PWXKLiqozlmx9yuWyQw/SxeMX1F5r2KARU3OorNIHV8+lT0W25kc7"
        "u2KLvkSFskQB2HnTWMBczTSmAmvv0yVoekr75xWwbLMysGYfRpYXmAqsavvVvKCSyQwqqz0dd3T0vCPh+/jdQTLqjtCQ/XgNxYxJ"
        "c6hDtjrVbpTNWS9mCKibu441FyiAaja9vkQh3mwu24zNClKBLtgs+syZHGG9w86tUV1B7ghSbV/Lx9jgqH9c65K+DUm8EtQ0M2+O"
        "DSy+DZwFG8KbhNSArd+RRY+aNXOpp28wstFr2XWSrdxv2KnYlH/p9/QJ32MnOg=="
    ), [('준', 11.766233766233768), ('(', 30.35064935064935), ('2', 36.54545454545456), ('0', 48.93506493506496), ('2', 57.19480519480521)], "brk2:hwp-014 열 108~168"),
    "unit_ha": (18, 60, (
        "eNq9k7ERwyAMRbUge2gIjcAEXoA+PTWtW0pKOm2gYAxYOEcud8lFhUD+9+AjsMifA9pg3Pi0QQml3SMiYJp0Z/vMpnndW2STJCF3"
        "vW4DH7LOl+TdpONg5S1bt2RUerZ7F81gMwHmdsI8r3g5DQD+ah8AhTqxLH47uscSaMWiJPLK11kBK2Ow8lwyG32oWo2Lis4aWPUK"
        "XzoDin3YmC6ZcbojCc3FZRoVe4wMSru9DaZYMtHZmUS7Yk0U3mD9JvFAT9abVnV2N2Dzmv3mX/g7+4N4AhpMyCQ="
    ), [('.', 4.666666666666666), ('5', 13.333333333333332), ('h', 22.0), ('a', 30.666666666666664), (' ', 37.888888888888886), ('이', 48.0)], "sym:unit-00160 열 4~64"),
    "digit_eight": (13, 14, (
        "eNr7/x8ESrr+I4HVO/9jB89AxNPd78Gc601A4tOcC/PBvD8LgcTPnoqlCN6zVV8WQnhL/7/f93n2tBUwc/7++E8ZAAAAfays"
    ), [('1', 1.0), ('.', 4.0), ('8', 8.0)], "web:report-p006-z150-full0 열 0~14"),
    "valley_close_batang": (25, 60, (
        "eNr7/596YLNJ8NS35Gp+nckgTL7V/sqkqf9gl3QWxo5SI9Gyd94MCeTq/X+JIRCmV51UvUWMMEdHaZCo9SVfFNy/miTqTWR+/P//"
        "ng3rVi2eZ06i3hOMvr3//98rzO6bONVIiyStnzWT/qd3Qzkh2giJi07h/fi1/gt2+/H/p7n/Y4heHYTM6frDjfj1lgb+BJKPxdS+"
        "kqy3oeAPmD7AUgbWq0u03t9lS2HMKfFgvXpE6z3xCk0gRJ8U/5Kp9xkWvQZE6X2yC5u9hhD654cPHw7g1vuzHZteMwjdkVBXV7ef"
        "RP/6QPXWLwOCepL0RlZC6HvbwOAOKXoXXPhPewAAZsp8Sg=="
    ), [('서', 14.0512820512821), (']', 30.769230769230774), (' ', 41.21794871794873)], "brk:pdf-p02-z200-l15 열 383~443"),
    "valley_open_malgun": (21, 83, (
        "eNr7/x83+FvrHQIEThswZG7olf1F4r5PTvnwnyjwt/HY7Orq6qCVGDJXpTORjXxlYfUWXcnXO4/+YDNyf/bBCxcuvQey76syQIH7"
        "F4SRX6eVg0CBjGwBmDHjO1TrcV8uRkb5vu9YjCx5CWV/mNEGBmWCYb8RRr7zk0QBAVD/X5RTLF/Qoc1a8wePkTBwULjyL4bH/379"
        "iqrqZAFI3wMjuctEGDmJeyVqWH6Z7y/HysjIphC4GGHub4jrmrlWEzbyi6/KbRQj79qzGJXNXrVyZokhi8sjNANmsC8hbORBkdTf"
        "yEb+LeDq+g2R+tnMWfMXVX+pwC6CRn4NFzuMkoh+Bkhfg0mek4hEjY17OsbPCRo5hyfvN2q6bGePvg81IIxjEorityHcczAS0ZSg"
        "wvfIAnukTB+hJfUPBVwcxmGpKaHGHDyVX5AV33blqPtJKDcdUpA7ipl7bvbFOVtausRPvIfinHXyQlN+E8qeqySld2DPkJjgZzuP"
        "4VFCTnyRxal+GDWP/12Qk40GchaDrfrTzhn0nICBf6ZLswTeRys2/uTJyoCBNDuHNIQlWwg28rCY11uCpdJJp7k/iSyJfgITJM9a"
        "RID9JKrYw2uk8MafAVxhkICY/udzmPBGio1kn/PdC1YS+vx4Y80+h2IjD6L69OHBnxQbSR6449SMbOQbWwckIwE0C8H1"
    ), [('2', 5.925619834710744), ('.', 14.66528925619835), ('r', 30.396694214876035), ('기', 47.876033057851245), ('후', 72.34710743801654)], "pdfr:pdft-p02-z150-l25 열 57~140"),
    "valley_close_malgun": (21, 73, (
        "eNr7/58guKZb9he37KuD+8EAp4K3Xeug2i9JZeIxaAU7Axi8C1FBALWpCAW3ZZP/EGMQzEWfG2LgwJOziXSDsIGDIrQw6Jp0DPEG"
        "TdQ/hWpQM4JzSMj1y/+/z+7evbtDgqBBTaJHkLn7hVsRnNmsKrf/v7IARQgjqQbtEuiCs3+Es3It+P9j+6JFizqFiDbormYqKDw2"
        "8SGi/5R0lK7LewJh9LfXzxcMtNjtwAJ3FOJBBi3nXgxT8j1J+mQP33R0gw60z/6MbFCDtRUMIBs0k28jTMlygao/b1wVT6Ea9Ldj"
        "acYTfF6EGtQMD7KTCg4v/v8/r2J8A9Wgrm35WAx6tLKtohLZoNtbIYHy/4Sa2iUQvUVU9xhBgy75szPyy8shGwQDmyQUoJl5hZj9"
        "GwIGnVMWrLwOlD8NApuk/U+dhoAz9///f1F5Gqbs5HUCLvqTwrMAzGBAA4wobkOLNSwGfXJSvAtmrEMD68/9J8mgn+ECu4jNy/jD"
        "aLuI8tLvpBj00CcnP7/qImasbdFhErLw8iTCoJuOzSCDPJKSk5MT3DHT0Y9dtdG+fgChxwwc"
    ), [('고', 5.115702479338836), ('서', 29.58677685950414), (']', 43.57024793388433), ('공', 71.53719008264466)], "pdfr:pdft-p02-z150-l25 열 320~393"),
    "real_open_sharp": (30, 86, (
        "eNr7/5/m4EtjBBik36Wmqe/s/cpBoOkJVU11nI9LqrsXmffhMAi8wmkOsabq+CLzjouAwAZsCi8Gnvh/A5epXw/CwWuwqf5E+ncv"
        "w17cpl5jgINNKKbWm6GCaRDh60Vp/V8gpu7Dbeqfj1BQz3AOxdTDC1EBWPZ/F4uMGbPYKUKmwkES0zeMEPhzfnpxbvHMi39hAkcZ"
        "k7//PyGi8plIU/+qmvxHN/WQLpNbSl6yM6PhMaiInSzI6mkMS4g0dQvDVHRTH/DYPQAz7lnyQxL2J5ZycCZijifSVBf2d+imbmGY"
        "AmX1MuwG0/sZ1oJpfWviTL3AkP0f3dRvWvwtz/79//ekkUf/B1hkM8MeSECwysqKYpj6c8tNVENfqxp8wzD1/8dyWQYWfhYGuepP"
        "EIFdDNvAtIVqf38mhqno4KsF3+3/mKYCwZMDuw4+g/NeMrSDqN/ckdhCAN1QP4Y1/1FNvV2JCY78/69t/g8ouYNhFmFTdysJbvmP"
        "ZuqVOChwYHCBMXf8/z+HARghH/RFXxMy9WUCg9mD/+imwsF6hl3IqdqZIbJanmXDf/ym/k1iYSn8+Z9YU///atdQj7r9n4Cp/y/l"
        "3EctCfGbilxmEUoDg8fUIzJHaWAqCBBtalQpKv9U2EXcij/8HwUjHgAAyj0GxQ=="
    ), [('[', 15.94736842105263), ('기', 30.92763157894737), ('후', 55.89473684210526), ('에', 75.86842105263158)], "user:p002-z150-block0 열 24~110"),
    "real_close_sharp": (30, 90, (
        "eNr7/38UkAweXflFivKbkx6CqNX5KGAGNqWpzJ/wm/XjB4T+8A1ELmO4CKKmeiIBJ4YssIo10jCgBTaZi4ArfWQhNGM2xOQrGCpO"
        "M0yBeH/Dhg0rGBKB5FbiTNaHmlyFy+QFDHvh7BcMjfDQIGiy3h8wYKj69+HDhzlYTC5leA5nL2WwJt5kBiio+gWmME12l/4HY/4z"
        "4gcrsJSVleUiaLLaFTAAuhlIdmKa/I0zBc5exrBS0gSY2JbPnj3bluJw3sawFsa8whX0dwND2p//JMbgF1FRUV6QyQtnIANPhs4Z"
        "MxaAlNxRNvzy//80Bu9P6CafTnqGxWStF2DAUPV75cqVuSCTrdSAQIxBEUTxMYJINXOgygPCEo9BOmazSN5AM3mP8T18MYgaGnMY"
        "7oOodD6Ywn3MGhcgrEsL/hNj8vuXUPCZgMn/T31H0ZgtQsBktITw/BdOk8Hg753N0yZMnLXvBYooDpPnqSKD0/hMflHKz6Cob2mh"
        "K8Kgt5ywyXc3IUANwyE8Jn/VFuqCGPF3tx/DDJJCYzNek5cybICz/+goEDR5jjAC8OI1eQvDVDj7o5wxQZOnMGw8ggAf8IWzL0vS"
        "nqegUuR5vxbbcSJMfo5FdD7HA0yT/yyz4mJgF+BjZpBJe/CfCJPVdRDAA1Vy30w01f/uH9y95+hbKO+ZowwIiKthNfnmUmSwkaRq"
        "9sfhbWBw8Ptok2MkAACsTjZa"
    ), [('규', 9.368421052631561), ('정', 29.342105263157862), (']', 44.3223684210526), (' ', 54.309210526315724), ('별', 79.27631578947364)], "user:p002-z150-block0 열 470~560"),
    "real_scan_blur": (28, 104, (
        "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"
    ), [('[', 11.691891891891892), ('기', 30.372972972972974), ('상', 49.05405405405406), ('법', 72.40540540540542), (']', 86.41621621621623), (' ', 95.75675675675676)], "cond:kma-p017-scan20-block0 열 21~125"),
    "real_jpeg": (23, 95, (
        "eNrVVWtsFFUUHuLjBxptIqghEGipAUECpZSHoEBSrRI0UBHxgSARSlsKlNBogUqxUqxYIAKBogJGKBAryEMrmoCRQivIQwiUUtrS"
        "lt3udl/z2p33fJ477W6RJvDbk81s7p17vnPud75zBuhmsgyEdMMwTDJAlGGriNAL25I9pqQCkgFbB9oM+GiX+UQ08oFz6p7WoLKn"
        "5WVP27YtwOMHBARpTYgGLEVTZHbEjAgMOyKQh8bC0FkF9zW/1x+y71j7RBjnFYNuJXVs6JoRvBGGyEMLQTNMXaWXOHedxQ/fD31H"
        "6qjRw8a9zZI3DY0A/BHUF+2htWDCfaiJpakcX3gTKo+TW8FIqTrpRyCrDIrACLq37V/9hyG5JEkSQkF/e3s92mT8OmmmTWwAe8f/"
        "LBJDvqKHzgI8Cp6vI+YurMg+hosDMuGnKHehUbjaa8RkbOOHxR2r07PjuLg4rhe3wORbX5tvQ7sNVPSuNOC2hHUDqtjZgr7NxH9k"
        "xtCzcD+7hPyoKJQEglIX1TtyKoC6LvhMm9gl8sXrdd72xvIxxfR21GyFhfQUDjxyg9TB5w5yGV431nJbyzZt+nbWnFbjyJB1dMDQ"
        "2A+WEYMrTt0lBfxd1zm0kAkkEr3lhdcLgcvP5VAerZawmnuzGSHD2vjY0ZoGYA03fUxCvySOm5j8/oMFvOxIR2PqlDvdN79XCrS2"
        "dMEfzdaZOuihCKour3h1i61cGZmPMAWsnDP8kUq0iNbGB7ghJde0/IRzjIu8lNLti3ssD9uOdsGEFIUfcdgJyUfR9YPZTFzkZbB/"
        "OeVjD6QbIzNlSrZpxIuX585e7YPwYX/20vgo5UqdgPY5404plwevpB3eYcXpjw473CC0UE/4YqU4mCuQq6bKPJFYuzPxO6qCa/T8"
        "IOyvJ6QegL9w4LygvnZoba0oej5PzMl8J/3d/i80wDcoi3B52KJgwdBjZGxbeBFKe9dEOPWFLRqd0UPb03LPkDTaR+UCfyXEV1Hz"
        "BvInHzD3JSqsQaunTtuQOWvlvEJZbBxTENENkm/N71TIWHfdmpaw6w5uaCqUQycSKXVo1dl9HIl5nlmqtpw9cy3YOVVa8obd8jKN"
        "UxP4JQjNxG9RNUTLCpvlpTcpySg5pr9N6eT5vxbgcXrcpF+cc039loF3htGlivKybQevqx0dE1H3TQnCR85N7okl7O4Ba28GCVOz"
        "Ou0TihWwu4+6izC3DE350ZECbieuYPfRf8uamBw/KLlvrwVXI0wQqvxV/KWOSP+MLVaYMnFssRYOWeiEn7pHhqZbWrfsmzN6z43g"
        "tm4TU+7BhayVfUuS8vwUz7f+lbF1FNiC/mmfRVmrinPWlhQ8XoKIJwD7p6UKH4jBVywraIDptbrB1+7eScNCtdiEuDVwZSttXZ2S"
        "DgkalW4nd1LRTCKu8NH08ZPfePmtKTO4PMfN+302DW0zyg42z9wdtiX7bnQXDRO0sSlvGnpd3+U8dKP2peRGur9Hw7aeNbbJrlzw"
        "xDkqQbMtN6StF6kGKg4vYnUMRuE9+7+stJxBdJdpIhMWwetG/YB8WBRqw4jpx2k6nciY+gFrFKrGZ2mujtPHhhcJFC6AE7kBSiGa"
        "vQb5z2ob3bgn1YUanY+PacOTVAqZkvJ8s7QH1zP+yX5rLEeiNsq5pzju4binuSRulR7kfa7KLUvCInERlY7KEtfU7skbzmywGffy"
        "5F1si/L3mK7zlyRWE93Nts5fCNbUu49X/e0t07ExLWVCanoGfYdi2eN/bf8CZq1mMg=="
    ), [('[', 18.72340425531915), ('기', 30.244680851063833), ('상', 49.4468085106383), ('법', 64.80851063829788)], "cond:kma-p017-jpeg30-block0 열 12~107"),
    "partial_valley_open": (28, 200, (
        "eNr7/38UjILft9+hCjy/9h6P8he3/xBlCu3AluREIEhagSb8vlbauP87ksCDIBZGRrb2v9hNORkq7b8fUxjDFNqB9sIdSxYvzi7B"
        "kLhjrvMEmf/n6olzd37//3H9AYpfFhZ/ANM7pJKwGY9syqdiG3NzW//AQF+v0kvEu/DvfD9Lcwuvnt/4/dE7WzMwMGg+pvYKg6cQ"
        "1vd5kxav3bBmycze+sIYJUa2KQhFX9aESk96BWK9NE3B6gi4KSBw10TyKDhyM8Um/SHeJ3+62fMIxWp775xSaACfap62dM3atWuW"
        "NPU8AbnAEOaC++W2+T0zFztVXX/4/NW7rwjNB4xjFi3L0l4L9kcqAVNADoo3eAZm/MgQPYjbTQ+noSXfg+JL/hPvj98rnDwb+qfP"
        "m6Zg9hTsgmfICq81KTvOfIOaaAz7QFqXa50D+SONsCl/EmC8A8I1uN10qhHNH4ckSPEHDOwSnvIf3QW/uw0XPLhSZ7gNJW9o3AMn"
        "KYtekD/SCZuC8MclqXTcbpqYTw1//E7WeYDhgu1yW0FinXr3kFTOV7sDLnTN2kH+yCBsCsIfOwQawVn/2MY9LyAin5ef/P//fFnF"
        "i/8n1LKp4Y8Tsj2QHGqEcMHfBg2Qq/4flV2PpPKKehsoty5QOgryRyZBUxD++J4odhiYLmOUK1fNsqkF5eE1yszzPpQIMLEtXeoq"
        "oOzn1/ybQn98jbF8DnXBc4ToVOlTIGq1xA5ktRvVgqbPSVBa+BfkjyzCpsD88aVWoP3P/8/eHPOAnMMKoKj+v0+4ObLlzfIpH/6/"
        "sqBGfCyX3ggtMY2RXHBX3xWYhk7p+31A0f12cUXJjKeQcjebsCl/EgR9AgMDfYx9twHt/JrgDyqyH2q1guQuSukfgqiiij9u6Fb8"
        "xuKC/xdd+PS1BZKe4TLnuXEOYVMQ+QMJPNKpAzngovTc/xT4o03XsBhJ17uAgLf/sfnj//97O/YBs+TPZ3ur0hrOoMi8OzCxqU4x"
        "l7ApmP74caAxSADqj3mU+OPzkydISeVHkdPD/ygu+LtYX83YxtHR0cnV3NTT3dHWzspYR6vt7/+DC3cd2LFycmW0o0vqoifAdJWH"
        "xxQc/nhU5tx6/p4ONfyBWli2eD74j+6C9zNSll5/+eP/Vw8PpKr8/6tWBUZe6wwj3Zv/IfkjH68p2PyxQ6PuC1K6opo/fncmvkRq"
        "GZm8QJH96uH5FVXg8NP/f6JNX0D9UUDYFFR/3NdO/vmfBv742tz69T8+f3hhNtb+xJq/gvqjkLAp8PYVJDoEF/wnzR8Xj/4m7I1n"
        "dTtQW6qm6P7w/YHpjzi7d1B/FBE25Z2D1GkE77RUGjBgPjUKVIOcfVRsKizLuoZ8/7PyOJIpa/j6QNQFac5VhP3x6D1ai9viJZo/"
        "AjFD40+8DySSXpqVEzLlc602E6NkGNwnPxt4DSP9vJbaaRc++DtDnVG6BNp7nMtvZFkPD7O/C3yFGHnc+n7/PyfNsYLkDtbfCtu3"
        "aP5IwOwz/EnK+gv1RxNRpqA2mFcsP//n//U1L9A0XVh5FathJ/f+JMMfnl9Q/eFZjtmr/Vu9FsJ4aTGHKFPoDv5WF6I6+3vAAmx9"
        "NSj9IXAfUabQHxy8jOakfW/xefvkZ6JMGQWjgKoAAHLZ4FA="
    ), [('P', 9.325301204819278), ('a', 18.650602409638555), ('r', 32.63855421686747), ('t', 41.96385542168675), (' ', 51.28915662650603), ('I', 60.6144578313253), ('.', 67.60843373493977), ('[', 97.91566265060241), ('기', 111.90361445783134), ('후', 139.87951807228916), ('위', 158.53012048192772), ('기', 181.84337349397592), (' ', 195.83132530120483)], "pdfr2:pdft-p04-z125-l13 열 0~200"),
    "valley_h8": (18, 60, (
        "eNr7/58i8OX8l/vrUUTezbyHpubnwZ66/uN/UAUDO/+e0j23xhjIPK8mCATCPf//39HdharqhKlCWHqgtNsduMjfReXlXkF/YHp/"
        "Prh79+4GlY2Yet/YlXwHUu/jwr7DhH4HmueXO5cEKED0gsBTx6TvmHrv668G01Ns3sD1BlX8LfeYmqcC13vfRevuf0y9PwvUJ9/+"
        "cKVNqe8vsl5phJv//92uaaCZ+AqLf38sdBRkFfPbCtcK1rvp+OVlmhC9V2JEqz88DNTf+hdV75/fPxHg91+E3v+PHKSlIXoXxV0A"
        "W7EJYe+n3uIFf1IYGRCAMR1J7///cDdjgmf+VfG47Z3ZOekIQu9x75vgIPM9BtUbtTwZlFbaiyGg6z0ijkwSwtPnH0Po3at1GUTd"
        "1NmDqrerHAyC9R7B08aKhm5UN+8VN7UDAjMJVL3fD20Dg3rDR2ieQtarMgukZr4qSO8CWWPjkDUgvQ80VI3BIOQFHr3Ibl6YADSm"
        "NwGk13Ajjnx0O/cuws1GVkBgLA7SeyI3Gwhmg+3VsgIDx4OY2l9Aw/XN9k1gsP0NivT3/RDhTVtf/KcSAABciWR5"
    ), [('례', 1.3333333333333144), ('집', 16.0), (']', 30.66666666666663), ('을', 42.39999999999998), (' ', 51.19999999999999)], "pdfr:pdft-p02-z100-l10 열 248~308"),
    "valley_h7": (17, 60, (
        "eNr7/58m4H0OCHyE858//IuQ/Hfp6//8/Py8iPtQgddtubk74dJPom5dvx7wAsL5Wpp2NdUWSe9q4VMg2u80hP/J6MT/n7ldcL3p"
        "CaHR0R9+Xr169eD893+Vnl1zAIlevHjx/O4f//+7n0fWO7cSSPyVRdL7Hkj98EmcNWvWtf/6L284ArmX586dO4fr1f//nheQ9W5I"
        "BhKvtNH0/i9fBOZC9YLAedP/IL35JmH5iXchQn9Cuu4c89oG15sSi0Nv2Eaw3v+xu5EC4FjvnNdw3tvw8C/IelNjoXpP2vwD651i"
        "mjNlyuSI6o+vb8PArQWH/iLHFbq9ry3A8eJ5Aabhz/nJSOAjst6KBcAQvLdMHKr3jR84kIB61wLBnKNgzvVDH7GmkTOJBfkFE07o"
        "QPReSXr8H6r3IBB0x4E53yLr8SUziJv/rfn9H6YXRO6Mh/D6OwjrRQBUvZNaQOSt9zj0vsKmd3cxhPc4pwAIUrJ+YdW7+t/9LGR+"
        "8jNwtP79T3cAAFkdftg="
    ), [('은', 12.655172413793096), ('대', 37.32758620689654), ('기', 51.03448275862067)], "brk2:pdf-p05-z75-l04 열 97~157"),
    "valley_frame_not_corner": (25, 89, (
        "eNr7/3+ogr/dYsaVT1HFjiprZV1AV9ckY9fwjCSjT1tzrEITupvKHvcHTeznag3WxUQYd+7R21fPLk5c8/3//16edWChBw///P/z"
        "7ub6/T//nxZP+YOhZS7nciIM5mNkFZCRZtZ5ADf47zQxJnZhBVlmw0dAg1P/wlR+Kpv2E8yYT8jgnyu7Nn5+ev7n/9+ZfMuA/D6o"
        "i/+/v/zj/5cYkS3A4BFPgxn8Yomx5imowSvwG/xjkRHrIhBjs1Dqd2SDgeBPB3/vXySDf7QLcsrxsSW8Isbg///X8swHkjd0Te6B"
        "eP0Ig//O5jO8/x9s8PHi/HP//0/iTn3z/3sff9oPoMFcBA1ezy3w//8zZ9VzYF4/7waYe6eJ5CVrtL8HGswhLKG86P87Wy2QPT8i"
        "ZC6DDF5J0GCBBf+feSvsh/D6BXZAGJ9LJaf+/tnMGfv5tEQdOCie6rl8BnmkXvggssGPotxKsBq8QWD5dTuTM1DeBCmIyy+7O5wA"
        "Oa9S5sRp2aVgoS+eardBVKDaXZDBsPR+3bzKHZfBmhkbN524ePHUwa0rItRvgFw1y272d0hAv3i+vfAFROVqAd8r/5/m8zT+QTHY"
        "bpondoN5pPf93WrFqWxs7xWWqC55EiT45uf/7xMy2+8AmatUOSZBQ32hNBMns3AHyMr53AQN3qa2FylZBwR8hbHPx7L1gBMiXwMs"
        "HX/YNm/zW0g65l5NyODPV//+/71n4Y77Lx7du3HELOcLXGa7QGBPZ1tzAgfcYAQgwuD//6f+/9SoxCisoq6lZ2jiexVhML9tTkFx"
        "eRRWg3nWEjYYBJZz9mGIbRcAB8VWPmwG820EUTd2bJ9njtfgZRy9kEC+cv03wuDkNSuXLS7j6sRUP19wNyjNlOiGhuYswGfwKUVV"
        "NxdnR1tpRqY4uMGCloGhETFe4NIJ3WBJUGH0t0YICATxGfz/w5Ed28Fg112Y0GGn++CsVf0EU/lKq+cUVFV/cEt9fvh/FJACAJZM"
        "jIA="
    ), [('길', 5.272727272727252), ('잡', 26.11688311688306), ('이', 42.792207792207705), (']', 59.467532467532465)], "pdfr2:pdft-p05-z125-l09 열 520~609"),
}


def real(name):
    """SLICES의 회색 조각을 RGB 배열로. 회색으로 바꿔도 이 규칙의 판정(휘도로 잰다)은 원본 RGB와 같았다."""
    height, width, data, _, _ = SLICES[name]
    gray = np.frombuffer(zlib.decompress(base64.b64decode(data)), np.uint8).reshape(height, width)
    return np.repeat(gray[:, :, None], 3, axis=2)


def read(name, pieces=None):
    """조각을 낫표 규칙에 넣은 글자열(공백 뺌). 한 단계가 한 화소다."""
    image = real(name)
    pieces = SLICES[name][3] if pieces is None else pieces
    out = restore_corner_brackets(list(pieces), image, image.shape[1], image.shape[1])
    return "".join(char for char, _ in out if char != " ")


# ── 회색 골 ──
@pytest.mark.parametrize("profile, valley", [
    ([0.9, 0.3, 0.9], True),        # 진함–옅음–진함
    ([0.9, 0.75, 0.9], False),      # 꺼짐이 낮은 봉우리의 0.2보다 얕다
    ([0.15, 0.0, 0.15], False),     # 양쪽 봉우리가 줄에서 가장 진한 값의 0.2보다 옅다
    ([0.9, 0.9, 0.3], False),       # 한쪽으로 옅어질 뿐이다(「의 번진 가장자리)
    ([0.0, 0.8, 0.2, 0.7, 0.0], True),
])
def test_valley_rows_find_a_dip_between_two_dark_sides(profile, valley):
    assert bool(cb._valley_rows(np.array([profile], np.float32))[0]) is valley


# ── 1. 목록 밖 글자로 읽은 겹낫표 ──
def test_hollow_closing_double_read_as_s_after_hangul_becomes_double():
    """GDI 비트맵 『2027 환경통계연감』(2025): 모델이 속 빈 』를 's'로 읽었다. 's'는 닮은 글자 목록에 없어 모양을 보지 않았다."""
    assert read("s_after_hangul") == "연감』(20"


def test_double_read_as_another_mark_after_a_closing_paren_becomes_double():
    """『기후위기 종합계획(2022~2026)』: 』를 '»'로 읽었다. 괄호 안쪽 이웃이 ')'인 』는 보고서 이름에 흔하다."""
    assert read("raquo_after_paren") == "~2026)』1부"


def test_opening_double_read_as_seven_before_digits_becomes_double():
    """『2022 환경백서』: 『를 '7'로 읽어 '72022'가 됐다. 『의 안쪽 이웃은 숫자일 수 있다."""
    assert read("seven_before_digits") == "-『2022환"


def test_ctc_position_in_the_middle_of_the_bracket_still_owns_it():
    """PDF 150%: 'a'의 CTC 위치가 』 한가운데(왼쪽 끝에서 7화소)라 뒤 '('의 왼쪽 끝과 거리가 같다. '('는 제 조각이 더 가깝다."""
    assert read("a_mid_bracket") == "서』(20"


# ── 1. 지킬 것: 모델이 맞게 읽은 글자는 그대로 ──
def test_paren_read_for_a_bracket_and_paren_keeps_the_paren():
    """모델이 '』('를 '(' 하나로 읽었다. '('의 CTC 위치는 』 오른쪽 끝 바로 뒤라 가장 가까운 덩어리가 』지만, 그 뒤 2화소에서
    '('가 시작한다. '('를 』로 바꾸면 '『협의절차』2025)'가 된다. 건너뛴 』는 기존 규칙이 넣는다."""
    assert read("paren_after_bracket") == "차』(202"


def test_digit_read_for_a_bracket_and_digit_keeps_the_digit():
    """'『2019'를 '2019'로 읽었다. '2'를 『로 바꾸면 '『019'가 된다."""
    assert read("digit_after_bracket") == "은『2019"


def test_bracket_already_read_as_square_bracket_is_not_taken_twice():
    """굵은 제목체: 모델이 』를 ']', '('를 '('로 읽었다. ']'는 낫표 규칙이 』로 바꾸고, '('가 같은 덩어리를 또 잡으면 '』』'가 된다."""
    assert read("square_and_paren") == "준』(20"


def test_paren_touching_a_skipped_bracket_is_left_alone():
    """한글 창: '』('를 '('로 읽었고 두 덩어리가 1열 틈으로 붙어 있다. '('를 』로 바꾸면 '('를 잃으므로 그대로 둔다(』는 놓친다)."""
    assert read("paren_hugging_bracket") == "준(202"


def test_latin_a_of_a_unit_stays_even_if_it_looks_like_a_double():
    """'3.5ha 이하'의 a는 둥근 몸통 속이 가는 틈이라 』 모양이다. 』의 안쪽 이웃(앞 조각 'h')이 영문자라 바꾸지 않는다."""
    assert read("unit_ha") == ".5ha이"


def test_digit_in_a_number_stays():
    """논문 표 150%의 '1.8': 흐린 작은 '8'이 』 모양으로 잡힌다. 앞뒤에 한글이 없는 조각은 보지 않는다."""
    assert read("digit_eight") == "1.8"


# ── 2. 회색 골(틈이 메워진 『 』) ──
def test_filled_closing_double_with_a_gray_valley_becomes_double():
    """도형 PDF 바탕 9pt 200%: 』의 틈이 글자 픽셀로는 메워졌지만 회색으로는 진한 테두리 사이가 꺼진다. 모델은 ']'로 읽었다."""
    assert read("valley_close_batang") == "서』"


def test_embedded_font_pdf_doubles_with_gray_valleys_become_double():
    """글꼴을 넣은 PDF 맑은 고딕 11pt 150%: 틈이 메워져 굵기·옅기로는 「 」와 갈리지 않았다(기존 회색 판정은 본문 번짐 조건에 걸림)."""
    assert read("valley_open_malgun") == "2.『기후"
    assert read("valley_close_malgun") == "고서』공"


def test_filled_double_of_height_8_with_a_gray_valley_becomes_double():
    """글꼴을 넣은 PDF 함초롬돋움 100%: 높이 8의 』도 진한 두 줄 사이가 꺼져 보였다(실제 문서·스캔의 「는 높이 8에서도 골이 없었다)."""
    assert read("valley_h8") == "례집』을"


def test_double_of_height_7_is_not_measured():
    """도형 PDF 75%: 높이 7의 『는 회색 골로도 보지 않는다(괄호 자료 두 벌에서 4개를 더 찾을 뿐이고 합성 흐림에서 거짓이 늘었다)."""
    assert read("valley_h7") == "은「대기"


def test_frame_that_is_not_an_open_corner_with_a_valley_becomes_double():
    """글꼴을 넣은 PDF 125%: 』가 홑낫표 모양 조건(꺾임 맞은편 비어 있음)에 못 들어 ']'로 남았다. ┌ 테두리이고 회색 골이 있으면 겹낫표다."""
    assert read("valley_frame_not_corner") == "길잡이』"


def test_double_with_a_valley_in_only_a_third_of_its_columns_stays_single():
    """휴먼신명조 PDF 125%: 『의 가로획 단면 3열 중 1열에만 골이 있다. 절반 미만은 겹으로 보지 않는다(놓치는 쪽으로 둔다)."""
    assert read("partial_valley_open") == "PartI.「기후위기"


# ── 2. 지킬 것: 실제 문서의 홑낫표 ──
def test_sharp_nakpyo_in_a_real_document_stays_single():
    """사용자 문서 PDF 150%: 높이 13의 「 」. 실제 문서·화면 자료의 홑낫표는 회색 단면에 골이 있는 줄이 하나도 없었다."""
    assert read("real_open_sharp") == "「기후에"
    assert read("real_close_sharp") == "규정」별"


def test_scanned_and_jpeg_nakpyo_stay_single():
    """새 공개 문서의 스캔 흉내(흐림·잡음, 본문 세로획 퍼짐 0.97)와 JPEG 30: 번진 「 」도 골이 없다."""
    assert read("real_scan_blur") == "「기상법」"
    assert read("real_jpeg") == "「기상법」"


# ── 1·2 함께: 이미 [ ]로 읽힌 괄호 ──
def test_bracket_taken_by_a_square_bracket_piece_is_not_read_twice():
    """모델 판독은 만든 것이다: 실제 GDI 줄(s_after_hangul)에서 』 바로 뒤에 ']' 조각을 하나 더 둔다. 낫표 규칙이 ']'를 그 』로
    바꾸므로 's'가 같은 덩어리를 또 잡으면 '』』'가 된다(굵은 제목체에서 ')'를 ']'로 읽으면 생기는 일)."""
    pieces = [("연", 12.513274336283189), ("감", 28.86725663716814), ("s", 40.54867256637169), ("]", 46.5),
              ("(", 56.90265486725664), ("2", 63.91150442477877), ("0", 70.9203539823009)]
    assert read("s_after_hangul", pieces) == "연감s』(20"
