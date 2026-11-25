"""진화 장면의 시간표와 번쩍임(진화 보스 설계 8절, 손질 다섯 설계 7.2절에서 서서히). Qt·시계를 쓰지 않는다.

앞 회전을 이겨 보스 회전에 들어설 때 대진 소개 앞에 8.5초(LENGTH틱) 나온다: 보통 모습의 대표 일러스트(0~1.5초) →
기운(1.5~3초: 빛기둥이 보스 대표색으로 넘어가고 일러스트가 점점 잦게 떨린다) → 그림자(3~4초: 같은 그림이 한 색 그림자로)
→ 변함(4~5초: 원래 그림자가 보스 그림자로 겹쳐 넘어가며 커진다) → 흰 번쩍 한 번(5.0~5.5초, 가장 밝을 때 진화 모습으로
바뀐다) → 진화 일러스트와 오프닝 효과 `burst`·`sparkle`(5.25초~) → 이름 띠(5.5초~) → 한마디(6.5초~). 화면 배치는
screens._evolve가, 흐름(건너뛰기·움직임 끄기)은 flow.Game이 맡는다.

움직임 끄기(Windows '애니메이션 효과' 끔)면 번쩍 없이 한마디까지 다 나온 한 틱(view_clock)을 STILL틱 동안 보여 준다.
번쩍은 한 번(밝아짐·어두워짐 두 변화)이라 어느 1초에도 큰 밝기 변화가 3번을 넘지 않는다(WCAG 2.3.1, 오프닝과 같은 잣대).
"""
LENGTH = 510                     # 장면 길이(틱, 8.5초)
STILL = 180                      # 움직임 끄기의 멈춘 화면(틱, 3초)
PARTS = (("normal", 0), ("aura", 90), ("shadow", 180), ("morph", 240), ("flash", 300), ("boss", 315), ("band", 330),
         ("line", 390))
FLASH_START, FLASH_TOP, FLASH_FALL, FLASH_END = 300, 312, 318, 330     # 밝아짐 → 가장 밝음(유지) → 어두워짐 → 끝
FLASH_PEAK = 240                 # 흰 덮개의 가장 진한 알파(화면을 거의 다 덮어 일러스트가 바뀌는 순간을 가린다)


def part(clock: int) -> str:
    """그 틱의 차례: normal(보통 모습)·aura(기운)·shadow(그림자)·morph(변함)·flash(번쩍이 밝아지는 동안, 아직 보스
    그림자)·boss·band·line."""
    return [name for name, start in PARTS if start <= max(clock, 0)][-1]


def part_start(name: str) -> int:
    return dict(PARTS)[name]


def flash(clock: int) -> int:
    """흰 덮개의 알파(0~255): FLASH_START부터 FLASH_TOP까지 밝아지고, FLASH_FALL까지 머물고, FLASH_END까지 어두워진다."""
    if FLASH_START <= clock < FLASH_TOP:
        return round(FLASH_PEAK * (clock - FLASH_START + 1) / (FLASH_TOP - FLASH_START))
    if FLASH_TOP <= clock < FLASH_FALL:
        return FLASH_PEAK
    if FLASH_FALL <= clock < FLASH_END:
        return round(FLASH_PEAK * (FLASH_END - clock) / (FLASH_END - FLASH_FALL + 1))
    return 0


def view_clock(clock: int, motion: bool) -> int:
    """화면이 그릴 틱: 움직임을 끄면 언제나 장면 마지막 틱(진화 모습·이름 띠·한마디가 다 나온 멈춘 화면)."""
    return clock if motion else LENGTH - 1


def shaded(edition, ident: str) -> tuple:
    """그림자·변함 단계가 그림자로 그리는 일러스트 둘(render가 그림자 단계 전에 한 틱에 하나씩 만든다)."""
    return f"art:{edition.boss_bases[ident]}", f"art:{ident}"


def pictures(edition, ident: str) -> tuple:
    """장면이 쓰는 그림 이름(render가 장면 첫 틱들에 한 장씩 미리 읽는다). 가장 큰 진화 일러스트가 먼저다."""
    return f"art:{ident}", "burst", "sparkle", f"art:{edition.boss_bases[ident]}"
