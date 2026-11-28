"""대전 화면의 상태 표시(A안 '층진 금속 틀', 2026-11-13 사용자 결정). Qt를 쓰지 않는다.

'무엇을 어디에 어떤 색으로'만 낸다: 칠할 상자(Box), 얼굴 칸(Portrait), 글자(Text), 몸 그림(Figure, 메뉴 화면).
앱 창(render.py)과 브라우저 확인판이 같은 목록을 칠한다. 좌표는 224×126 도트이고 왼쪽 사람 자리를 정한 뒤 오른쪽은
거울로 놓는다. 한 층(Layout)은 상자 → 몸 그림 → 얼굴 칸 → 글자 순서로 칠한다.

- 얼굴 칸·체력 줄·시간·기력은 바깥 어두운 줄 + 밝은(위·왼쪽)·어두운(아래·오른쪽) 테두리의 틀에 넣는다.
- 체력 줄: 위 밝은 줄·가운데·아래 그림자 세 층, 10% 눈금, 깎인 자리는 붉게 남았다가 줄어든다(표시 전용).
- 기력: 두 칸(절반 = 강화판, 가득 = 필살기). 가득이면 '필살기 준비!'.
- 이름판(부처 약칭)과 팀 얼굴 칸(2026-11-20 사용자 'KOF처럼 팀원 얼굴로' A안): 3대3이면 팀 순서대로 얼굴 셋(보스 쪽 하나).
  지금 싸우는 사람은 금테, 진 사람은 Portrait.out(흑백 + 빨간 X는 render·체험판이 그린다). 1대1은 그리지 않는다.
- 시작 글·결과 그림(손질 1묶음, 2026-11-17 사용자 C안): 등장하는 동안 READY, 겨루기 첫 1초 FIGHT!, 겨루기를 끝내는 판이면
  큰 글자(VICTORY·DEFEAT·DRAW) + 0.5초 뒤 쾅 찍히는 결재 도장 + 재치 글, 겨루기가 이어지는 판이면 K.O.만. 그림은
  'banner:<이름>'(tools/dev_ministry_fighter_banners.py가 구운 data/banners/<이름>.png)이고 보간 없이 키운다(crisp).
- 초필살기(2026-11-18 컷인 설계 A안): 멈춤 동안 대표색 띠·일러스트 얼굴(`art:<캐릭터>`, 부드럽게)·기술 이름(컷인),
  마지막 타격이 맞은 자리에 터짐·고리 그림과 가로 흔들림(stage_camera). 움직임 끄기면 띠가 제자리이고 흔들리지 않는다.
- 받아넘기기(2026-11-19 표시 설계): 받는 창 동안 몸 둘레 금빛(counter_glow, render·체험판이 그린다), 받으면 받은 쪽 머리
  위에 금색 '회수!'가 1초 뜬다(컷인·결과 때는 숨긴다).
"""
from dataclasses import dataclass
import math
from typing import NamedTuple

from ministry_fighter import prelude as prelude_rules
from ministry_fighter.view_math import GROUND_Y, STAGE_W, SUB, VIEW_H, VIEW_W, camera_x, text_width

INK, WHITE, GOLD = "#1b1b2a", "#ffffff", "#ffd84a"
FRAME_LIGHT, FRAME_DARK = "#e7ebf3", "#69708a"
PLATE, PLATE_LIGHT = "#2d3a66", "#5d6fa8"
FACE_BG, FACE_BG_TOP = "#3b4466", "#4d5a86"
BAR_LOST, BAR_LIGHT, BAR_FILL, BAR_DARK = "#2b3050", "#fff3a8", "#f6c531", "#c98a12"
TRAIL_LIGHT, TRAIL, TRAIL_DARK = "#ff9a8a", "#e2483d", "#a3282a"
GAUGE_BG, GAUGE, GAUGE_HALF, GAUGE_FULL = "#20253d", "#3aa0e8", "#5ad17a", "#ffd84a"   # 기력: 절반 아래·칸 가득·필살기
GAUGE_SHINE, GAUGE_SHINE_FULL = "#cfeaff", "#ffffff"
TEXT_WIN, TEXT_LOSE, TEXT_DRAW, TEXT_TIME = "승인되었습니다", "반려당하셨습니다", "재검토 바랍니다", "기한 만료"
TEXT_AGAIN, TEXT_READY, TEXT_METER = "Z: 다시 겨루기", "필살기 준비!", "기력"
TEXT_AGAIN_KEYS = "{main_light}: 다시 겨루기"     # 조작키 바꾸기(2026-11-27): screens.scene_options가 지금 키로 채워 again에 넘긴다
TEXT_ENDLESS = "∞"                               # 연습 방의 시계(시간이 없다)
TEXT_SUPER = "초필살기"                           # 초필살기 컷인 띠의 작은 금색 글
TEXT_CAUGHT = "회수!"                            # 받아넘기기로 받은 순간 받은 쪽 머리 위(사용자 2026-11-19 '반려 아니라 회수')

BAR_X, BAR_Y, BAR_W, BAR_H = 30, 5, 73, 7        # 가운데 시간 판(103~120)이 틀만 덮고 줄은 덮지 않게 73칸
CELL_X, CELL_W, CELL_H = 20, 23, 4
CELL_Y = VIEW_H - 8
TRAIL_DELAY, TRAIL_SPEED = 30, 1            # 붉은 꼬리: 맞은 뒤 이만큼(틱) 그대로 있다가 틱마다 최대 체력의 1%씩 준다
TEAM_X, TEAM_Y, TEAM_SIZE, TEAM_GAP = 66, 14, 11, 1   # 팀 얼굴 칸(테 1 + 얼굴 9×9): 이름판 오른쪽, 시계 틀(103~) 앞

# 시작 글·결과 그림(손질 1묶음). 크기는 구운 그림의 (폭, 높이) 그대로다(시험이 그림 파일과 대조한다)
BANNER = "banner:"
BANNER_SIZES = {
    "ready": (84, 26), "fight": (96, 26), "ko": (64, 26),
    "victory": (116, 26), "defeat": (100, 26), "draw": (68, 26),
    "victory_small": (58, 13), "defeat_small": (50, 13), "draw_small": (34, 13),
    "stamp_approve": (92, 59), "stamp_reject": (92, 59), "stamp_hold": (91, 57),                 # 2026-11-18 크게·기울여
    "stamp_approve_small": (56, 36), "stamp_reject_small": (56, 36), "stamp_hold_small": (56, 35),   # 결과 판 모서리
    "super_burst": (128, 128), "super_ring": (256, 256),     # 초필살기 마무리(그림 화소, 상자 크기로 키워 그린다)
}
READY_FROM = 20                 # 등장 틱이 이 값 이상이면 READY(등장 첫 동작을 먼저 보인다)
FIGHT_TICKS = 60                # 겨루기 첫 1초 FIGHT!(그동안에도 입력은 받는다)
STAMP_DELAY, STAMP_LAND, STAMP_GROW = 30, 8, 1.12  # 도장: 끝난 뒤 0.5초에 1.12배로 나타나 8틱 동안 제 크기로 내려앉는다
                                                  # (큰 도장이 내려앉는 동안에도 결과 줄 y 24~92 안에 들게)
RESULT_DIM, RESULT_BAND = 70, 140                 # 결과 때 장면 가라앉힘·글 뒤 띠의 불투명도(색 INK)
BANNER_Y = 33                   # 큰 글자 위 끝(가운데 46)
STAMP_OVERLAP, STAMP_DY = 10, 12   # 도장 왼쪽 끝이 큰 글자 오른쪽 끝에 이만큼 걸치고, 가운데는 큰 글자 가운데에서 아래로
RESULT_SHIFT = -30             # 끝내는 판: 큰 글자·재치 글을 왼쪽으로 옮겨 오른쪽에 큰 도장 자리를 낸다(2026-11-18 '크게, 기울여')
CAUGHT_TICKS, CAUGHT_FADE = 60, 12      # '회수!': 1초 보이고 마지막 12틱 동안 옅어진다
CAUGHT_RISE_TICKS, CAUGHT_RISE = 6, 3   # 처음 6틱 동안 3도트 떠오른다(움직임 끄기면 가만히)
CAUGHT_Y, CAUGHT_PX = 62, 9             # 글 위 끝 = GROUND_Y − 62(머리 위), 글자 높이 9도트
CAUGHT_MARGIN = 16                      # 글 가운데 x는 화면 양쪽 끝에서 이만큼 안(벽 앞에서 받아도 잘리지 않게)
TEXT_HIT = "HIT"                        # 콤보 수 뒤의 글: '3 HIT'(콤보 설계 6.1절, 2026-11-20)
COMBO_TICKS, COMBO_FADE = 60, 12        # 마지막으로 맞힌 뒤 1초 보이고 마지막 12틱 동안 옅어진다(움직임 끄기면 그대로 있다 사라진다)
COMBO_X, COMBO_Y, COMBO_PX = 4, 30, 8   # 공격자 쪽 화면 끝에서 4도트, 이름판·팀 얼굴 칸 아래. 글자 높이 8도트
COMBO_BUMP_TICKS, COMBO_BUMP = 6, 2     # 수가 오른 뒤 6틱 동안 2도트 위에(움직임 끄기면 늘 제자리). 크기는 안 바꾼다:
                                        # 게임 글꼴은 16화소 배수에서만 또렷해 크기를 바꾸면 화면 배율마다 달라진다
GLOW = "#ffec96"                      # 받는 창 동안 몸 둘레 1도트 빛(옅은 금빛, 시안 A)
GLOW_ON, GLOW_OFF = 4, 2                # 창 첫 틱부터 4틱 켜고 2틱 끈다(움직임 끄기면 늘 켠다)


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int
    color: str
    alpha: int = 255                             # 아래를 가라앉히는 반투명 상자(메뉴 화면)


@dataclass(frozen=True)
class Portrait:
    """얼굴 칸: 그 캐릭터의 서 있는 첫 장에서 머리 부분을 이 자리에 맞춰 넣는다. shade면 그 한 색의 그림자로."""
    x: int
    y: int
    w: int
    h: int
    character_id: str
    facing: int
    shade: str | None = None
    out: bool = False                            # 팀 얼굴 칸의 진 사람: 흑백으로 가라앉히고 빨간 X(render·체험판)


@dataclass(frozen=True)
class Figure:
    """몸 그림 한 장: (x, y)는 발 자리(도트), anim·frame은 그림 시트의 동작과 장 번호.

    battle이면 대전 새 그림(sheet_hd)으로 그린다(기술표 시범: 메뉴 시트에는 기술 동작이 없다). glow면 받아넘기기 빛을
    몸 밑에 깔고, clip(도트 x, y, w, h)이 있으면 그 밖에는 칠하지 않는다(기술표 C안, 2026-11-20)."""
    x: int
    y: int
    character_id: str
    anim: str
    frame: int
    facing: int
    glow: bool = False
    clip: tuple | None = None
    battle: bool = False


@dataclass(frozen=True)
class EffectCell:
    """효과 시트의 한 장(기술표 시범의 탄): (x, y)는 효과 기준점 자리(도트). clip 밖은 칠하지 않는다."""
    x: int
    y: int
    effect: str
    frame: int
    facing: int = 1
    clip: tuple | None = None


@dataclass(frozen=True)
class Art:
    """캐릭터 일러스트 한 장(선택 화면 오른쪽 판): (x, y, w, h)는 도트 상자다. 그림은 비율을 지켜 상자에 맞추고 아래
    가운데에 붙여 화면 배율로 부드럽게 줄여 그린다(도트를 키우지 않는다). clip(도트 x, y, w, h)이 있으면 그 밖에는
    칠하지 않는다(상자가 판보다 커도 왼쪽 선택판을 덮지 않는다)."""
    x: int
    y: int
    w: int
    h: int
    character_id: str
    clip: tuple | None = None


@dataclass(frozen=True)
class Text:
    """도트 좌표의 글자. px는 글자 높이(도트)이고 창이 배율을 곱해 그린다. outline은 글자 둘레 색."""
    x: int
    y: int
    text: str
    px: int
    align: str = "left"                          # left·center·right
    color: str = INK
    bold: bool = True
    outline: str | None = None
    alpha: int = 255                             # 투명도(엔딩 글 띠가 떠오르고 옅어진다)
    lead: str = ""                               # 앞에 한 칸 띄워 붙는 다른 색 글(엔딩 대사의 말한 사람, 크레딧 역할)
    lead_color: str | None = None                # lead의 색(없으면 color). 맞춤(align)은 lead까지 한 줄 전체로 한다


@dataclass(frozen=True)
class Picture:
    """그림 한 장(오프닝 설계 8절): (x, y, w, h)는 도트 상자이고 소수도 된다(도트보다 잘게 움직인다). 그림을 이 상자에
    늘려 화면 배율로 부드럽게 그린다. name은 오프닝 그림 이름이거나 'art:<캐릭터>'(대표 일러스트).

    alpha는 투명도, angle은 상자 가운데를 축으로 시계 방향 도, source(화소 x, y, w, h)는 원본에서 자를 상자,
    flip은 좌우 뒤집기, clip(도트 x, y, w, h)은 그 밖에는 칠하지 않는 상자다."""
    x: float
    y: float
    w: float
    h: float
    name: str
    alpha: int = 255
    angle: float = 0.0
    source: tuple | None = None
    flip: bool = False
    clip: tuple | None = None
    crisp: bool = False                          # 참이면 보간 없이 키운다(도트 그림: 시작·결과 글)
    shade: str | None = None                     # 있으면 칠한 자리만 그 한 색의 그림자로(진화 장면, 손질 다섯 7.2)


@dataclass(frozen=True)
class Layout:
    boxes: tuple
    portraits: tuple
    texts: tuple
    figures: tuple = ()
    arts: tuple = ()
    pictures: tuple = ()                         # Picture들. 일러스트 다음, 몸 그림 앞에 칠한다
    effects: tuple = ()                          # EffectCell들. 몸 그림 다음에 칠한다(기술표 시범의 탄)


@dataclass
class _Trail:
    shown: int                                   # 지금 보이는 꼬리 끝(체력 단위)
    health: int                                  # 지난번 체력
    hit: int                                     # 마지막으로 깎인 틱
    tick: int                                    # 지난번 틱


def _dots(value: int, maximum: int, width: int) -> int:
    return (width * max(0, value) + maximum // 2) // maximum


class Hud:
    """판마다 붉은 꼬리 상태를 기억한다. 새 판(다른 Match)이 오면 잊는다."""

    def __init__(self):
        self._match = None
        self._trails: list = [None, None]

    def layout(self, match, *, marks: tuple | None = None, again: bool = True, final: bool = True,
               outcome: str | None = None, motion: bool = True) -> Layout:
        """marks는 3대3의 (왼쪽, 오른쪽) 자리마다 (캐릭터, 'now'·'wait'·'out')(team.lineup, 팀 얼굴 칸).
        again이 거짓이면 'Z: 다시 겨루기'를 내지 않는다. final은 이 판이 끝나면 겨루기가 끝나는가(1대1은 늘 참: 결과 그림, 거짓이면 K.O.만), outcome은 겨루기 결과
        ("left"·"right"·"draw", 1대1은 None: 판 결과를 쓴다. 끝내는 판이 무승부여도 겨루기 결과를 보인다), motion이
        거짓이면(Windows '애니메이션 효과' 끔) 도장이 움직이지 않는다."""
        if match is not self._match:
            self._match, self._trails = match, [None, None]
        under, over = _result_boxes(match, final)
        boxes, portraits, texts = list(under), [], []
        for side, fighter in enumerate(match.fighters):
            trail = self._trail(side, fighter.health, fighter.stats.health, match.tick)
            lineup = marks[side] if marks is not None else ()       # 1대1은 팀 칸 없음
            self._side(side, fighter, trail, lineup, boxes, portraits, texts)
        self._clock(match, boxes, texts)
        boxes += over
        texts += _caught_texts(match, motion)
        texts += _combo_texts(match, motion)
        texts += _result_texts(match, again, final, outcome)
        pictures = _start_pictures(match) + _result_pictures(match, final, motion, outcome)
        pictures += _finish_pictures(match, motion)
        _cutin(match, motion, boxes, pictures, texts)
        shown, words = prelude_layers(match, motion)
        boxes += shown
        texts += words
        return Layout(tuple(boxes), tuple(portraits), tuple(texts), pictures=tuple(pictures))

    def _trail(self, side: int, health: int, maximum: int, tick: int) -> int:
        trail = self._trails[side]
        if trail is None or health > trail.health or tick < trail.tick:
            trail = _Trail(health, health, tick, tick)
        elif health < trail.health:
            trail.hit, trail.health = tick, health
        elif tick - trail.hit > TRAIL_DELAY:
            start = max(trail.tick, trail.hit + TRAIL_DELAY)
            speed = max(1, maximum * TRAIL_SPEED // 100)          # 줄 길이에 대해 같은 빠르기
            trail.shown = max(health, trail.shown - (tick - start) * speed)
        trail.tick = tick
        self._trails[side] = trail
        return trail.shown

    # ── 한쪽 사람: 왼쪽 자리로 정하고 오른쪽은 거울 ──
    def _side(self, side: int, fighter, trail: int, lineup: tuple, boxes: list, portraits: list, texts: list) -> None:
        right = side == 1

        def put(x, y, w, h, color):
            boxes.append(Box(VIEW_W - x - w if right else x, y, w, h, color))

        def frame(x, y, w, h):                   # 바깥 어두운 줄 + 테두리. 빛은 양쪽 모두 왼쪽 위에서 온다(뒤집지 않는다)
            boxes.extend(_frame(VIEW_W - x - w if right else x, y, w, h))

        def center(x):
            return VIEW_W - x if right else x

        # 얼굴 칸
        frame(1, 1, 27, 27)
        put(4, 4, 21, 21, FACE_BG)
        put(4, 4, 21, 9, FACE_BG_TOP)
        shown = fighter.shown                    # 겨루기 앞 연출의 원래 모습이면 그 캐릭터(무대 변신, 손질 다섯 7.1)
        portraits.append(Portrait(VIEW_W - 4 - 21 if right else 4, 4, 21, 21, shown.id, -1 if right else 1))
        # 체력 줄
        maximum = fighter.stats.health
        filled = _dots(fighter.health, maximum, BAR_W)
        tail = _dots(trail, maximum, BAR_W)
        frame(BAR_X - 3, BAR_Y - 3, BAR_W + 6, BAR_H + 6)
        put(BAR_X, BAR_Y, BAR_W, BAR_H, BAR_LOST)
        if tail > filled:
            put(BAR_X + filled, BAR_Y, tail - filled, BAR_H, TRAIL)
            put(BAR_X + filled, BAR_Y, tail - filled, 1, TRAIL_LIGHT)
            put(BAR_X + filled, BAR_Y + BAR_H - 1, tail - filled, 1, TRAIL_DARK)
        if filled:
            put(BAR_X, BAR_Y, filled, BAR_H, BAR_FILL)
            put(BAR_X, BAR_Y, filled, 1, BAR_LIGHT)
            put(BAR_X, BAR_Y + BAR_H - 1, filled, 1, BAR_DARK)
        for tick in range(1, 10):                # 10% 눈금(찬 자리에만)
            x = BAR_X + BAR_W * tick // 10
            if x < BAR_X + filled:
                put(x, BAR_Y + 1, 1, BAR_H - 2, BAR_DARK)
        # 이름판과 팀 표
        put(28, 15, 36, 9, INK)
        put(29, 16, 34, 7, PLATE)
        put(29, 16, 34, 1, PLATE_LIGHT)
        # 이름판(34도트)에 `재경부 · 진화`가 들지 않아 진화 보스는 약칭을 금색으로 쓴다(보통 모습과 갈린다)
        texts.append(Text(center(46), 16, shown.short_name, 6, "center", GOLD if shown.tag else WHITE, outline=INK))
        for slot, (ident, state) in enumerate(lineup):         # 3:1 보스 쪽은 한 칸(진화 보스 설계 5절)
            x = TEAM_X + slot * (TEAM_SIZE + TEAM_GAP)
            put(x, TEAM_Y, TEAM_SIZE, TEAM_SIZE, GOLD if state == "now" else INK)
            put(x + 1, TEAM_Y + 1, TEAM_SIZE - 2, TEAM_SIZE - 2, FACE_BG)
            face_x = VIEW_W - x - TEAM_SIZE + 1 if right else x + 1
            face = fighter.look.id if state == "now" and fighter.look is not None else ident   # 무대 변신 앞 원래 모습
            portraits.append(Portrait(face_x, TEAM_Y + 1, TEAM_SIZE - 2, TEAM_SIZE - 2, face, -1 if right else 1,
                                      out=state == "out"))
        # 기력: 이름표 + 두 칸
        frame(3, VIEW_H - 11, 68, 10)
        put(5, VIEW_H - 9, 14, 6, PLATE)
        texts.append(Text(center(12), VIEW_H - 9, TEXT_METER, 5, "center", WHITE, outline=INK))
        for cell in range(2):
            x = CELL_X + cell * (CELL_W + 1)
            put(x, CELL_Y, CELL_W, CELL_H, GAUGE_BG)
            amount = max(0, min(50, fighter.meter - cell * 50))
            length = CELL_W * amount // 50
            if length:
                color = GAUGE_FULL if fighter.meter >= 100 else GAUGE_HALF if amount == 50 else GAUGE
                put(x, CELL_Y, length, CELL_H, color)
                put(x, CELL_Y, length, 1, GAUGE_SHINE_FULL if amount == 50 else GAUGE_SHINE)
        if fighter.meter >= 100:
            texts.append(Text(center(37), VIEW_H - 19, TEXT_READY, 6, "center", GOLD, outline=INK))

    @staticmethod
    def _clock(match, boxes: list, texts: list) -> None:
        middle = VIEW_W // 2
        boxes += _frame(middle - 9, 1, 18, 17)
        boxes.append(Box(middle - 6, 4, 12, 11, PLATE))
        seconds = match.seconds_left()
        texts.append(Text(middle, 3, TEXT_ENDLESS if seconds is None else str(seconds), 11, "center", GOLD, outline=INK))


def _frame(x: int, y: int, w: int, h: int) -> list:
    """틀: 바깥 어두운 줄, 위·왼쪽 밝은 테두리, 아래·오른쪽 어두운 테두리(안쪽 한 칸은 바깥 줄 색)."""
    return [Box(x, y, w, h, INK), Box(x + 1, y + 1, w - 2, 1, FRAME_LIGHT), Box(x + 1, y + 1, 1, h - 2, FRAME_LIGHT),
            Box(x + 1, y + h - 2, w - 2, 1, FRAME_DARK), Box(x + w - 2, y + 1, 1, h - 2, FRAME_DARK)]


def frame_boxes(x: int, y: int, w: int, h: int) -> list:
    """상태 표시와 같은 틀(메뉴 화면의 판이 쓴다)."""
    return _frame(x, y, w, h)


_RESULT_NAMES = {"left": ("victory", "stamp_approve", TEXT_WIN), "right": ("defeat", "stamp_reject", TEXT_LOSE),
                 "draw": ("draw", "stamp_hold", TEXT_DRAW)}


def _banner(name: str, cx: float, top: float, scale: float = 1.0) -> Picture:
    """구운 그림 한 장: 가운데 x·제 크기일 때의 위 끝 y(도트), scale배(가운데를 지킨다). 제 크기 자리는 정수 도트로
    내린다(0.5도트에 걸리면 보간 없이 키워도 화소가 고르지 않다). 키운 그림은 그 정수 자리의 가운데를 지킨다."""
    width, height = BANNER_SIZES[name]
    left, top = math.floor(cx - width / 2), math.floor(top)
    w, h = width * scale, height * scale
    return Picture(left - (w - width) / 2, top - (h - height) / 2, w, h, BANNER + name, crisp=True)


def _start_pictures(match) -> list:
    """등장이 있던 판: 등장하는 동안(등장 차례가 시작된 뒤 READY_FROM틱부터, 앞 연출 틱은 세지 않는다) READY, 겨루기 첫
    FIGHT_TICKS틱 FIGHT!."""
    if match.phase == "intro" and match.tick - getattr(match, "prelude_end", 0) >= READY_FROM:
        return [_banner("ready", VIEW_W / 2, BANNER_Y)]
    if (match.phase == "fight" and match.has_intro and match.clock < FIGHT_TICKS and _cutin_age(match) is None
            and _caught_age(match) is None):     # 첫 1초의 초필살기 컷인·'회수!'와 겹치지 않게(검토 2026-11-18·2026-11-19)
        return [_banner("fight", VIEW_W / 2, BANNER_Y)]
    return []


# ── 초필살기 컷인·마무리(2026-11-18 컷인 설계 A안) ──
CUTIN_Y, CUTIN_H, CUTIN_SLANT = 33, 46, 16      # 띠: 위 끝·높이(도트), 앞쪽 끝이 비스듬한 폭
CUTIN_IN, CUTIN_OUT, CUTIN_TEXT_LAG = 7, 9, 2    # 미끄러져 들어오는 틱, 마지막에 빠지는 틱, 글자가 늦게 따라오는 틱
CUTIN_FACE = 0.8                                 # 띠 높이에 대한 일러스트 얼굴 변의 몫
CUTIN_ART_X, CUTIN_TEXT_X = 46, 96               # 쓰는 쪽 끝에서 얼굴 가운데·글자 시작까지(도트)
CUTIN_LINES, CUTIN_LINE_ALPHA, CUTIN_LINE_SPEED = 10, 60, 14   # 흐르는 속도선 수·불투명도·틱당 도트
CUTIN_TOP, CUTIN_BOTTOM = 0.15, 0.45             # 띠 윗줄은 대표색을 이만큼 희게, 아랫줄은 이만큼 검게
FINISH_BURST, FINISH_RING = 14, 16               # 마무리 터짐·고리가 보이는 틱
SHAKE_TICKS, SHAKE_DOTS = 12, 3                  # 마무리 가로 흔들림(점점 줄어든다)


def _ease_out(p: float) -> float:
    p = min(max(p, 0.0), 1.0)
    return 1 - (1 - p) ** 3


def _ease_in(p: float) -> float:
    p = min(max(p, 0.0), 1.0)
    return p ** 3


def _mix(color: str, other: str, amount: float) -> str:
    """#rrggbb 두 색을 amount(0~1)만큼 섞는다."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def super_shake(match, motion: bool = True) -> int:
    """초필살기 마무리 흔들림(도트, 카메라 x에 더한다). 움직임 끄기면 0(설계 7절 꾸밈 움직임)."""
    if not motion or match.super_finish is None:
        return 0
    age = match.tick - match.super_finish[0]
    if not 0 <= age < SHAKE_TICKS:
        return 0
    size = round(SHAKE_DOTS * (1 - age / SHAKE_TICKS))
    return size if age % 2 == 0 else -size


def stage_camera(match, motion: bool = True) -> int:
    """그리는 카메라(화면 왼쪽 끝의 무대 x, 도트): 두 사람 가운데에 마무리 흔들림을 더하고 무대 밖은 보이지 않는다.
    앱(render)·브라우저 확인판이 같은 값을 쓴다."""
    a, b = match.fighters
    return max(0, min(camera_x(a.x, b.x) + super_shake(match, motion) + prelude_shake(match, motion), STAGE_W - VIEW_W))


# ── 겨루기 앞 연출(손질 다섯 설계 6·7절): 말풍선·번개(맞수), 기운·빛(무대 변신). 상자와 글만(대전 화면은 그림을 칠하지 않는다) ──
BUBBLE_TOP, BUBBLE_PX, BUBBLE_PAD = 36, 6, 3     # 말풍선 위 끝(이름 아래, 키 큰 캐릭터 머리 위), 글자 높이, 안쪽 여백(도트)
BUBBLE_H = 12                                    # 말풍선 높이(글 6도트 + 위아래 여백)
BUBBLE_EDGE = 2                                  # 화면 가장자리와 띄우는 도트
BUBBLE_LINE = 7                                  # 여러 줄 말풍선(보스 대사)의 줄 간격: 한 줄 더할 때마다 위로 자란다

# 맞수 가운데 번개(설계 6.4, 2026-11-25 영상 의견 "불꽃이 너무 약해"). 모양은 틱·번호를 섞은 정수로만 정한다(난수 없음).
BOLT_Y = GROUND_Y - 34                           # 번개 가운데 줄(얼굴~목: 새 그림 시트엔 얼굴점이 없어 모두 같은 높이)
BOLT_TOP = BUBBLE_TOP + BUBBLE_H + 4             # 번개·섬광·불티가 올라가는 끝(말풍선 꼬리 끝 아래)
BOLT_GAP = 10                                    # 몸 가운데에서 상대 쪽으로 띄운 번개 시작(도트)
BOLT_TICKS = 2                                   # 번개 모양이 새로 갈라지는 틱(약 24번/초)
BOLT_JAG = 6                                     # 첫 꺾임 폭(도트, 가운데 점 밀기에서 단계마다 0.6배)
BOLT_SHADOW, BOLT_GLOW = 80, 190                 # 먹 그림자·대표색 빛 테의 알파(밝은 건물·하늘 앞에서도 흰 심이 묻히지 않게)
BOLT_GHOST = 110                                 # 직전 박 모양의 옅은 잔상(흰 심만, 움직일 때)
BOLT_DARK = 7                                    # 한 박이 꺼질 몫(1/7, 깜빡임)
BRANCHES, BRANCH_LEN = 4, (5, 12)                # 잔가지 수, 길이 범위(도트)
BURST_TICKS, FLASH_R = 8, 13                     # 말풍선이 뜰 때 터지는 틱 수, 섬광 첫 반지름(도트)
EMBERS, EMBER_TICKS = 12, 14                     # 불티 수, 날아가는 틱
PRELUDE_SHAKE, PRELUDE_SHAKE_TICKS = 3, 8        # 말풍선이 뜰 때 가로 흔들림(도트)과 틱


def prelude_layers(match, motion: bool = True) -> tuple:
    """앞 연출 틱의 (상자 목록, 글 목록). 앞 연출이 아니면 둘 다 빈 목록."""
    show = getattr(match, "prelude", None)
    if show is None or match.phase != "prelude":
        return [], []
    boxes, texts = [], []
    if show.kind == "rival":
        _bolt(match, show, motion, boxes)                     # 번개가 먼저(말풍선 아래 층)
    elif show.kind == "evolve" and motion:
        _aura(match, show, boxes)
    _bubble(match, show, motion, boxes, texts)                # 보스 말풍선(talk·변신 뒤)에는 번개가 없다
    return boxes, texts


def _mix32(*values: int) -> int:
    """정수 섞기(번개 모양의 근원). 같은 입력은 언제나 같은 값이다."""
    mixed = 0x9E3779B9
    for value in values:
        mixed = ((mixed ^ (value & 0xFFFFFFFF)) * 0x85EBCA6B) & 0xFFFFFFFF
        mixed ^= mixed >> 13
        mixed = (mixed * 0xC2B2AE35) & 0xFFFFFFFF
        mixed ^= mixed >> 16
    return mixed


def _burst_age(tick: int, length: int) -> tuple | None:
    """말풍선이 뜬 틱(15·80)에서 length틱 안이면 (시작 틱, 지난 틱), 아니면 None."""
    for start in (prelude_rules.FIRST_FROM, prelude_rules.SECOND_FROM):
        if start <= tick < start + length:
            return start, tick - start
    return None


def bolt_dark(tick: int, motion: bool = True) -> bool:
    """이 틱에 번개가 한 박 꺼지는가(깜빡임). 자라는 동안·터지는 동안·말풍선이 걷힌 뒤·움직임 끄기는 꺼지지 않는다."""
    if not motion or not prelude_rules.FIRST_FROM <= tick < prelude_rules.BUBBLE_TO \
            or _burst_age(tick, BURST_TICKS) is not None:
        return False
    return _mix32(tick // BOLT_TICKS, 7) % BOLT_DARK == 0


def prelude_shake(match, motion: bool = True) -> int:
    """맞수 말풍선이 뜰 때 짧은 가로 흔들림(도트, 카메라 x에 더한다). 움직임 끄기·무대 변신이면 0."""
    show = getattr(match, "prelude", None)
    if not motion or show is None or show.kind != "rival" or match.phase != "prelude":
        return 0
    burst = _burst_age(match.prelude_tick, PRELUDE_SHAKE_TICKS)
    if burst is None:
        return 0
    age = burst[1]
    size = round(PRELUDE_SHAKE * (1 - age / PRELUDE_SHAKE_TICKS))
    return size if age % 2 == 0 else -size


def _zigzag(start: tuple, end: tuple, seed: int, spread: int) -> list:
    """두 끝점 사이를 '가운데 점 밀기'로 꺾은 점들(x 차례): 가운데 점을 ±spread 안에서 위아래로 밀고, 반쪽마다 폭을
    0.6배로 줄여 되풀이한다(큰 꺾임과 잔 꺾임이 섞인 번개). 가로 3도트 아래로는 나누지 않는다."""
    (xa, ya), (xb, yb) = sorted((start, end))
    points = {xa: ya, xb: yb}
    pending = [(xa, xb, spread)]
    while pending:
        a, b, width = pending.pop()
        if b - a < 3:
            continue
        middle = (a + b) // 2
        points[middle] = (points[a] + points[b]) // 2 + _mix32(seed, a, b) % (2 * width + 1) - width
        narrower = max(1, width * 6 // 10)
        pending += [(a, middle, narrower), (middle, b, narrower)]
    return sorted(points.items())


def _columns(points: list) -> list:
    """x 차례 점들을 이은 줄의 열마다 (x, 위, 아래): 이웃 열 사이를 세로로 채워 끊김이 없다."""
    columns = []
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        for x in range(xa, xb):
            here = ya + (yb - ya) * (x - xa) // (xb - xa)
            after = ya + (yb - ya) * (x + 1 - xa) // (xb - xa)
            columns.append((x, min(here, after), max(here, after)))
    x, y = points[-1]
    columns.append((x, y, y))
    return columns


def _put(boxes: list, x: int, y: int, w: int, h: int, color: str, alpha: int = 255) -> None:
    """번개 층 상자를 화면 안·말풍선 꼬리 아래·땅 위로 잘라 넣는다(다 잘리면 넣지 않는다)."""
    left, top = max(0, x), max(BOLT_TOP, y)
    right, bottom = min(VIEW_W, x + w), min(GROUND_Y, y + h)
    if right > left and bottom > top:
        boxes.append(Box(left, top, right - left, bottom - top, color, alpha))


def _bolt(match, show, motion: bool, boxes: list) -> None:
    """맞수 가운데 번개(설계 6.4): 두 사람 앞에서 가운데로 가로 번개(흰 심 + 그 반 사람 대표색 빛 테 + 먹 그림자)와 잔가지.
    움직이면 2틱마다 새로 갈라지고 0~15틱에 양 끝에서 자라 만나며 가끔 한 박 꺼진다. 말풍선이 뜰 때(15·80틱) 굵어지고
    가운데에 흰 섬광·금 고리·불티가 터진다(흔들림은 prelude_shake). 말하는 사람 반이 조금 굵다. 움직임 끄기면 한 줄기 고정."""
    tick = match.prelude_tick
    if tick >= prelude_rules.BUBBLE_TO:
        return
    camera = stage_camera(match, motion)
    left, right = sorted(match.fighters, key=lambda fighter: fighter.x)
    left_x, right_x = left.x // SUB - camera, right.x // SUB - camera
    x0, x1 = left_x + BOLT_GAP, right_x - BOLT_GAP
    middle = (left_x + right_x) // 2
    seed = tick // BOLT_TICKS if motion else 0
    burst = _burst_age(tick, BURST_TICKS) if motion else None
    met = not motion or tick >= prelude_rules.FIRST_FROM
    reach = max(0, middle - x0) if met else max(0, middle - x0) * tick // prelude_rules.FIRST_FROM
    spoken = prelude_rules.speech(show, tick, motion) if motion else None
    speaker = match.fighters[spoken[0]] if spoken is not None else None

    def drawn(x: int) -> bool:
        return x <= x0 + reach or x >= x1 - reach

    def accent(x: int) -> str:
        return (left if x < middle else right).character.accent

    path = _columns(_zigzag((x0, BOLT_Y), (x1, BOLT_Y), seed, BOLT_JAG)) if x1 > x0 else []
    clash = next((top for x, top, _ in path if x == middle), BOLT_Y)
    if path and not bolt_dark(tick, motion):
        if motion:                                    # 잔상: 직전 박의 줄기를 옅게(번개가 떨리며 두 줄로 보인다)
            for x, top, bottom in _columns(_zigzag((x0, BOLT_Y), (x1, BOLT_Y), seed - 1, BOLT_JAG)):
                if drawn(x):
                    _put(boxes, x, top, 1, bottom - top + 1, WHITE, BOLT_GHOST)
        for x, top, bottom in path:
            if not drawn(x):
                continue
            thick = 1 if burst is not None or (speaker is not None and (speaker is left) == (x < middle)) \
                or _mix32(seed, 500, x // 6) % 3 == 0 else 0          # 말하는 쪽·터질 때, 그리고 군데군데 굵다
            bottom += thick
            _put(boxes, x, top - 2, 1, bottom - top + 5, INK, BOLT_SHADOW)
            _put(boxes, x, top - 1, 1, bottom - top + 3, accent(x), BOLT_GLOW)
            _put(boxes, x, top, 1, bottom - top + 1, WHITE)
        rows = {x: (top, bottom) for x, top, bottom in path}
        low, high = BRANCH_LEN
        for index in range(BRANCHES):                 # 잔가지: 줄기에서 가운데 쪽으로 비스듬히 갈라지는 작은 번개
            mixed = _mix32(seed, 100 + index)
            start = x0 + 3 + mixed % max(1, x1 - x0 - 5)
            length = min(low + (mixed >> 8) % (high - low + 1), abs(middle - start) - 2)
            if start not in rows or length < 3:
                continue
            upward = (mixed >> 16) & 1
            y = rows[start][0] if upward else rows[start][1]
            fall = length * (4 + (mixed >> 20) % 4) // 10
            end = (start + (1 if start < middle else -1) * length, y - fall if upward else y + fall)
            for x, top, bottom in _columns(_zigzag((start, y), end, mixed, 2)):
                if x != start and drawn(x):
                    _put(boxes, x, top - 1, 1, bottom - top + 3, accent(start), BOLT_GLOW // 2)
                    _put(boxes, x, top, 1, bottom - top + 1, WHITE)
    if met:
        size = 2 + seed % 2 if motion else 2
        glint = WHITE if seed % 2 == 0 else GOLD
        _put(boxes, middle - size, clash, 2 * size + 1, 1, glint)
        _put(boxes, middle, clash - size, 1, 2 * size + 1, glint)
    if burst is not None:
        _flash(boxes, middle, clash, FLASH_R - burst[1])
    embers = _burst_age(tick, EMBER_TICKS) if motion else None
    if embers is not None:
        start, age = embers
        for index in range(EMBERS):
            mixed = _mix32(start, 300 + index)
            speed_x = mixed % 9 - 4 or (1 if index % 2 else -1)
            speed_y = -1 - (mixed >> 4) % 4
            x = middle + speed_x * (age + 1)
            y = clash + speed_y * (age + 1) // 2 + age * age // 12
            _put(boxes, x, y, 1, 1, WHITE if index % 3 == 2 else GOLD)


def _flash(boxes: list, x: int, y: int, radius: int) -> None:
    """맞부딪친 자리의 섬광: 흰 십자(굵기 3)·흰 대각 점·바깥 금 고리 여덟 점. radius는 터진 뒤로 줄어든다."""
    _put(boxes, x - radius, y - 1, 2 * radius + 1, 3, WHITE)
    _put(boxes, x - 1, y - radius, 3, 2 * radius + 1, WHITE)
    for step in range(2, radius * 2 // 3 + 1):
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            _put(boxes, x + sx * step, y + sy * step, 1, 1, WHITE)
    ring, slant = radius + 2, round((radius + 2) * 0.7)
    for dx, dy in ((ring, 0), (-ring, 0), (0, ring), (0, -ring),
                   (slant, slant), (slant, -slant), (-slant, slant), (-slant, -slant)):
        _put(boxes, x + dx, y + dy, 1, 1, GOLD)


AURA_ROWS = ((-8, 16, 3), (-12, 24, 2), (-16, 32, 1))   # 기운 상자: (발 기준 왼쪽, 폭, 알파 나눔). 가운데가 진하다
AURA_ALPHA, AURA_HEIGHT = (20, 70), 60                  # 기운 알파(처음 → 끝), 가장 높이 차오른 도트


def _aura(match, show, boxes: list) -> None:
    """무대 변신(설계 7.1): 0~90틱 발밑에서 보스 대표색 기운이 차오르고 작은 흰 점 넷이 몸으로 모인다 → 90~149틱
    GLOW_SHAPE 흰 빛(EVOLVE_SWAP에 가장 밝다, 엔딩 장면 ①과 같은 모양·세기). 몸 둘레만 덮는다(화면 전체 번쩍 없음)."""
    tick, fighter = match.prelude_tick, match.fighters[show.side]
    feet = _screen_x(match, fighter)
    if tick < prelude_rules.AURA_TO:
        rise = tick / prelude_rules.AURA_TO
        alpha = round(AURA_ALPHA[0] + (AURA_ALPHA[1] - AURA_ALPHA[0]) * rise)
        height = max(2, round(AURA_HEIGHT * rise))
        for left, width, share in AURA_ROWS:
            boxes.append(Box(feet + left, GROUND_Y - height, width, height, fighter.character.accent, alpha // share))
        for index, (start_x, start_y) in enumerate(((-30, -70), (30, -66), (-26, -12), (28, -16))):
            x = feet + round(start_x * (1 - rise))
            y = GROUND_Y - 30 + round((start_y + 30) * (1 - rise))
            boxes.append(Box(x, y, 2 if index % 2 else 1, 1, WHITE))
    if prelude_rules.GLOW_FROM <= tick < prelude_rules.GLOW_TO:
        swap = prelude_rules.EVOLVE_SWAP
        reach = (swap - prelude_rules.GLOW_FROM) if tick < swap else (prelude_rules.GLOW_TO - swap)
        alpha = round(prelude_rules.GLOW_PEAK * (1 - abs(tick - swap) / reach))
        for left, top, width, height in prelude_rules.GLOW_SHAPE:
            boxes.append(Box(feet + left, GROUND_Y + top, width, height, WHITE,
                             round(alpha / len(prelude_rules.GLOW_SHAPE))))


def _screen_x(match, fighter) -> int:
    return fighter.x // SUB - stage_camera(match, False)


def _bubble(match, show, motion: bool, boxes: list, texts: list) -> None:
    """말하는 사람 머리 위 말풍선: 먹 테두리·흰 바탕·말하는 부처 대표색 아랫줄·아래 꼬리, 글은 왼쪽부터 한 글자씩.
    폭·높이는 대사 전체로 정해 글이 나오는 동안 풍선이 커지지 않는다. 긴 대사(보스)는 split_line대로 여러 줄이고,
    아래 끝은 한 줄 말풍선과 같은 채 줄마다 BUBBLE_LINE씩 위로 자란다."""
    spoken = prelude_rules.speech(show, match.prelude_tick, motion)
    if spoken is None:
        return
    side, words = spoken
    line = dict(show.speakers)[side]
    rows = prelude_rules.split_line(line)
    speaker = match.fighters[side]
    width = max(text_width(row, BUBBLE_PX) for row in rows) + 2 * BUBBLE_PAD
    height = BUBBLE_H + (len(rows) - 1) * BUBBLE_LINE
    centre = _screen_x(match, speaker)
    left = max(BUBBLE_EDGE + 1, min(centre - width // 2, VIEW_W - BUBBLE_EDGE - 1 - width))
    top = BUBBLE_TOP + BUBBLE_H - height
    bottom = BUBBLE_TOP + BUBBLE_H
    boxes.append(Box(left - 1, top - 1, width + 2, height + 2, INK))
    boxes.append(Box(left, top, width, height, WHITE))
    boxes.append(Box(left, bottom - 1, width, 1, speaker.character.accent))
    tail = max(left + 3, min(centre, left + width - 4))           # 꼬리는 말하는 사람 쪽(풍선 안)
    boxes += [Box(tail - 2, bottom + 1, 5, 1, INK), Box(tail - 1, bottom + 1, 3, 1, WHITE),
              Box(tail - 1, bottom + 2, 3, 1, INK), Box(tail, bottom + 2, 1, 1, WHITE),
              Box(tail, bottom + 3, 1, 1, INK)]
    first = top + (BUBBLE_H - 1 - BUBBLE_PX) // 2
    for index, shown in enumerate(prelude_rules.bubble_lines(line, words)):
        texts.append(Text(left + BUBBLE_PAD, first + index * BUBBLE_LINE, shown, BUBBLE_PX, "left", INK))


def counter_glow(fighter, motion: bool = True) -> bool:
    """이 틱에 받는 자세의 몸 둘레가 빛나는가: 받는 창(catching) 안이고, 움직임 끄기거나 깜빡임의 켜진 틱이다.
    앱(render)·브라우저 확인판이 같은 값을 쓴다."""
    if not fighter.catching():
        return False
    return not motion or (fighter.move_tick - fighter.move.counter.window[0]) % (GLOW_ON + GLOW_OFF) < GLOW_ON


GHOST_AGES = (9, 6, 3)          # 달리기 점프 잔상: 몇 틱 전 자리인가(그리는 순서, 옅은 것부터. 2026-11-28 설계)
GHOST_ALPHA = (48, 88, 128)     # 같은 순서의 불투명도(0~255): 몸에 가까울수록 진하다


class Ghost(NamedTuple):
    """달리기 점프 잔상 하나: 그 틱의 자리·그림 장과 불투명도. 색은 캐릭터 대표색(accent) 단색 실루엣."""
    x: int
    y: int
    anim: str
    frame: int
    facing: int
    alpha: int


def run_jump_ghosts(fighter, motion: bool = True) -> tuple:
    """이 틱에 그릴 달리기 점프 잔상(옅은 것부터). 움직임 끄기거나 달리기 점프가 아니면 없다. 지난 자리가 아직 모자라면
    그 나이의 잔상만 뺀다. 앱(render)·브라우저 확인판이 같은 값을 쓴다."""
    if not motion or not fighter.run_jumping():
        return ()
    trail = fighter.trail
    return tuple(Ghost(*trail[-1 - age], alpha) for age, alpha in zip(GHOST_AGES, GHOST_ALPHA) if age < len(trail))


def _cutin_age(match) -> int | None:
    """초필살기 컷인이 보이는 틱이면 시작부터 지난 틱, 아니면 None(판이 끝났으면 None: 결과 그림과 겹치지 않게)."""
    if match.super_from is None or match.phase == "over":
        return None
    _index, start, length = match.super_from
    age = match.tick - start
    return age if 0 <= age < length else None


def _cutin(match, motion: bool, boxes: list, pictures: list, texts: list) -> None:
    """초필살기 멈춤 동안: 대표색 띠가 쓰는 쪽에서 미끄러져 들어와 일러스트 얼굴·`초필살기`·기술 이름·약칭을 보이고
    마지막 CUTIN_OUT틱에 반대쪽으로 빠진다. 오른쪽을 보고 있지 않으면(화면 오른쪽 사람) 좌우를 뒤집는다."""
    age = _cutin_age(match)
    if age is None:
        return
    index, _start, length = match.super_from
    fighter = match.fighters[index]
    character = fighter.character
    mirror = fighter.facing < 0
    if motion:
        come = _ease_out(age / CUTIN_IN)
        words = _ease_out((age - CUTIN_TEXT_LAG) / CUTIN_IN)
        go = _ease_in((age - (length - CUTIN_OUT) + 1) / CUTIN_OUT) if age >= length - CUTIN_OUT else 0.0
    else:                                        # 움직임 끄기: 제자리에 보였다가 사라진다
        come, words, go = 1.0, 1.0, 0.0
    off = (1 - come) * -(VIEW_W + 36) + go * (VIEW_W + 36)
    words_off = (1 - words) * -(VIEW_W - 24) + go * (VIEW_W + 36)

    def side(x: float) -> float:
        return VIEW_W - x if mirror else x

    def span(row: int, left: float, right: float) -> tuple | None:
        """띠의 row줄에서 무대 좌표 [left, right)를 화면 안 상자 x 범위로(앞쪽 끝은 비스듬하다)."""
        shift = -CUTIN_SLANT * row / (CUTIN_H - 1)
        x0, x1 = sorted((side(left + shift), side(right + shift)))
        x0, x1 = max(0, round(x0)), min(VIEW_W, round(x1))
        return (x0, x1) if x1 > x0 else None

    top, bottom = _mix(character.accent, WHITE, CUTIN_TOP), _mix(character.accent, "#000000", CUTIN_BOTTOM)
    band_left, band_right = off - 40, off + VIEW_W + 40
    for row in range(CUTIN_H):
        found = span(row, band_left, band_right)
        if found is not None:
            boxes.append(Box(found[0], CUTIN_Y + row, found[1] - found[0], 1, _mix(top, bottom, row / (CUTIN_H - 1))))
    for row, y in ((0, CUTIN_Y - 1), (CUTIN_H - 1, CUTIN_Y + CUTIN_H)):          # 위아래 금줄
        found = span(row, band_left, band_right)
        if found is not None:
            boxes.append(Box(found[0], y, found[1] - found[0], 1, GOLD))
    drift = age * CUTIN_LINE_SPEED if motion else 0
    for number in range(CUTIN_LINES):                                          # 흐르는 속도선
        row = 3 + round(number * (CUTIN_H - 7) / (CUTIN_LINES - 1))
        length = 16 + number * 37 % 34
        start_x = off + (number * 61 + drift) % 320 - 60
        found = span(row, max(start_x, band_left), min(start_x + length, band_right))
        if found is not None:
            boxes.append(Box(found[0], CUTIN_Y + row, found[1] - found[0], 1, WHITE, CUTIN_LINE_ALPHA))
    middle = span(CUTIN_H // 2, band_left, band_right)
    if character.art is not None and character.art_size is not None and character.face_box is not None and middle:
        left, upper, length = character.face_box
        width, height = character.art_size
        scale = CUTIN_FACE * CUTIN_H / length                  # 일러스트 화소 → 도트
        face_x = (width - (left + length / 2)) if mirror else (left + length / 2)
        cx, cy = side(off + CUTIN_ART_X), CUTIN_Y + CUTIN_H * 0.52
        pictures.append(Picture(cx - face_x * scale, cy - (upper + length / 2) * scale, width * scale, height * scale,
                                f"art:{character.id}", flip=mirror,
                                clip=(middle[0], CUTIN_Y, middle[1] - middle[0], CUTIN_H)))
    x = round(side(words_off + CUTIN_TEXT_X))
    if -CUTIN_TEXT_X < x < VIEW_W + CUTIN_TEXT_X:
        align = "right" if mirror else "left"
        texts.append(Text(x, CUTIN_Y + 5, TEXT_SUPER, 8, align, GOLD, outline=INK))
        texts.append(Text(x, CUTIN_Y + 17, character.command_names.get("super", ""), 11, align, WHITE, outline=INK))
        texts.append(Text(x, CUTIN_Y + 32, character.short_name, 8, align, _mix(character.accent, WHITE, 0.75),
                          outline=INK))


def _caught_age(match) -> int | None:
    """'회수!'가 보이는 틱이면 받은 뒤 지난 틱, 아니면 None(판이 끝났거나 컷인이 보이면 None: 결과 그림·컷인과 겹치지 않게)."""
    if match.caught is None or match.phase == "over" or _cutin_age(match) is not None:
        return None
    age = match.tick - match.caught[0]
    return age if 0 <= age < CAUGHT_TICKS else None


def _caught_texts(match, motion: bool) -> list:
    """받아넘기기로 받은 뒤 CAUGHT_TICKS틱 동안 받은 쪽 머리 위의 금색 '회수!'(그동안 FIGHT!는 내지 않는다)."""
    age = _caught_age(match)
    if age is None:
        return []
    x = match.caught[2]
    middle = min(max(x - stage_camera(match, motion), CAUGHT_MARGIN), VIEW_W - CAUGHT_MARGIN)
    rise, alpha = 0, 255
    if motion:
        rise = min(age, CAUGHT_RISE_TICKS) * CAUGHT_RISE // CAUGHT_RISE_TICKS
        if age >= CAUGHT_TICKS - CAUGHT_FADE:
            alpha = round(255 * (CAUGHT_TICKS - age) / CAUGHT_FADE)
    return [Text(middle, GROUND_Y - CAUGHT_Y - rise, TEXT_CAUGHT, CAUGHT_PX, "center", GOLD, outline=INK, alpha=alpha)]


def _combo_texts(match, motion: bool) -> list:
    """이어 맞힌 수 'N HIT': 두 대부터, 마지막으로 맞힌 뒤 COMBO_TICKS틱 동안 공격자 쪽 체력 줄 아래에 낸다.

    판이 끝났거나 컷인이 보이면 내지 않는다(결과 그림·컷인과 겹치지 않게). 수는 match.combo_marks를 그대로 쓴다.
    """
    if match.phase == "over" or _cutin_age(match) is not None:
        return []
    texts = []
    for side, mark in enumerate(match.combo_marks):
        if mark is None or mark[0] < 2:
            continue
        age = match.tick - mark[1]
        if not 0 <= age < COMBO_TICKS:
            continue
        y, alpha = COMBO_Y, 255
        if motion:
            if age < COMBO_BUMP_TICKS:
                y -= COMBO_BUMP
            if age >= COMBO_TICKS - COMBO_FADE:
                alpha = round(255 * (COMBO_TICKS - age) / COMBO_FADE)
        right = side == 1
        texts.append(Text(VIEW_W - COMBO_X if right else COMBO_X, y, f"{mark[0]} {TEXT_HIT}", COMBO_PX,
                          "right" if right else "left", GOLD, outline=INK, alpha=alpha))
    return texts


def _finish_pictures(match, motion: bool) -> list:
    """초필살기 마지막 타격이 맞은 자리: 커지며 도는 터짐(FINISH_BURST틱)과 퍼지는 흰 고리(FINISH_RING틱)."""
    if match.super_finish is None:
        return []
    start, x, y = match.super_finish
    age = match.tick - start
    cx, cy = x - stage_camera(match, motion), GROUND_Y - y
    pictures = []
    if 0 <= age < FINISH_RING:
        size = 20 + age * 12
        pictures.append(Picture(cx - size / 2, cy - size / 2, size, size, BANNER + "super_ring",
                                alpha=round(255 * (1 - age / FINISH_RING))))
    if 0 <= age < FINISH_BURST:
        size = 18 + age * 4
        alpha = 255 if age < 8 else round(255 * (1 - (age - 7) / (FINISH_BURST - 7)))
        pictures.append(Picture(cx - size / 2, cy - size / 2, size, size, BANNER + "super_burst", alpha=alpha,
                                angle=age * 4.0 if motion else 0.0))
    return pictures


def _result_boxes(match, final: bool = True) -> tuple:
    """(상태 표시보다 먼저 칠할 상자, 나중에 칠할 상자): 겨루기를 끝내는 판이면 장면 가라앉힘(상태 표시는 가라앉히지
    않는다)과 큰 글자·재치 글 뒤 띠."""
    if match.phase != "over" or not final:
        return [], []
    return ([Box(0, 0, VIEW_W, VIEW_H, INK, RESULT_DIM)],
            [Box(0, 24, VIEW_W, 37, INK, RESULT_BAND), Box(0, 62, VIEW_W, 18, INK, RESULT_BAND)])


def _result_pictures(match, final: bool = True, motion: bool = True, outcome: str | None = None) -> list:
    """끝난 판의 그림: 겨루기 중간 판은 KO면 K.O.(시간 끝이면 없음), 끝내는 판은 큰 글자와 STAMP_DELAY틱 뒤 도장
    (outcome이 있으면 판 결과보다 겨루기 결과)."""
    if match.phase != "over":
        return []
    if not final:
        return [_banner("ko", VIEW_W / 2, BANNER_Y)] if match.reason == "ko" else []
    banner, stamp, _line = _RESULT_NAMES.get(outcome or match.result, _RESULT_NAMES["draw"])
    centre = VIEW_W / 2 + RESULT_SHIFT
    pictures = [_banner(banner, centre, BANNER_Y)]
    since = match.tick - match.over_tick if match.over_tick is not None else STAMP_DELAY + STAMP_LAND
    if motion and since < STAMP_DELAY:
        return pictures
    scale = 1.0
    if motion:
        scale = STAMP_GROW - (STAMP_GROW - 1.0) * min(1.0, (since - STAMP_DELAY) / STAMP_LAND)
    width, height = BANNER_SIZES[banner]
    seal_w, seal_h = BANNER_SIZES[stamp]
    centre_y = BANNER_Y + height / 2 + STAMP_DY
    pictures.append(_banner(stamp, centre + width / 2 - STAMP_OVERLAP + seal_w / 2, centre_y - seal_h / 2, scale))
    return pictures


def _result_texts(match, again: bool = True, final: bool = True, outcome: str | None = None) -> list:
    """끝난 판의 글: 시간 끝이면 '기한 만료'(띠 맨 위), 끝내는 판이면 재치 글과 'Z: 다시 겨루기'. 결과는 상태 표시
    아래(y 24)부터 y 92까지만 쓴다(그 아래 '필살기 준비!'·기력 줄)."""
    if match.phase != "over":
        return []
    middle = VIEW_W // 2
    result = []
    if match.reason == "time":
        result.append(Text(middle, 25, TEXT_TIME, 7, "center", WHITE, outline=INK))
    if not final:
        return result
    line = _RESULT_NAMES.get(outcome or match.result, _RESULT_NAMES["draw"])[2]
    shifted = middle + RESULT_SHIFT                       # 큰 글자와 같은 가운데(오른쪽은 도장 자리)
    result.append(Text(shifted, 63, line, 14, "center", WHITE, outline=INK))
    if again:                                             # again이 글이면 그 글(바꾼 키 이름), 참이면 기본 글
        words = again if isinstance(again, str) else TEXT_AGAIN
        result.append(Text(shifted, 82, words, 7, "center", WHITE, bold=False, outline=INK))
    return result
