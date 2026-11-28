"""메뉴 화면의 배치(설계 7절, A안 '층진 금속 틀', 2026-11-13 사용자 결정). Qt·시계를 쓰지 않는다.

layers(game)이 지금 화면에 칠할 층(hud.Layout)을 차례로 낸다. 앱 창(render.GamePainter)과 브라우저 확인판이 같은 층을
칠한다. 한 층은 상자 → 몸 그림 → 얼굴 칸 → 글자 순서로 칠하고, 뒤 층이 앞 층을 덮는다.

- 메뉴 화면의 바닥은 대전 무대(가운데)다. 판이 있는 화면(겨루기·멈춤·기술표)은 장면과 상태 표시 위에 얹는다:
  겨루는 동안은 얹을 것이 없고, 멈춤·기술표는 장면을 가라앉히고 메뉴를 얹는다(1단계 창의 모양 그대로).
- 판은 상태 표시와 같은 틀(바깥 어두운 줄 + 밝은·어두운 테두리)에 남색 바탕, 강조는 금색이다.
- 팀 안의 사람은 자리 번호로 가른다: 같은 캐릭터를 두 번 골라도 번호·주장 표시가 자리마다 붙는다.
- 글자는 게임 글꼴 Neo둥근모로 그린다. 폭은 Qt 없이 어림하고(text_width), 배율 3~6에서 실제 자리가 화면과 판 안에
  드는지는 그림 시험이 잰다(엔딩 설계 9절).
"""
import math

from ministry_fighter import evolution, hud, inputs, keymap, labels, movelist
from ministry_fighter.flow import PICK_COLUMNS
from ministry_fighter.hud import (FACE_BG, FACE_BG_TOP, GOLD, INK, PLATE, PLATE_LIGHT,
                                  WHITE, Art, Box, EffectCell, Figure, Layout, Picture, Portrait, Text, frame_boxes)
from ministry_fighter.view_math import ART_PX_PER_DOT, GROUND_Y, VIEW_H, VIEW_W, text_width

DIM = "#141c38"                                   # 아래를 가라앉히는 색
PAUSE_ALPHA, PICK_ALPHA, VERSUS_ALPHA, RESULT_ALPHA, NOTICE_ALPHA, CONFIRM_ALPHA = 215, 170, 110, 120, 170, 150
LOCKED, LOCKED_SHAPE = "#2f3552", "#4a5275"       # 아직 없는 자리·빈 자리(`?`)
LOGO_BOX, YEAR_BOX = (62, 18, 100, 25), (95, 41, 34, 10)               # 제목 로고·연도 상자(오프닝 끝과 같다, 제목 명단 띠 설계 4절)
# 제목 명단 띠(설계 2026-11-27 4절): 바탕·띠는 오프닝 그림(tools/dev_ministry_fighter_title_art.py, 1도트 = BAND_SCALE px).
BAND_SCALE, BAND_LEN, BAND_H = 6, 260, 18          # 띠 그림 배율, 화면에 그리는 띠 길이·높이(도트)
BAND_Y, BAND_ANGLE = (8, 112), -8.0                # 위·아래 띠의 가운데 y(화면 가운데 x에서), 기울기(시계 방향 도)
BAND_CYCLE, BAND_TICKS = 320, 2400                 # 스무 명 한 바퀴(도트)와 그 틱(40초)
WHEEL_Y = {-2: 54, -1: 60, 0: 67, 1: 85, 2: 92}    # 회전식 메뉴: 고른 줄에서 떨어진 칸 → 글자 y(실제 글꼴 높이로 배율 3~8에서 띠 사이)
WHEEL_PX = {0: 9, 1: 5, 2: 4}
WHEEL_COLORS = {0: GOLD, 1: WHITE, 2: "#9aa3c0"}
WHEEL_TOP, NOTE_Y, NOTE_PX = 54, 79, 4             # 메뉴 맨 위, 고른 줄 설명의 y·크기
WHEEL_SLIDE = 6                                    # 줄을 옮긴 뒤 줄들이 새 자리로 옮겨 가는 틱
TITLE_HINT_X, TITLE_HINT_Y, TITLE_HINT_PX = 222, 120, 4     # 안내(오른쪽 맞춤, 아래 띠 밑)
MIDDLE = VIEW_W // 2
IDLE_TICKS, WIN_TICKS, REST_TICKS = 5, 5, 10      # 몸 그림의 장을 넘기는 틱(대전 중의 서 있기·이김·숨 고르기와 같다)

# ── 기술표 값(2026-11-20 C안 설계 '자리'): 왼쪽 목록 판·오른쪽 시범 판 ──
LIST_PANEL, DETAIL_PANEL = (4, 3, 90, 120), (96, 3, 124, 120)
LIST_TOP, LIST_STEP = 32, 14                      # 목록 줄(기본 조작 + 특수기 셋 + 초필살기)
LIST_STEP_TIGHT = 12                              # 올려치기 줄이 더 있는 캐릭터(기본 조작 + 다섯 줄): 아래 키 안내 위에 들게
DEMO_BOX = (99, 6, 118, 54)                       # 시범 칸(대전 그림·탄은 이 밖을 칠하지 않는다)
DEMO_FEET_Y = 54                                  # 시범 발 줄(시범 칸 아래에서 6도트 위)
DEMO_X, DEMO_RUSH_X = 135, 121                    # 시범 시작 발 자리(돌진은 앞으로 나갈 자리를 남긴다)
DEMO_MARGIN = 20                                  # 발 자리가 시범 칸 양쪽 끝에서 떨어질 여유(몸 절반)
DETAIL_X = 100
CHIP_Y, NAME_Y, KEYS_Y, TEXT_Y, TEXT2_Y, TAGS_Y = 62, 73, 84, 97, 104, 111
DEEP, FLOOR, MUTED = "#1f2850", "#18203f", "#aab4d8"        # 시범 칸·딱지 안, 시범 바닥, 흐린 안내 글
KIND_COLORS = {"attack": ("#e2574c", WHITE), "grab": ("#9a6ad8", WHITE), "counter": (hud.GLOW, INK),
               "super": (GOLD, INK)}             # 종류 딱지(바탕, 글·아이콘). 반격은 받아넘기기 빛과 같은 색
TAG_COLORS = {labels.TAG_LOW: "#6fd3ff", labels.TAG_HIGH: "#ffa94d", labels.TAG_MIXED: "#ff8fd0",
              labels.TAG_GRAB: "#c9a6ff", labels.TAG_COUNTER: hud.GLOW, labels.TAG_INVINCIBLE: WHITE,
              labels.TAG_SUPER: GOLD, labels.TAG_LAUNCH: "#8be28b"}


def _turned(rows: tuple) -> tuple:
    """도트 그림을 시계 방향으로 90도."""
    return tuple("".join(row[column] for row in reversed(rows)) for column in range(len(rows[0])))


def _mirrored(rows: tuple) -> tuple:
    return tuple(row[::-1] for row in rows)


# 화살표 5×5(게임 글꼴에 화살표가 없다: render.FALLBACK_OK). 오른쪽·오른쪽 아래에서 돌리고 뒤집어 만든다
_ARROWS = {"r": ("..#..", "...#.", "#####", "...#.", "..#.."), "dr": ("#....", ".#...", "..#.#", "...##", "..###")}
_ARROWS.update(d=_turned(_ARROWS["r"]), l=_mirrored(_ARROWS["r"]), dl=_mirrored(_ARROWS["dr"]))
_ARROWS["u"] = _turned(_ARROWS["l"])
_ARROWS["ur"] = tuple(reversed(_ARROWS["dr"]))     # ↗(달리기 점프 줄)
_MOTION_KEYS = {"qcf": ("d", "dr", "r"), "qcb": ("d", "dl", "l"), "charge_up": ("r", "d", "r"), "launch": ("r", "d", "r"),
                "super": ("d", "dr", "r")}       # charge_up(솟구치는 기술)·launch(올려치기)는 같은 →↓→ 묶음(모으기는 없앴다)
# 종류 아이콘 7×7(시안 output/design/ministry-fighter-movelist-20261120의 BMP)
_ICONS = {
    "shot": (".......", "....##.", ".#.####", "#.#####", ".#.####", "....##.", "......."),
    "rush": (".......", "#..#...", ".#..#..", "..#..#.", ".#..#..", "#..#...", "......."),
    "hit": ("...#...", ".#.#.#.", "..###..", "#######", "..###..", ".#.#.#.", "...#..."),
    "grab": (".#.#.#.", ".#.#.#.", ".#####.", "######.", ".#####.", "..###..", "..###.."),
    "counter": ("..#....", ".##....", "######.", ".##...#", "..#...#", "......#", ".#####."),
    "bolt": ("...###.", "..###..", ".###...", "######.", "..###..", ".##....", "##....."),
    "pad": (".......", ".#####.", "##.####", "#...#.#", "##.####", ".#####.", "......."),
}

# ── 선택 화면 값(선택 화면 설계 5·6절, 2026-11-15 다시 짜기): 왼쪽 열은 x 104 왼쪽, 오른쪽 판은 106부터 ──
GRID_X, GRID_Y, CELL, GAP, GRID_CELLS = 3, 14, 18, 2, 20                # 얼굴 칸 5×4(PICK_COLUMNS열), 칸 18은 줄이지 않는다
TITLE_Y = 1                                                             # 제목 판 위 끝(높이 12, 폭은 글자 폭 + 12, 최소 40)
TEAM_BAR = (3, 93, 100, 25)                                             # 세 자리 판(아래로 주장 딱지 자리까지)
TEAM_SLOT_X, TEAM_SLOT_Y = (15, 48, 81), 95                             # 자리 칸. 번호는 x − 6 가운데·y + 5
CAPTAIN_TAG = (TEAM_SLOT_X[0], TEAM_SLOT_Y + CELL, CELL, 5)            # 1번 자리 칸 아래 테두리부터 걸친 금색 `주장` 딱지(얼굴을 덮지 않는다)
HINT_Y = 119                                                            # 조작 안내(5도트)
PANEL_X, PANEL_W = 106, VIEW_W - 106                                    # 오른쪽 판(x 106~223). 경계선은 104·105
PANEL_MIDDLE = PANEL_X + PANEL_W // 2
ART_ZOOM = 3.1                    # 오른쪽 판 도트 ÷ 대전 도트(열 명 같은 배율, 노동부 40칸 → 몸 124도트)
ART_FEET_Y = 130                  # 일러스트 발바닥 줄(화면 아래 끝보다 4도트 밑이라 발끝이 살짝 잘린다)
NAME_BAND = (PANEL_X, 97, PANEL_W, 23)                                  # 이름 띠
NAME_PX, STYLE_PX = 11, 6                                               # 정식 이름·형 줄 글자 크기
PANEL_DIM_ALPHA, NAME_BAND_ALPHA, GLOW_ALPHA, STREAK_ALPHA = 120, 170, 110, 70
GLOW_BANDS = (30, 55, 80, 95, 80, 55, 30)       # 대표색 세로 띠 7단의 알파(위에서 아래로, 한 단 18줄)
STREAKS = ((150, 6), (176, 3), (214, 10))       # 사선 빛줄기(맨 위 줄의 왼쪽 x, 폭): 두 줄 내려갈 때 왼쪽으로 1도트
_CONFETTI = ((30, 44), (54, 30), (170, 34), (196, 48), (24, 70), (204, 72), (60, 58), (164, 60))
RESULT_X, RESULT_BOSS_X = (96, 132), (30, 194)    # 결과 화면 두 사람의 x(보스와 겨룬 결과는 판 양옆)

# ── 진화 장면 값(진화 보스 설계 8절, 계획 과제 7) ──
EVOLVE_DIM, EVOLVE_DIM_DEEP = 150, 190    # 보스전 무대를 흐리게(가라앉히는 알파), 기운이 다 찬 뒤 더 가라앉힘
EVOLVE_SHADE = "#14121C"          # 그림자·변함 단계의 일러스트 그림자 색(손질 다섯 7.2)
EVOLVE_POP = 1.12                 # 변함 단계에서 보스 그림자가 커지는 배율(번쩍 뒤 진화 일러스트가 이 배율에서 1로 가라앉는다)
EVOLVE_ZOOM = 1.8                 # 일러스트 배율(대전 도트 기준, 보통 모습·진화 모습 같다 → 진화하면 커 보인다)
EVOLVE_FEET = 100                 # 일러스트 발바닥 줄(이름 띠가 다리 아래를 덮는다)
EVOLVE_BAND = (88, 17)            # 이름 띠의 위 끝·높이(폭은 화면 전체, 가운데서 벌어진다)
EVOLVE_BAND_PX, EVOLVE_LINE_PX = 11, 8
EVOLVE_LINE_Y = 109
EVOLVE_GLOW = ((150, 22), (104, 26), (62, 30))                  # 일러스트 뒤 대표색 빛기둥(폭, 알파)
EVOLVE_GATHER = ((-10, -10), (234, -6), (-12, 96), (236, 100))  # 번쩍 앞 모여드는 반짝이의 출발점
EVOLVE_TWINKLE = ((0.12, 0.18, 0), (0.88, 0.3, 2), (0.8, 0.72, 4), (0.2, 0.62, 6))   # 진화 뒤 반짝이(상자 비율, 위상)


def scene_options(game) -> dict:
    """판이 있는 화면의 상태 표시 선택: 3대3 팀 표, 'Z: 다시 겨루기'는 자유 대전만, 결과 그림(final)은 겨루기를 끝내는
    판에서만(겨루기가 없는 연습·자유 대전은 늘), 결과 그림이 따를 겨루기 결과(outcome, 끝내는 판이 무승부여도 겨루기
    결과를 보인다. 1대1은 None). TeamBout.decided는 끝내는 판이 끝난 그 틱에 정해진다."""
    bout = game.bout
    decided = bout.decided if bout is not None else None
    again = _named(game, hud.TEXT_AGAIN_KEYS) if game.kind == "free" else False     # 바꾼 장비 약 키 이름
    return {"marks": game.hud_marks(), "again": again, "final": bout is None or decided is not None,
            "outcome": decided}


def layers(game) -> tuple:
    draw = _SCREENS.get(game.mode)
    return draw(game) if draw is not None else ()


def fit_box(box: tuple, size: tuple) -> tuple:
    """그림(폭, 높이 화소)을 box(도트 x, y, w, h) 안에 비율을 지켜 가장 크게, 가운데에 둔 상자(소수)."""
    x, y, w, h = box
    scale = min(w / size[0], h / size[1])
    width, height = size[0] * scale, size[1] * scale
    return x + (w - width) / 2, y + (h - height) / 2, width, height


class _Layer:
    def __init__(self):
        self.boxes, self.portraits, self.texts, self.figures, self.arts, self.pictures = [], [], [], [], [], []
        self.effects = []

    def box(self, x: int, y: int, w: int, h: int, color: str, alpha: int = 255) -> None:
        self.boxes.append(Box(x, y, w, h, color, alpha))

    def dim(self, alpha: int) -> None:
        self.box(0, 0, VIEW_W, VIEW_H, DIM, alpha)

    def panel(self, x: int, y: int, w: int, h: int) -> None:
        self.boxes.extend(frame_boxes(x, y, w, h))
        self.box(x + 2, y + 2, w - 4, h - 4, PLATE)

    def centered_panel(self, y: int, w: int, h: int) -> None:
        w += w % 2
        self.panel(MIDDLE - w // 2, y, w, h)

    def text(self, x: int, y: int, words: str, px: int, align: str = "center", color: str = WHITE,
             bold: bool = True, outline: str | None = INK) -> None:
        self.texts.append(Text(x, y, words, px, align, color, bold, outline))

    def figure(self, x: int, y: int, ident: str, anim: str, frame: int, facing: int, *, glow: bool = False,
               clip: tuple | None = None, battle: bool = False) -> None:
        self.figures.append(Figure(x, y, ident, anim, frame, facing, glow, clip, battle))

    def effect(self, x: int, y: int, effect: str, frame: int, facing: int = 1, clip: tuple | None = None) -> None:
        self.effects.append(EffectCell(x, y, effect, frame, facing, clip))

    def bitmap(self, rows: tuple, x: int, y: int, color: str) -> None:
        """도트 그림('#'이 칠할 칸): 줄마다 이어진 칸을 상자 하나로 합친다(앱·체험판이 상자로 칠한다)."""
        for dy, row in enumerate(rows):
            start = None
            for dx, cell in enumerate(row + "."):
                if cell == "#" and start is None:
                    start = dx
                elif cell != "#" and start is not None:
                    self.box(x + start, y + dy, dx - start, 1, color)
                    start = None

    def art(self, x: int, y: int, w: int, h: int, ident: str, clip: tuple | None = None) -> None:
        self.arts.append(Art(x, y, w, h, ident, clip))

    def face(self, x: int, y: int, ident: str) -> None:
        self.box(x, y, CELL, CELL, FACE_BG)
        self.box(x, y, CELL, CELL * 4 // 9, FACE_BG_TOP)
        self.portraits.append(Portrait(x, y, CELL, CELL, ident, 1))

    def empty(self, x: int, y: int) -> None:
        """아직 없는 자리·빈 자리: 어두운 칸에 `?`."""
        self.box(x, y, CELL, CELL, LOCKED)
        self.text(x + CELL // 2, y + 3, labels.EMPTY_SEAT, 8, color=LOCKED_SHAPE, outline=None)

    def frame(self, x: int, y: int, w: int, h: int, color: str, alpha: int = 255) -> None:
        """1도트 테두리."""
        for left, top, width, height in ((x, y, w, 1), (x, y + h - 1, w, 1), (x, y, 1, h), (x + w - 1, y, 1, h)):
            self.box(left, top, width, height, color, alpha)

    def picture(self, box: tuple, name: str, **options) -> None:
        self.pictures.append(Picture(*box, name, **options))

    def done(self) -> Layout:
        return Layout(tuple(self.boxes), tuple(self.portraits), tuple(self.texts), tuple(self.figures),
                      tuple(self.arts), tuple(self.pictures), tuple(self.effects))


def _frames(game, ident: str, anim: str) -> int:
    return len(game.edition.fighters[ident].sheet.animations[anim])


def _looped(game, ident: str, anim: str, ticks: int, offset: int = 0) -> int:
    return (game.clock // ticks + offset) % _frames(game, ident, anim)


def _resting(game, ident: str) -> int:
    """지쳐 주저앉은 뒤 숨 고르는 장(뒤 절반을 되풀이한다. 대전 중의 지침과 같다)."""
    half = _frames(game, ident, "exhausted") // 2
    return half + game.clock // REST_TICKS % half


def _pose(game, ident: str, anim: str) -> int:
    return _looped(game, ident, anim, WIN_TICKS) if anim == "win" else _resting(game, ident)


def _names(game, team: tuple) -> str:
    return " · ".join(labels.fighter_name(game.edition.fighters[ident]) for ident in team)


def _seat(cell: int) -> tuple:
    return (GRID_X + cell % PICK_COLUMNS * (CELL + GAP), GRID_Y + cell // PICK_COLUMNS * (CELL + GAP))


def _sentences(words: str) -> list:
    parts = words.split(". ")
    return [f"{part}." for part in parts[:-1]] + parts[-1:]


# ── 제목(제목 명단 띠 설계 2026-11-27) ──
def title_backdrop(layer: _Layer, clock: int, motion: bool) -> None:
    """제목 바탕(빨강·파랑 사선, 화면 가득)과 얼굴 띠 둘. 띠는 그림을 BAND_ANGLE만큼 돌려 그리고 source 창을 옮겨 흐르게 한다:
    위 띠는 왼쪽, 아래 띠는 오른쪽으로 BAND_TICKS틱에 한 바퀴. 움직임 끄기면 멈춘다. 오프닝 마지막 장면도 clock 0으로 부른다."""
    layer.picture((0, 0, VIEW_W, VIEW_H), "title_backdrop")
    shift = (clock * BAND_CYCLE / BAND_TICKS) % BAND_CYCLE if motion else 0.0
    for y, offset in zip(BAND_Y, (shift, (BAND_CYCLE - shift) % BAND_CYCLE)):
        layer.picture((MIDDLE - BAND_LEN / 2, y - BAND_H / 2, BAND_LEN, BAND_H), "title_band", angle=BAND_ANGLE,
                      source=(offset * BAND_SCALE, 0, BAND_LEN * BAND_SCALE, BAND_H * BAND_SCALE))


def band_edges(x: float) -> tuple:
    """x에서 (위 띠 아래 가장자리, 아래 띠 위 가장자리, 아래 띠 아래 가장자리)의 도트 y(띠는 오른쪽이 올라간다)."""
    lean = (x - MIDDLE) * math.tan(math.radians(-BAND_ANGLE))
    half = BAND_H / 2 / math.cos(math.radians(BAND_ANGLE))
    return BAND_Y[0] - lean + half, BAND_Y[1] - lean - half, BAND_Y[1] - lean + half


def title_note(line: str) -> str | None:
    """제목 메뉴 줄의 설명 한 줄(labels.TITLE_NOTES). 설정 화면의 줄은 없다."""
    kinds = ((labels.TITLE_CONTINUE, "continue"), (labels.MENU_LEVEL, "level"))
    exact = {labels.TITLE_NEW: "new", labels.TITLE_PRACTICE: "practice", labels.TITLE_ENDINGS: "endings",
             labels.MENU_SETTINGS: "settings"}
    kind = exact.get(line) or next((name for head, name in kinds if line.startswith(head)), None)
    return labels.TITLE_NOTES.get(kind) if kind else None


def _wheel_progress(game) -> tuple:
    """(줄을 옮긴 방향, 옮겨 간 정도 0~1). 움직임 끄기·제목이 아닌 화면·지난 시각이거나, 그 뒤 메뉴가 바뀌었으면(설정을
    열고 닫음 등) 다 옮겨 간 것으로 본다."""
    tick, step, index, settings = getattr(game, "menu_turn", (0, 0, 0, False))
    fresh = index == game.menu_index and settings == game.settings_open and 0 <= game.clock - tick < WHEEL_SLIDE
    if not step or not fresh or not game.motion or game.mode != "title":
        return 0, 1.0
    return step, (game.clock - tick) / WHEEL_SLIDE


def _wheel(layer: _Layer, lines: list, picked: int, game, notes: bool) -> None:
    """회전식 메뉴: 고른 줄은 가운데 크게(`▶ 줄 ◀`, 금색), 위아래로 두 칸까지 멀수록 작고 흐리게. 줄을 옮기면 WHEEL_SLIDE틱
    동안 이전 자리에서 새 자리로 옮겨 간다(그동안 설명은 숨긴다)."""
    step, share = _wheel_progress(game)
    big = picked if share >= 0.5 else picked - step          # 크게 그리는 줄은 언제나 하나(옮기는 앞 절반은 옛 줄)
    for index, line in enumerate(lines):
        slot = index - picked + step * (1 - share)
        if abs(slot) > 2:
            continue
        low = math.floor(slot)
        y = WHEEL_Y[low] if low == slot else WHEEL_Y[low] + (WHEEL_Y[low + 1] - WHEEL_Y[low]) * (slot - low)
        near = 0 if index == big else min(2, max(1, abs(round(slot))))
        words = f"▶ {line} ◀" if index == big else line
        layer.text(MIDDLE, round(y), words, WHEEL_PX[near], color=WHEEL_COLORS[near])
    note = title_note(lines[picked]) if notes else None
    if note and share >= 1:
        layer.text(MIDDLE, NOTE_Y, note, NOTE_PX, color="#fff0b8")


def _title(game) -> tuple:
    layer = _Layer()
    title_backdrop(layer, game.title_ticks, game.motion)
    if game.opening is not None:                         # 오프닝 끝과 같은 로고(오프닝 설계 7.3)
        layer.picture(fit_box(LOGO_BOX, game.opening.sizes["logo_title"]), "logo_title")
        layer.picture(fit_box(YEAR_BOX, game.opening.sizes["logo_year"]), "logo_year")
    else:
        layer.text(MIDDLE, 18, labels.GAME_NAME, 16)
        layer.text(MIDDLE, 38, str(game.edition.year), 9, color=GOLD)
    settings = game.settings_open                        # 설정(효과음 설계 4.2절): 메뉴 자리에 설정 세 줄
    lines = game.menu_labels() if settings else game.title_lines()
    picked = game.menu_index if game.mode == "title" else lines.index(labels.TITLE_NEW)
    _wheel(layer, lines, picked, game, notes=not settings and game.mode == "title")   # 확인 창 밑으로 삐져나오지 않게
    layer.text(TITLE_HINT_X, TITLE_HINT_Y, _named(game, labels.HINT_SETTINGS if settings else labels.HINT_TITLE), TITLE_HINT_PX,
               align="right")
    return (layer.done(),) + _keys_layers(game)


def _confirm_new(game) -> tuple:
    ask = _Layer()
    ask.dim(CONFIRM_ALPHA)
    ask.centered_panel(42, max(144, text_width(labels.CONFIRM_NEW, 6) + 16), 40)
    ask.text(MIDDLE, 48, labels.CONFIRM_NEW, 6)
    for index, (word, x) in enumerate(((labels.ASK_NO, MIDDLE - 26), (labels.ASK_YES, MIDDLE + 26))):
        here = index == game.menu_index
        ask.text(x, 64, f"▶ {word}" if here else word, 7, color=GOLD if here else WHITE)
    return _title(game) + (ask.done(),)


# ── 팀 짜기·순서 바꾸기·연습 캐릭터 고르기(선택 화면 설계, 2026-11-15) ──
def _pick(game) -> tuple:
    """층 셋: board(가라앉힘·왼쪽 열·오른쪽 판 바탕 빛·일러스트·얼굴 칸), front(이름 띠), marks(커서·번호·주장)."""
    pick = game.pick
    board, front, marks = _Layer(), _Layer(), _Layer()
    board.dim(PICK_ALPHA)
    heading = labels.PICK_HEADINGS[pick.purpose]
    width = max(40, text_width(heading, 6) + 12)
    board.panel(3, TITLE_Y, width, 12)
    board.text(3 + width // 2, TITLE_Y + 2, heading, 6)
    seats = len(pick.entries) if pick.purpose == "order" else max(GRID_CELLS, len(pick.entries))
    for cell in range(seats):
        x, y = _seat(cell)
        board.box(x - 1, y - 1, CELL + 2, CELL + 2, INK)
        if cell < len(pick.entries):
            board.face(x, y, pick.entries[cell])
        else:
            board.empty(x, y)
    x, y = _seat(pick.cursor)
    marks.frame(x - 2, y - 2, CELL + 4, CELL + 4, GOLD)
    marks.frame(x - 3, y - 3, CELL + 6, CELL + 6, GOLD, GLOW_ALPHA)
    stacked: dict = {}
    for order, cell in enumerate(pick.chosen):                  # 같은 칸을 또 골랐으면 번호를 옆에 붙인다
        x, y = _seat(cell)
        shift = 7 * stacked.get(cell, 0)
        stacked[cell] = stacked.get(cell, 0) + 1
        marks.box(x + shift, y, 6, 6, GOLD)
        marks.text(x + shift + 3, y - 1, str(order + 1), 5, color=INK, outline=None)
    if seats <= GRID_CELLS:                     # 보스가 열린 연습 고르기는 다섯째 줄이 보스 칸이라 자리 판을 두지 않는다
        _slots(board, marks, pick)
    hint = _named(game, labels.PICK_HINT_FULL if pick.full else labels.PICK_HINT)
    board.text(TEAM_BAR[0] + TEAM_BAR[2] // 2, HINT_Y, hint, 5)
    character = game.edition.fighters[pick.entries[pick.cursor]]
    _panel(board, front, game, character)
    return board.done(), front.done(), marks.done()


def _slots(layer: _Layer, marks: _Layer, pick) -> None:
    """고른 사람의 자리: 팀이면 세 자리(왼쪽에 1·2·3, 1번 아래쪽에 `주장` 딱지), 연습이면 가운데 한 자리."""
    layer.panel(*TEAM_BAR)
    team = pick.count > 1
    for slot, x in enumerate(TEAM_SLOT_X[:pick.count] if team else TEAM_SLOT_X[1:2]):
        layer.box(x - 1, TEAM_SLOT_Y - 1, CELL + 2, CELL + 2, INK)
        if slot < len(pick.chosen):
            layer.face(x, TEAM_SLOT_Y, pick.entries[pick.chosen[slot]])
        else:
            layer.empty(x, TEAM_SLOT_Y)
        if team:
            layer.text(x - 6, TEAM_SLOT_Y + 5, str(slot + 1), 6, color=GOLD)
    if team:
        marks.box(*CAPTAIN_TAG, GOLD)
        marks.text(CAPTAIN_TAG[0] + CELL // 2, CAPTAIN_TAG[1], labels.CAPTAIN, 4, color=INK, outline=None)


def _mix(color: str, other: str, share: float) -> str:
    """두 색(#rrggbb)을 섞는다: share는 other의 몫(0~1)."""
    channels = [round(int(color[i:i + 2], 16) * (1 - share) + int(other[i:i + 2], 16) * share) for i in (1, 3, 5)]
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def _backdrop(layer: _Layer, accent: str) -> None:
    """오른쪽 판의 바탕 빛: 경계선, 반투명 가라앉힘(무대가 흐리게 비친다), 대표색 세로 띠, 계단진 사선 빛줄기."""
    layer.box(PANEL_X - 2, 0, 1, VIEW_H, INK)
    layer.box(PANEL_X - 1, 0, 1, VIEW_H, PLATE_LIGHT)
    layer.box(PANEL_X, 0, PANEL_W, VIEW_H, DIM, PANEL_DIM_ALPHA)
    step = VIEW_H // len(GLOW_BANDS)
    for index, alpha in enumerate(GLOW_BANDS):
        layer.box(PANEL_X, index * step, PANEL_W, step, accent, alpha)
    light = _mix(accent, WHITE, 0.5)
    for start, width in STREAKS:
        for row in range(VIEW_H):
            left = max(PANEL_X, start - row // 2)
            right = min(VIEW_W, start - row // 2 + width)
            if right > left:
                layer.box(left, row, right - left, 1, light, STREAK_ALPHA)


def _panel(board: _Layer, front: _Layer, game, character) -> None:
    """커서 캐릭터: 대표색 빛 위에 일러스트(열 명 같은 배율, 발바닥 ART_FEET_Y, 그림 가운데 = 판 가운데, 판에서 자름).
    일러스트가 없으면 서 있는 도트. 그 위에 이름 띠(정식 이름, 형 · 무기). 기술 이름은 쓰지 않는다."""
    _backdrop(board, character.accent)
    if character.art is not None and character.art_size is not None:
        width, height = (round(size * ART_ZOOM / ART_PX_PER_DOT) for size in character.art_size)
        if height > ART_FEET_Y:      # 진화 보스(44·46칸)는 같은 배율이면 머리가 화면 위로 나간다: 위 끝이 화면 안에 들게 줄인다
            width, height = round(width * ART_FEET_Y / height), ART_FEET_Y
        board.art(PANEL_MIDDLE - width // 2, ART_FEET_Y - height, width, height, character.id,
                  (PANEL_X, 0, PANEL_W, VIEW_H))
    else:
        board.figure(PANEL_MIDDLE, NAME_BAND[1] - 1, character.id, "idle",
                     _looped(game, character.id, "idle", IDLE_TICKS), 1)
    front.box(*NAME_BAND, DIM, NAME_BAND_ALPHA)
    name = f"{character.name} · {character.tag}" if character.tag else character.name     # 보스는 `재정경제부 · 진화`
    front.text(PANEL_MIDDLE, NAME_BAND[1] + 2, name, NAME_PX)
    style = labels.STANCE_NAMES[character.stance] + (f" · {character.gear}" if character.gear else "")
    front.text(PANEL_MIDDLE, NAME_BAND[1] + 15, style, STYLE_PX, color=GOLD)


# ── 대진 소개 ──
def _versus(game) -> tuple:
    """진 겨루기를 다시 하면(진 겨루기 이어 하기) 이미 이긴 상대는 지쳐 앉아 있고 상대 판에는 남은 사람만 적는다."""
    saved = game.progress.tournament
    stage, plates = _Layer(), _Layer()
    stage.dim(VERSUS_ALPHA)
    for index in (2, 1, 0):                                      # 뒤에서 앞으로(맨 앞이 첫째)
        mine = saved.team[index]
        stage.figure(56 - index * 17, 97, mine, "idle", _looped(game, mine, "idle", IDLE_TICKS, index * 3), 1)
    alone = len(saved.opponent) == 1                             # 보스 회전(3:1): 보스 혼자 가운데 자리에
    for index in reversed(range(len(saved.opponent))):
        theirs, x = saved.opponent[index], 185 if alone else 168 + index * 17
        if index < saved.beaten:
            stage.figure(x, 97, theirs, "exhausted", _resting(game, theirs), -1)
        else:
            stage.figure(x, 97, theirs, "idle", _looped(game, theirs, "idle", IDLE_TICKS, index * 3), -1)
    name = game.stage_name(saved)
    plates.centered_panel(3, max(76, text_width(name, 9) + 16), 18)
    plates.text(MIDDLE, 6, name, 9, color=GOLD)
    plates.text(MIDDLE, 44, labels.VERSUS, 18, color=GOLD)
    rivals = labels.RIVALS_LEFT if saved.beaten else labels.BOSS_CAPTION if alone else labels.THEIR_TEAM
    for x, team, caption in ((4, saved.team, labels.OUR_TEAM), (122, saved.remaining, rivals)):
        plates.panel(x, 104, 98, 19)
        plates.text(x + 49, 106, caption, 4, color=GOLD)
        plates.text(x + 49, 113, _names(game, team), 5)
    return stage.done(), plates.done()


# ── 결과·우승 ──
RESULT_ROOM = 4          # 결과 판: 도장(27도트)이 제목 아래 첫 글 줄과 겹치지 않게 그 아래 줄을 내리고 판을 늘린 만큼


def _result_mark(panel: "_Layer", banner: str, stamp: str, x: int, y: int, w: int) -> None:
    """결과 판의 제목(손질 1묶음): 작은 결과 그림을 가운데·판 위 끝 + 3에, 기울인 도장(stamp + '_small', 2026-11-18
    1.25배)을 판 오른쪽 위 모서리(오른쪽 끝 + 6, 위 끝 + 16)에 걸쳐 둔다(판의 첫 글 줄·보스 안내 줄 끝을 피한다). 둘 다 구운 크기 그대로·보간 없이(판에서는 도장이
    움직이지 않는다)."""
    width, height = hud.BANNER_SIZES[banner]                   # 자리는 정수 도트(hud._banner와 같은 까닭)
    panel.picture((MIDDLE - width // 2, y + 3, width, height), hud.BANNER + banner, crisp=True)
    width, height = hud.BANNER_SIZES[stamp + "_small"]
    panel.picture((x + w + 6 - width // 2, max(0, y + 16 - height // 2), width, height), hud.BANNER + stamp + "_small",
                  crisp=True)


def _result(game) -> tuple:
    me, them = (fighter.character.id for fighter in game.bout.match.fighters)
    won, drawn = game.result == "win", game.result == "draw"
    mine, theirs = ("win", "exhausted") if won else ("exhausted", "exhausted") if drawn else ("exhausted", "win")
    scene, panel = _Layer(), _Layer()
    # 보스(44·46칸)는 결과 판 뒤에 머리가 가려 두 사람을 판 양옆에 세운다(최종 검토 중요 2)
    left, right = RESULT_BOSS_X if them in game.edition.bosses else RESULT_X
    scene.figure(left, GROUND_Y, me, mine, _pose(game, me, mine), 1)
    scene.figure(right, GROUND_Y, them, theirs, _pose(game, them, theirs), -1)
    panel.dim(RESULT_ALPHA)
    saved = game.progress.tournament
    if won:
        panel.panel(50, 4, 124, 56 + RESULT_ROOM)
        _result_mark(panel, "victory_small", "stamp_approve", 50, 4, 124)
        panel.text(MIDDLE, 26 + RESULT_ROOM, f"{labels.stage_name(saved.stage - 1, saved.team_stages)} {labels.CLEARED}", 6)
        rival = labels.HIDDEN_RIVAL if saved.is_boss else _names(game, saved.opponent)   # 진화 장면 전에는 숨긴다
        panel.text(MIDDLE, 36 + RESULT_ROOM, f"{labels.NEXT_OPPONENT}: {rival}", 5, bold=False)
        panel.text(MIDDLE, 47 + RESULT_ROOM, _named(game, labels.RESULT_NEXT), 6, color=GOLD)
        return scene.done(), panel.done()
    rival = labels.fighter_name(game.edition.fighters[saved.opponent[0]])
    left = [f"{labels.RIVALS_LEFT}: {_names(game, saved.remaining)}"] if saved.beaten else []   # 다시 겨룰 상대
    hint = [labels.HINT_EASIER] if game.easier_level() is not None else []    # 보스에게 두 번 지면(2026-11-17)
    lines = game.menu_labels()
    x, w = (36, 152) if hint else (56, 112)                                     # 안내 글은 판보다 길어 판을 넓힌다
    panel.panel(x, 3, w, 64 + RESULT_ROOM + 8 * (len(left) + len(hint)) + 9 * (len(lines) - 3))
    _result_mark(panel, *(("draw_small", "stamp_hold") if drawn else ("defeat_small", "stamp_reject")), x, 3, w)
    panel.text(MIDDLE, 25 + RESULT_ROOM, f"{game.stage_name(saved)} · {labels.bout_with(rival, drawn=drawn, alone=saved.is_boss)}",
               5, bold=False)
    for index, line in enumerate(left + hint):
        panel.text(MIDDLE, 33 + RESULT_ROOM + 8 * index, line, 5, bold=False, color=GOLD)
    for index, line in enumerate(lines):
        here = index == game.menu_index
        panel.text(MIDDLE, 35 + RESULT_ROOM + 8 * (len(left) + len(hint)) + index * 9, f"▶ {line}" if here else line, 6,
                   color=GOLD if here else WHITE)
    panel.text(MIDDLE, 114, _named(game, labels.HINT_MENU), 5)
    return scene.done(), panel.done()


def _champion(game) -> tuple:
    scene, panel = _Layer(), _Layer()
    for x, y in _CONFETTI:
        scene.box(x, y, 2, 2, GOLD)
        scene.box(x - 1, y + 1, 4, 1, GOLD)
    for index, ident in enumerate(game.champion_team):
        scene.figure(80 + index * 32, GROUND_Y, ident, "win", _looped(game, ident, "win", WIN_TICKS, index * 3),
                     -1 if index == 2 else 1)
    panel.panel(52, 6, 120, 34)
    panel.text(MIDDLE, 8, labels.CHAMPION, 15, color=GOLD)
    panel.text(MIDDLE, 28, f"{labels.SUBTITLE} {game.edition.year}", 5)
    panel.text(MIDDLE, 114, _named(game, labels.TO_TITLE), 5)
    return scene.done(), panel.done()


# ── 안내 ──
def _unlocked(game) -> tuple:
    """첫 우승 뒤 한 번: 숨은 캐릭터(진화 보스 둘)가 연습에서 열렸다는 알림(진화 보스 설계 9절)."""
    scene, panel = _Layer(), _Layer()
    scene.dim(NOTICE_ALPHA)
    for index, ident in enumerate(game.edition.bosses):
        scene.figure(80 + index * 64, GROUND_Y, ident, "idle", _looped(game, ident, "idle", IDLE_TICKS, index * 3),
                     1 if index == 0 else -1)
    panel.panel(40, 8, 144, 34)
    panel.text(MIDDLE, 12, labels.UNLOCKED, 9, color=GOLD)
    panel.text(MIDDLE, 27, labels.UNLOCKED_HINT, 6)
    panel.text(MIDDLE, 114, _named(game, labels.TO_TITLE), 5)
    return scene.done(), panel.done()


def _notice(game) -> tuple:
    layer = _Layer()
    layer.dim(NOTICE_ALPHA)
    lines = _sentences(_named(game, game.notice))
    px = 6 if all(text_width(line, 6) <= 196 for line in lines) else 5
    height = 16 + 12 * len(lines)
    top = (VIEW_H - height) // 2
    layer.panel(12, top, VIEW_W - 24, height)
    for index, line in enumerate(lines):
        layer.text(MIDDLE, top + 8 + index * 12, line, px)
    return (layer.done(),)


# ── 멈춤 메뉴·기술표(장면 위) ──
def _paused(game) -> tuple:
    layer = _Layer()
    layer.dim(PAUSE_ALPHA)
    settings = game.settings_open                        # 설정(효과음 설계 4.2절): 머리글·안내만 바뀐다
    layer.text(MIDDLE, 26, labels.MENU_SETTINGS if settings else labels.MENU_TITLE, 12, outline=None)
    lines = game.menu_labels()
    # 네 줄까지는 A안 자리(48부터 14 간격). 연습 방은 무대 줄이 더해져 다섯 줄이라 42부터 안내 줄(104) 위에 들게 좁힌다
    top, step = (48, 14) if len(lines) <= 4 else (42, min(14, (104 - 11 - 42) // (len(lines) - 1)))
    for index, line in enumerate(lines):
        here = index == game.menu_index
        layer.text(MIDDLE, top + index * step, f"▶ {line}" if here else line, 9, color=GOLD if here else WHITE,
                   outline=None)
    layer.text(MIDDLE, 104, _named(game, labels.HINT_SETTINGS if settings else labels.MENU_HINT), 6, bold=False,
               outline=None)
    return (layer.done(),) + _keys_layers(game)


def _movelist(game) -> tuple:
    """기술표(2026-11-20 C안): 왼쪽 판은 목록(기본 조작·특수기·초필살기), 오른쪽 판은 고른 줄의 시범과 설명."""
    me = game.match.fighters[0].character
    rows = game.move_list()
    layer = _Layer()
    layer.dim(PAUSE_ALPHA)
    layer.panel(*LIST_PANEL)
    layer.text(10, 6, labels.MENU_MOVES, 8, "left", GOLD, outline=None)
    layer.text(90, 8, labels.MOVES_FACING, 5, "right", MUTED, bold=False, outline=None)
    layer.box(10, 18, 2, 7, me.accent)
    layer.text(15, 18, labels.fighter_name(me), 6, "left", outline=None)
    layer.box(6, 28, 86, 1, PLATE_LIGHT)
    step = LIST_STEP if len(rows) <= 4 else LIST_STEP_TIGHT
    for index in range(len(rows) + 1):
        top, here = LIST_TOP + index * step, index == game.movelist_cursor
        if here:
            layer.box(6, top - 2, 86, 13, PLATE_LIGHT)
            layer.box(6, top - 2, 1, 13, GOLD)
        if index == 0:
            color, ink, icon, title = FACE_BG_TOP, WHITE, "pad", labels.MOVES_BASICS
        else:
            entry = rows[index - 1]
            color, ink = KIND_COLORS["super" if entry.is_super else entry.family]
            icon, title = "bolt" if entry.is_super else entry.kind, entry.title
        layer.box(9, top, 9, 9, INK)
        layer.box(10, top + 1, 7, 7, color)
        layer.bitmap(_ICONS[icon], 10, top + 1, ink)
        layer.text(21, top + 1, title, 6, "left", GOLD if here else WHITE, outline=None)
    _keycap(layer, 10, 103, _move_cap(game, "up", "u"))
    _keycap(layer, 20, 103, _move_cap(game, "down", "d"))
    layer.text(32, 105, labels.MOVES_PICK, 5, "left", MUTED, bold=False, outline=None)
    layer.text(10, 114, _named(game, labels.MOVES_HINT), 5, "left", MUTED, bold=False, outline=None)
    layer.panel(*DETAIL_PANEL)
    if game.movelist_cursor == 0 or not rows:
        _movelist_basics(layer, me, game)
    else:
        _movelist_detail(layer, game, me, rows[game.movelist_cursor - 1])
    return (layer.done(),)


def _movelist_detail(layer, game, me, entry) -> None:
    """고른 기술: 시범 칸(대전 새 그림, 칸 밖은 자른다) → 딱지 → 이름 → 키 모양 커맨드 → 설명 두 줄 → 막는 법 딱지."""
    left, top, width, height = DEMO_BOX
    layer.box(left, top, width, height, DEEP)
    layer.box(left, DEMO_FEET_Y, width, 1, me.accent, 200)
    layer.box(left, DEMO_FEET_Y + 1, width, top + height - DEMO_FEET_Y - 1, FLOOR)
    shown = movelist.demo(game.edition, me, entry, game.movelist_clock, game.motion)
    low, high = left + DEMO_MARGIN, left + width - DEMO_MARGIN
    back, ahead = movelist.reach(me, entry)          # 멀리 달리는 기술(중기부 초필살기 97도트)도 칸 안에서 보이게
    start = max(low - back, min(DEMO_RUSH_X if entry.kind == "rush" else DEMO_X, high - ahead))
    feet = max(low, min(start + shown.x, high))       # 칸보다 멀리 가면 칸 끝에서 멈춘다(무대 끝처럼)
    layer.figure(feet, DEMO_FEET_Y, me.id, shown.anim, shown.frame, 1, glow=shown.glow, clip=DEMO_BOX, battle=True)
    for shot in shown.shots:
        layer.effect(start + shot.x, DEMO_FEET_Y - shot.y, shot.effect, shot.frame, 1, DEMO_BOX)
    if shown.caught:
        layer.text(feet, top + 2, hud.TEXT_CAUGHT, hud.CAUGHT_PX, "center", GOLD, outline=INK)   # 몸 위(안내 글과 떨어진다)
    if shown.note:
        layer.text(left + width - 3, top + 3, shown.note, 5, "right", GOLD if shown.caught else hud.GLOW,
                   bold=False, outline=None)
    x = DETAIL_X
    if entry.is_super:
        x += _chip(layer, x, CHIP_Y, "super", "bolt", labels.SUPER_NAME) + 2
    _chip(layer, x, CHIP_Y, entry.family, entry.kind, labels.KIND_NAMES[entry.kind])
    layer.text(DETAIL_X, NAME_Y, entry.title, 8, "left", GOLD if entry.is_super else WHITE, outline=None)
    _command(layer, DETAIL_X, KEYS_Y, entry.motion, entry.buttons)
    layer.text(DETAIL_X, TEXT_Y, entry.text, 5, "left", WHITE, bold=False, outline=None)
    if entry.guard_text:
        guard = next(tag for tag in entry.tags if tag in labels.GUARD_TEXT)
        layer.text(DETAIL_X, TEXT2_Y, entry.guard_text, 5, "left", TAG_COLORS[guard], bold=False, outline=None)
    elif entry.is_super:
        layer.text(DETAIL_X, TEXT2_Y, labels.SUPER_TEXT, 5, "left", GOLD, bold=False, outline=None)
    x = DETAIL_X
    for tag in entry.tags:
        x += _tag(layer, x, TAGS_Y, tag) + 3


def _movelist_basics(layer, me, game) -> None:
    """기본 조작: 공격 단추 넷(키·이름), 막기·달리기·빠지기·잡기, 강화판·이어 넣기·자세별 기본기."""
    layer.text(DETAIL_X, 7, labels.MOVES_BASICS, 8, "left", GOLD, outline=None)
    for index, button in enumerate(inputs.BUTTONS):
        x, y = DETAIL_X + index % 2 * 58, 21 + index // 2 * 12
        _keycap(layer, x, y, game.key_name(button))
        layer.text(x + 11, y + 1, labels.button_label(me.stance, button), 6, "left", outline=None)
    lines = ((labels.BASIC_BLOCK, ("l", "/", "dl")), (labels.BASIC_RUN, ("r", "r")),
             (labels.BASIC_RUN_JUMP, ("r", "r", "ur")), (labels.BASIC_BACK, ("l", "l")),
             (labels.BASIC_THROW, (labels.BASIC_NEAR, "r", "+", game.key_name("main_heavy"))))
    for index, (name, keys) in enumerate(lines):
        y = 47 + index * 10                               # 다섯 줄(키 9도트 + 1도트 틈), 강화판 줄(97) 위에서 끝난다
        layer.text(DETAIL_X, y + 1, name, 6, "left", outline=None)
        x = 132
        for key in keys:
            if key in ("/", "+"):
                layer.text(x + 1, y + 2, key, 5, "left", MUTED, bold=False, outline=None)
                x += 6
            elif key == labels.BASIC_NEAR:
                layer.text(x, y + 2, key, 5, "left", MUTED, bold=False, outline=None)
                x += text_width(key, 5) + 3
            else:
                x += _keycap(layer, x, y, key) + 1
    for y, (name, words) in zip((97, 104), ((labels.BASIC_EX, labels.BASIC_EX_TEXT),
                                           (labels.BASIC_LINK, labels.BASIC_LINK_TEXT))):
        layer.text(DETAIL_X, y, name, 5, "left", GOLD, bold=False, outline=None)
        layer.text(132, y, words, 5, "left", MUTED, bold=False, outline=None)
    layer.text(DETAIL_X, 111, labels.BASIC_POSTURES, 5, "left", MUTED, bold=False, outline=None)


def _named(game, template: str) -> str:
    """문구 틀을 지금 키 이름으로(game.progress.keys, 없으면 기본 배치: 시험·체험판의 대역 game도 그린다)."""
    keys = getattr(getattr(game, "progress", None), "keys", keymap.DEFAULT)
    return keymap.fill(template, keys)


def _move_cap(game, action: str, arrow: str) -> str:
    """기술표 고르기 키: 이동 키가 방향키 그대로면 화살표 그림, 바꿨으면 그 키 이름(조작키 바꾸기)."""
    default = dict(keymap.DEFAULT)[action]
    return arrow if keymap.key_of(game.progress.keys, action) == default else game.key_name(action)


# ── 조작키 화면(조작키 바꾸기 설계 2026-11-27 4절): 제목·멈춤 설정 위 ──
KEYS_PANEL = (20, 12, 184, 104)                    # 판(x, y, w, h)
KEYS_ROWS = (30, 43, 56, 69, 84)                   # 동작 네 줄과 기본값·돌아가기 줄의 y
KEYS_COLUMNS = ((28, 74), (116, 162))              # (이름 x, 키 칸 x) 왼쪽·오른쪽 열
KEY_CELL, KEY_BLINK = (20, 10), 30                 # 키 칸 크기, 기다리는 칸 `?` 깜빡임(틱)


def _keys_layers(game) -> tuple:
    if not getattr(game, "keys_open", False):
        return ()
    layer = _Layer()
    layer.dim(CONFIRM_ALPHA)
    layer.panel(*KEYS_PANEL)
    left, top, width, _ = KEYS_PANEL
    layer.text(left + width // 2, top + 5, labels.KEYS_TITLE, 7, color=GOLD)
    for index, action in enumerate(keymap.ACTIONS):
        row, column = divmod(index, 2)
        name_x, cell_x = KEYS_COLUMNS[column]
        y = KEYS_ROWS[row]
        here = index == game.key_cursor
        layer.text(name_x, y + 1, labels.KEY_ACTION_NAMES[action], 6, "left", GOLD if here else WHITE)
        layer.box(cell_x, y, *KEY_CELL, INK)
        waiting = game.binding == action
        if not waiting:
            layer.text(cell_x + KEY_CELL[0] // 2, y + 2, game.key_name(action), 6)
        elif game.clock // KEY_BLINK % 2 == 0:
            layer.text(cell_x + KEY_CELL[0] // 2, y + 2, "?", 6, color=GOLD)
        if here:
            layer.frame(name_x - 3, y - 2, cell_x + KEY_CELL[0] + 3 - (name_x - 3), KEY_CELL[1] + 4, GOLD)
    for index, (words, (name_x, cell_x)) in enumerate(zip((labels.KEY_DEFAULTS, labels.MENU_BACK), KEYS_COLUMNS)):
        here = game.key_cursor == len(keymap.ACTIONS) + index
        middle = (name_x + cell_x + KEY_CELL[0]) // 2
        layer.text(middle, KEYS_ROWS[4], words, 6, color=GOLD if here else WHITE)
        if here:
            layer.frame(name_x - 3, KEYS_ROWS[4] - 3, cell_x + KEY_CELL[0] + 3 - (name_x - 3), KEY_CELL[1] + 4, GOLD)
    if game.binding is not None:
        hint = labels.KEYS_REFUSED if game.clock < game.key_refused_until else labels.KEYS_WAITING
    else:
        hint = labels.KEYS_HINT_SCREEN
    layer.text(left + width // 2, top + 89, hint, 5, color=GOLD if game.binding is not None else WHITE)
    return (layer.done(),)


def _keycap(layer, x: int, y: int, glyph: str) -> int:
    """9×9 키: 화살표(_ARROWS)는 5×5 도트 그림, 그 밖에는 5도트 글자(Z·X·A·S). 폭을 돌려준다."""
    layer.box(x, y, 9, 9, INK)
    layer.box(x + 1, y + 1, 7, 7, PLATE_LIGHT)
    layer.box(x + 1, y + 7, 7, 1, FACE_BG)
    if glyph in _ARROWS:
        layer.bitmap(_ARROWS[glyph], x + 2, y + 2, WHITE)
    else:
        layer.text(x + 5, y + 2, "Sp" if glyph == "Space" else glyph, 5, "center", WHITE, outline=None)
    return 9


def _command(layer, x: int, y: int, motion: str, words: str) -> None:
    """키 모양 커맨드: 키 사이 1도트. 초필살기는 ↓↘→ ×2. 뒤에 + 와 단추 칸(words: 약·강, 약, 강, 단추)."""
    for glyph in _MOTION_KEYS[motion]:
        _keycap(layer, x, y, glyph)
        x += 10
    if motion == "super":
        layer.text(x, y + 2, labels.TIMES_TWO, 6, "left", GOLD, outline=None)       # 키 줄 가운데 높이
        x += text_width(labels.TIMES_TWO, 6) + 2
    layer.text(x + 1, y + 2, "+", 5, "left", MUTED, bold=False, outline=None)
    x += 6
    width = text_width(words, 5) + 4
    layer.box(x, y, width, 9, INK)
    layer.box(x + 1, y + 1, width - 2, 7, FACE_BG_TOP)
    layer.text(x + 2, y + 2, words, 5, "left", WHITE, bold=False, outline=None)


def _chip(layer, x: int, y: int, family: str, icon: str, words: str) -> int:
    """종류 딱지(높이 9): 종류 색 바탕에 7×7 아이콘과 5도트 글. 폭을 돌려준다."""
    color, ink = KIND_COLORS[family]
    width = text_width(words, 5) + 13
    layer.box(x, y, width, 9, INK)
    layer.box(x + 1, y + 1, width - 2, 7, color)
    layer.bitmap(_ICONS[icon], x + 1, y + 1, ink)
    layer.text(x + 10, y + 2, words, 5, "left", ink, bold=False, outline=None)
    return width


def _tag(layer, x: int, y: int, words: str) -> int:
    """막는 법 딱지(높이 9): 딱지 색 1도트 테·어두운 안·딱지 색 글. 폭을 돌려준다."""
    color = TAG_COLORS[words]
    width = text_width(words, 5) + 5
    layer.box(x, y, width, 9, color)
    layer.box(x + 1, y + 1, width - 2, 7, DEEP)
    layer.text(x + 2, y + 2, words, 5, "left", color, bold=False, outline=None)
    return width


# ── 진화 장면 ──
def backdrop_arena(game) -> str | None:
    """메뉴 화면 바닥의 무대: 진화 장면은 보스전 무대(지금 회전), 그 밖은 메뉴 무대."""
    if game.edition is None:
        return None
    return game.arena if game.mode == "evolve" else game.edition.menu_arena


def evolve_band(edition, ident: str) -> str:
    """이름 띠: `중간 보스 · 재경부 · 진화`(최종 보스는 `최종 보스 · …`, 대진 이름의 '예산 심의'는 대진 소개에만)."""
    order = tuple(edition.bosses).index(ident)
    stage = labels.BOSS_STAGES[min(order, len(labels.BOSS_STAGES) - 1)].split(" · ")[0]
    return f"{stage} · {labels.fighter_name(edition.bosses[ident])}"


def _ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def _evolve_art(character, alpha: int = 255, pop: float = 1.0, rise: float = 0.0) -> tuple:
    """일러스트 상자(발바닥 EVOLVE_FEET, 화면 가운데). pop은 발바닥을 축으로 키우는 배율."""
    width, height = (size * EVOLVE_ZOOM / ART_PX_PER_DOT * pop for size in character.art_size)
    return MIDDLE - width / 2, EVOLVE_FEET - height + rise, width, height


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _evolve_before(art: "_Layer", clock: int, phase: str, base, boss, ident: str) -> None:
    """번쩍 앞(손질 다섯 7.2): 보통 모습이 떠오름 → 기운 동안 점점 잦게 1도트 떨림·반짝이가 몸으로 모임 → 그림자 단계에서
    같은 그림의 한 색 그림자로 겹쳐 바뀜 → 변함 단계에서 원래 그림자가 보스 그림자로 겹쳐 넘어가며 EVOLVE_POP배로 커짐 →
    번쩍 동안 보스 그림자(가장 밝을 때 진화 일러스트로 바뀐다)."""
    aura_from, shadow_from, morph_from = (evolution.part_start(name) for name in ("aura", "shadow", "morph"))
    flash_from = evolution.part_start("flash")
    period = max(2, 8 - (clock - aura_from) // 15)            # 떨림: 기운이 차오를수록 잦게(틱 식, 난수 없음)
    shake = 1 if clock >= aura_from and (clock // period) % 2 else 0
    box = _evolve_art(base, rise=6 * (1 - _ease(clock / 30)))
    box = (box[0] + shake, *box[1:])
    if phase in ("normal", "aura"):
        art.picture(box, f"art:{base.id}", alpha=round(255 * _ease(clock / 20)))
    elif phase == "shadow":
        dark = _clamp01((clock - shadow_from) / (morph_from - shadow_from))
        art.picture(box, f"art:{base.id}", shade=EVOLVE_SHADE)
        art.picture(box, f"art:{base.id}", alpha=round(255 * (1 - dark)))
    else:                                                      # morph·flash: 원래 그림자 → 보스 그림자
        turn = _clamp01((clock - morph_from) / (flash_from - morph_from))
        grown = _evolve_art(boss, pop=1 + (EVOLVE_POP - 1) * _ease(turn))
        grown = (grown[0] + shake, *grown[1:])
        if turn < 1:
            art.picture(box, f"art:{base.id}", alpha=round(255 * (1 - turn)), shade=EVOLVE_SHADE)
        art.picture(grown, f"art:{ident}", alpha=max(1, round(255 * turn)), shade=EVOLVE_SHADE)
    gather = (clock - aura_from) / (shadow_from - aura_from)
    if 0 <= gather <= 1:                                       # 기운: 반짝이가 가운데로 모인다
        target_x, target_y = MIDDLE, box[1] + box[3] * 0.4
        for start_x, start_y in EVOLVE_GATHER:
            x = start_x + (target_x - start_x) * _ease(gather)
            y = start_y + (target_y - start_y) * _ease(gather)
            size = 10 - 4 * gather
            art.picture((x - size / 2, y - size / 2, size, size), "sparkle")


def _evolve(game) -> tuple:
    """진화 장면(evolution 시간표): 흐린 보스전 무대 위 대표색 빛기둥과 일러스트, 번쩍, 이름 띠와 한마디."""
    edition, ident = game.edition, game.evolving
    boss, base = edition.bosses[ident], edition.characters[edition.boss_bases[ident]]
    clock = evolution.view_clock(game.clock, game.motion)
    phase = evolution.part(clock)
    evolved = phase in ("boss", "band", "line")
    back, art, flash, front = _Layer(), _Layer(), _Layer(), _Layer()
    aura = _clamp01((clock - evolution.part_start("aura")) / (evolution.part_start("shadow") - evolution.part_start("aura")))
    back.dim(round(EVOLVE_DIM + (EVOLVE_DIM_DEEP - EVOLVE_DIM) * aura))
    accent = boss.accent if evolved else _mix(base.accent, boss.accent, aura)    # 기운 동안 보스 대표색으로 넘어간다
    for width, alpha in EVOLVE_GLOW:
        back.box(MIDDLE - width // 2, 0, width, EVOLVE_BAND[0], accent, alpha)
    if not evolved:
        _evolve_before(art, clock, phase, base, boss, ident)
    else:
        start = evolution.part_start("boss")
        burst = (clock - start) / 45
        if burst < 1:                                            # 진화 순간의 빛 퍼짐(오프닝 그림 burst)
            size = 60 + 140 * _ease(burst)
            back.picture((MIDDLE - size / 2, 52 - size / 2, size, size), "burst",
                         alpha=round(255 * (1 - burst)), angle=clock * 2)
        box = _evolve_art(boss, pop=1 + (EVOLVE_POP - 1) * (1 - _ease((clock - start) / 12)))
        art.picture(box, f"art:{ident}")
        if clock >= start + 15:
            x, y, w, h = box
            for spot_x, spot_y, phase_shift in EVOLVE_TWINKLE:
                size = 7 + 3 * math.sin((clock + phase_shift * 5) / 6)
                art.picture((x + w * spot_x - size / 2, y + h * spot_y - size / 2, size, size), "sparkle")
    alpha = evolution.flash(clock)
    if alpha:
        flash.box(0, 0, VIEW_W, VIEW_H, WHITE, alpha)
    if phase in ("band", "line"):
        top, height = EVOLVE_BAND
        width = max(2, round(VIEW_W * _ease((clock - evolution.part_start("band")) / 8)))
        left = (VIEW_W - width) // 2
        front.box(left, top, width, height, DIM, 220)
        front.box(left, top, width, 1, GOLD)
        front.box(left, top + height - 1, width, 1, GOLD)
        front.text(MIDDLE, top + 3, evolve_band(edition, ident), EVOLVE_BAND_PX)
    if phase == "line":
        line = edition.boss_lines[ident]
        shown = min(len(line), (clock - evolution.part_start("line")) // 2 + 1)    # 한 글자씩(2틱마다)
        front.text(MIDDLE, EVOLVE_LINE_Y, line[:shown], EVOLVE_LINE_PX)
    return back.done(), art.done(), flash.done(), front.done()


# ── 엔딩 모음·엔딩(엔딩 설계 7.3·7.5) ──
GALLERY_X = MIDDLE - (PICK_COLUMNS * (CELL + GAP) - GAP) // 2         # 얼굴 칸 5×4를 화면 가운데에(팀 짜기와 같은 칸)
GALLERY_Y, GALLERY_BAND_Y = 30, 109                                  # 칸 위 끝, 아래 띠(약칭 · 함께한 부처)


def _gallery_seat(cell: int) -> tuple:
    return (GALLERY_X + cell % PICK_COLUMNS * (CELL + GAP), GALLERY_Y + cell // PICK_COLUMNS * (CELL + GAP))


def _endings(game) -> tuple:
    """엔딩 모음: 위 제목 판(엔딩 모음, 본 엔딩 n/20), 얼굴 칸 5×4(본 칸은 얼굴, 아니면 `?`), 커서, 아래 띠, 안내."""
    board, marks = _Layer(), _Layer()
    board.dim(PICK_ALPHA)
    entries, seen = game.gallery_entries(), game.seen_endings()
    count = f"{labels.ENDINGS_SEEN} {len(seen)}/{len(entries)}"
    board.centered_panel(2, max(96, text_width(labels.TITLE_ENDINGS, 9) + 16, text_width(count, 6) + 16), 24)
    board.text(MIDDLE, 4, labels.TITLE_ENDINGS, 9, color=GOLD)
    board.text(MIDDLE, 15, count, 6)
    for cell, ident in enumerate(entries):
        x, y = _gallery_seat(cell)
        board.box(x - 1, y - 1, CELL + 2, CELL + 2, INK)
        if ident in seen:
            board.face(x, y, ident)
        else:
            board.empty(x, y)
    x, y = _gallery_seat(game.gallery_cursor)
    marks.frame(x - 2, y - 2, CELL + 4, CELL + 4, GOLD)
    marks.frame(x - 3, y - 3, CELL + 6, CELL + 6, GOLD, GLOW_ALPHA)
    ident = entries[game.gallery_cursor]
    if ident in seen:
        names, partner = game.ending.names, game.ending.captains[ident].partner
        line = f"{names[ident][0]} · {labels.ENDING_PARTNER}: {names[partner][0]}"
    else:
        line = labels.ENDING_UNSEEN
    width = text_width(line, 6) + 12
    marks.box(MIDDLE - width // 2, GALLERY_BAND_Y, width, 9, DIM, NAME_BAND_ALPHA)
    marks.text(MIDDLE, GALLERY_BAND_Y + 1, line, 6)
    marks.text(MIDDLE, HINT_Y, _named(game, labels.GALLERY_HINT), 5)
    return board.done(), marks.done()


def _ending(game) -> tuple:
    """엔딩 화면에서 screens가 내는 것은 건너뛰기 안내와 Esc 확인 창이다(장면은 ending_scenes가 낸다). 확인 창은 '새 대회'
    확인과 같은 모양이고(손질 다섯 설계 10절), 묻는 동안 안내는 감춘다."""
    if getattr(game, "ending_asking", False):
        ask = _Layer()
        ask.dim(CONFIRM_ALPHA)
        ask.centered_panel(42, max(144, text_width(labels.ENDING_ASK, 6) + 16), 40)
        ask.text(MIDDLE, 48, labels.ENDING_ASK, 6)
        for index, (word, x) in enumerate(((labels.ENDING_KEEP, MIDDLE - 30), (labels.ENDING_LEAVE, MIDDLE + 30))):
            here = index == game.menu_index
            ask.text(x, 64, f"▶ {word}" if here else word, 7, color=GOLD if here else WHITE)
        return (ask.done(),)
    if not game.skip_hint:
        return ()
    layer = _Layer()
    layer.text(VIEW_W - 4, HINT_Y, labels.ENDING_SKIP_TEXT, 5, "right")
    return (layer.done(),)


def _prologue(game) -> tuple:
    """첫판 이야기 화면에서 screens가 내는 것은 건너뛰기 안내뿐이다(장면은 prologue_scenes가 낸다, 설계 6.3)."""
    if not game.skip_hint:
        return ()
    layer = _Layer()
    layer.text(VIEW_W - 4, HINT_Y, _named(game, labels.PROLOGUE_SKIP_TEXT), 5, "right")
    return (layer.done(),)


_SCREENS = {"title": _title, "confirm_new": _confirm_new, "pick": _pick, "versus": _versus, "result": _result,
            "champion": _champion, "notice": _notice, "paused": _paused, "movelist": _movelist,
            "unlocked": _unlocked, "evolve": _evolve, "endings": _endings, "ending": _ending,
            "prologue": _prologue}
