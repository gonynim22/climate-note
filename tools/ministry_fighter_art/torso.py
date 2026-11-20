"""그림 한 장(RGBA 배열)에서 몸통 x를 잰다. Qt 없이 numpy·scipy만 쓴다(Codex 쪽 조립 도구도 같이 쓴다).

몸통은 '얼굴(가장 큰 피부색 덩어리) 가운데 줄부터 얼굴 아래 얼굴 키 두 배까지'에서 몸통 색 화소 열의 중앙값이다.
몸통 색은 그 시트의 대기 자세에서 뽑는다: 얼굴 바로 아래 얼굴 키만큼의 가슴 줄, 얼굴 가로 범위 안(소품을 옆으로
든 손은 빠진다)에서 피부·테두리 아닌 가장 많은 색을 고르고, 그 색과 같은 색조의 가슴 색(겉옷의 밝고 어두운 면)을
더한다. 무채색(검은·흰·회색 옷)이면 비슷한 밝기의 무채색을 더한다. 흰 줄·명찰·끈처럼 가슴에 있지만 운동화나
바지에도 쓰이는 색이 섞이면 팔다리가 몸 띠에 들어올 때 몸통이 끌려가서(2026-11-18 기후부로 잼), 개수로 채우지
않고 색조로 묶는다. 테두리 색(투명과 맞닿은 화소에 가장 많은 어두운 색)은 몸 어디에나 있어 뺀다.
피부색 얼굴이 없으면(성평등부 정령) 불투명 범위 높이의 35~65% 줄, 가로 가운데 30% 열을 쓴다.
"""
import colorsys
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

OPAQUE = 200                             # 시험판과 같은 불투명 기준(시트는 0·255뿐이다)
MIN_PIXELS = 4                           # 몸통 화소가 이보다 적으면 모른다
MAX_COLORS = 6
HUE_TOL = 0.06                           # 같은 색조로 묶는 색상 차이(한 바퀴 = 1, 약 22도)
SAT_TOL = 0.35                           # 같은 색조로 묶는 채도 차이
GREY_SAT = 0.15                          # 채도가 이 아래면 무채색
GREY_VALUE_TOL = 0.25                    # 무채색끼리 묶는 밝기 차이
NO_FACE_ROWS = (0.35, 0.65)              # 얼굴이 없을 때 쓰는 줄(불투명 범위 높이의 몫)
NO_FACE_COLS = (0.35, 0.65)              # 얼굴이 없을 때 색을 뽑는 열(불투명 범위 너비의 몫)
OUTLINE_LUMA = 64                        # 투명과 맞닿은 화소에 가장 많은 색이 이보다 어두우면 테두리로 본다


def _channels(px: np.ndarray):
    return (px[:, :, i].astype(np.int16) for i in range(4))


def skin(r, g, b):
    return (r > 190) & (g > 105) & (g < 235) & (b > 70) & (b < 200) & (r - g > 24) & (g - b > 8) & (r - b > 60)


def largest_skin_box(px: np.ndarray) -> tuple[int, int, int, int] | None:
    """옛 얼굴 규칙: 가장 큰 피부색 덩어리(3×3 넘게). 기후부 손 규칙(hd_align.TORSO)만 쓴다 — 승인·구운 기후부
    시트가 이 규칙으로 맞춰져 있어 바꾸면 기후부가 옮겨진다."""
    r, g, b, a = _channels(px)
    labels, _count = ndimage.label((a >= OPAQUE) & skin(r, g, b))
    best = None
    for number, box in enumerate(ndimage.find_objects(labels), 1):
        if box is None:
            continue
        area = int((labels[box] == number).sum())
        x0, y0, x1, y1 = box[1].start, box[0].start, box[1].stop, box[0].stop
        if area > 4 and y1 - y0 > 2 and x1 - x0 > 2 and (best is None or area > best[0]):
            best = (area, (x0, y0, x1, y1))
    return best[1] if best else None


FACE_SIDE = 20                           # 얼굴 덩어리 가로·세로 최소 = 그림 키 ÷ 이 값(3 이상)
FACE_TOP = 0.45                          # 얼굴 덩어리 가운데 줄이 실루엣 위쪽 이 몫 안에 있어야 한다


def face_box(px: np.ndarray) -> tuple[int, int, int, int] | None:
    """얼굴: 실루엣 위쪽 FACE_TOP 안에 가운데가 있는 피부색 덩어리 가운데 가장 큰 것의 (x0, y0, x1, y1).

    가장 큰 덩어리만 고르면 3배 그림에서는 베이지 바지·맨팔을 얼굴로 잡는다(최종 검토 C1, 2026-11-18).
    가로·세로가 그림 키의 1/FACE_SIDE(3 이상) 이상이어야 한다(작은 점 제외). 없으면 None(성평등부 정령처럼
    피부색 얼굴이 없는 그림). 끝은 포함하지 않는다.
    """
    r, g, b, a = _channels(px)
    solid = a >= OPAQUE
    rows = np.flatnonzero(solid.any(axis=1))
    if not rows.size:
        return None
    height = int(rows[-1] + 1 - rows[0])
    side, limit = max(3, round(height / FACE_SIDE)), rows[0] + FACE_TOP * height
    labels, _count = ndimage.label(solid & skin(r, g, b))
    best = None
    for number, box in enumerate(ndimage.find_objects(labels), 1):
        if box is None:
            continue
        x0, y0, x1, y1 = box[1].start, box[0].start, box[1].stop, box[0].stop
        area = int((labels[box] == number).sum())
        if (area > 4 and y1 - y0 >= side and x1 - x0 >= side and (y0 + y1) / 2 <= limit
                and (best is None or area > best[0])):
            best = (area, (x0, y0, x1, y1))
    return best[1] if best else None


def _span(filled: np.ndarray, share: tuple[float, float]) -> slice:
    where = np.flatnonzero(filled)
    if not where.size:
        return slice(0, 0)
    start, length = int(where[0]), int(where[-1]) + 1 - int(where[0])
    return slice(start + round(length * share[0]), start + round(length * share[1]))


def body_rows(px: np.ndarray, box: tuple | None = None) -> slice:
    """몸통을 보는 줄. 얼굴이 있으면 얼굴 가운데 줄 ~ 얼굴 아래 얼굴 키 두 배, 없으면 불투명 높이의 35~65%."""
    box = face_box(px) if box is None else box
    if box:
        _x0, y0, _x1, y1 = box
        return slice((y0 + y1 + 1) // 2, y1 + (y1 - y0) * 2)
    return _span((px[:, :, 3] >= OPAQUE).any(axis=1), NO_FACE_ROWS)


def _keys(px: np.ndarray) -> np.ndarray:
    rgb = px[:, :, :3].astype(np.int32)
    return (rgb[:, :, 0] << 16) | (rgb[:, :, 1] << 8) | rgb[:, :, 2]


def outline_key(px: np.ndarray) -> int | None:
    """테두리 색(투명과 위아래·옆으로 맞닿은 불투명 화소에 가장 많은 색)의 키. 밝으면(테두리 없는 그림) None."""
    solid = px[:, :, 3] >= OPAQUE
    padded = np.pad(solid, 1)
    edge = solid & ~(padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:])
    keys = _keys(px)[edge]
    if not keys.size:
        return None
    values, counts = np.unique(keys, return_counts=True)
    key = int(values[np.argmax(counts)])
    r, g, b = (key >> 16) & 255, (key >> 8) & 255, key & 255
    return key if 0.299 * r + 0.587 * g + 0.114 * b < OUTLINE_LUMA else None


def sample_colors(idle: np.ndarray) -> np.ndarray:
    """대기 자세의 몸통 색 (k, 3) uint8, 많은 색부터. 뽑을 화소가 없으면 (0, 3)."""
    box = face_box(idle)
    if box:
        x0, y0, x1, y1 = box
        rows, cols = slice(y1, y1 + (y1 - y0)), slice(x0, x1)
    else:
        rows = body_rows(idle, box)
        cols = _span((idle[:, :, 3] >= OPAQUE).any(axis=0), NO_FACE_COLS)
    window = idle[rows, cols]
    r, g, b, a = _channels(window)
    keys = _keys(window)[(a >= OPAQUE) & ~skin(r, g, b)]
    outline = outline_key(idle)
    if outline is not None:
        keys = keys[keys != outline]
    if not keys.size:
        return np.zeros((0, 3), np.uint8)
    values, counts = np.unique(keys, return_counts=True)
    order = np.argsort(-counts, kind="stable")
    top = _hsv(int(values[order[0]]))
    chosen = [int(values[index]) for index in order if _same_family(top, _hsv(int(values[index])))]
    return np.array([[(k >> 16) & 255, (k >> 8) & 255, k & 255] for k in chosen[:MAX_COLORS]], np.uint8)


def _hsv(key: int) -> tuple[float, float, float]:
    return colorsys.rgb_to_hsv(((key >> 16) & 255) / 255, ((key >> 8) & 255) / 255, (key & 255) / 255)


def _same_family(top: tuple[float, float, float], other: tuple[float, float, float]) -> bool:
    """other가 top(가슴에 가장 많은 색)과 같은 몸통 색 묶음인가. top 자신은 늘 참."""
    (h0, s0, v0), (h, s, v) = top, other
    if s0 <= GREY_SAT:
        return s <= GREY_SAT and abs(v - v0) <= GREY_VALUE_TOL
    hue = min(abs(h - h0), 1 - abs(h - h0))
    return s > GREY_SAT and hue <= HUE_TOL and abs(s - s0) <= SAT_TOL


def torso_x(px: np.ndarray, colors: np.ndarray) -> float | None:
    """그림의 몸통 x: body_rows 안에서 colors 화소 열의 중앙값. MIN_PIXELS보다 적으면 None."""
    if not len(colors):
        return None
    wanted = (colors[:, 0].astype(np.int32) << 16) | (colors[:, 1].astype(np.int32) << 8) | colors[:, 2]
    mask = (px[:, :, 3] >= OPAQUE) & np.isin(_keys(px), wanted)
    rows = body_rows(px)
    keep = np.zeros(mask.shape[0], bool)
    keep[rows] = True
    mask &= keep[:, None]
    xs = np.nonzero(mask)[1]
    return float(np.median(xs)) if xs.size >= MIN_PIXELS else None


# ── 손으로 적은 몸통 색 규칙(덮어쓰기). 준비물·조립(hd_pilot)과 굽기(hd_align)가 함께 쓴다 ──
def climate_jacket(r, g, b):
    """기후부 청록 겉옷(기후부 시험판 build_pilot.py torso_center와 같은 색 범위)."""
    return (g > r * 1.3) & (g > b * .95) & (b > g * .65) & (r < 140) & (g > 45)


def ocean_sweater(r, g, b):
    """해수부 크림·황갈 스웨터(채도 0.12~0.40, 노랑 쪽 주황). 흰 수염(무채색)과 피부는 뺀다(2026-11-18).
    흰 수염이 가슴 줄을 덮어 색 뽑기가 수염을 골랐고, 수염은 머리를 따라 움직여 몸통이 틀어졌다."""
    return ((r >= g) & (g >= b) & (r >= 178) & (r - b >= 0.12 * r) & (r - b <= 0.40 * r)
            & (g - b >= 0.36 * (r - b)) & ~skin(r, g, b))


COLOR_RULES = {"climate": climate_jacket, "ocean": ocean_sweater}
FACE_RULES = {"climate": largest_skin_box}   # 덮어쓰기의 얼굴 규칙(없으면 face_box). 기후부는 승인 시트 그대로


def rule_x(px: np.ndarray, rule, face=face_box) -> float | None:
    """색 규칙 rule의 몸통 x. 얼굴이 있으면 얼굴 가운데 줄부터 얼굴 아래 얼굴 키 두 배까지만 본다."""
    r, g, b, a = _channels(px)
    mask = (a >= OPAQUE) & rule(r, g, b)
    box = face(px)
    if box:
        _x0, y0, _x1, y1 = box
        mask[:(y0 + y1 + 1) // 2] = False
        mask[y1 + (y1 - y0) * 2:] = False
    xs = np.nonzero(mask)[1]
    return float(np.median(xs)) if xs.size >= MIN_PIXELS else None


def torso_rule(character: str, idle: np.ndarray | None):
    """칸 하나(RGBA)의 몸통 x를 재는 함수. COLOR_RULES에 있으면 그 규칙, 없으면 idle에서 뽑은 색(sample_colors)."""
    if character in COLOR_RULES:
        rule, face = COLOR_RULES[character], FACE_RULES.get(character, face_box)
        return lambda px: rule_x(px, rule, face)
    colors = sample_colors(idle) if idle is not None else np.zeros((0, 3), np.uint8)
    return lambda px: torso_x(px, colors)


# ── 대기를 다시 그린 캐릭터(2026-11-20 '다른 캐릭터도'): 새 그림 시트의 몸통 색을 옛 대기에서 뽑아 둔 그대로 쓴다 ──
# 새 대기에서 다시 뽑으면 가슴 색이 바뀌어 굽기가 모든 자세를 최대 8칸 옮겼다. 옛 도트 시트에는 쓰지 않는다.
FINE_COLORS_FILE = Path(__file__).with_name("torso_fine_colors.json")
FINE_COLORS: dict[str, list[list[int]]] = (json.loads(FINE_COLORS_FILE.read_text(encoding="utf-8"))
                                           if FINE_COLORS_FILE.is_file() else {})


def fine_torso_rule(character: str, idle: np.ndarray | None):
    """새 그림(128) 시트 칸의 몸통 x를 재는 함수. FINE_COLORS에 있으면 그 색, 없으면 torso_rule(손 규칙·idle 색)."""
    if character not in COLOR_RULES and character in FINE_COLORS:
        colors = np.array(FINE_COLORS[character], np.uint8)
        return lambda px: torso_x(px, colors)
    return torso_rule(character, idle)
