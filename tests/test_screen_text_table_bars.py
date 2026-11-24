"""표의 행만 고른 영역에서 모델이 '|'로 읽은 표 세로선을 판독에서 뺀다(engine._table_bars). 진짜 '|'는 남긴다.

시험 그림은 평가 자료에서 잘라 온 실제 화면의 회색 값이다(SLICES, 출처는 항목마다 적었다. output/screen_text_lab 의 실행 자료).
글자 픽셀 문턱(가장 진한 값의 0.3배)과 능선 대비(16)는 그림의 진하기에 달려 있어 그린 그림으로는 실제와 다른 이유로 통과한다.
"""
import base64
import zlib

import numpy as np
import pytest
from PySide6.QtGui import QColor, QFont, QImage, QPainter

import screen_text.engine as engine
from screen_text.engine import DET_MARGIN, OcrEngine, add_margin, load_charset, model_dir, rgb_from_buffer

# 실제 화면 조각: 이름 → (높이, 폭, zlib+base64 회색 값, 출처 "자료:사례 행 열")
SLICES = {
    "table_row": (15, 46, (
        "eNr7/x8ILun8JwBuKyPY9FP9sGgFhPGlp/8nftXvvv//f7zn//8/64unfnla8hmv6iNxk37+P9kLZv++cb3sEz7Vu8vebGv7ebLv"
        "/93yxuru9h2leFVP2/7/e/XTk/3///9YVrP5+/OShy/wqD4y4eeZjh8g1Rvn/z8391lcx7o/eNx9eeG6L/9PTvj/f/Gy/5frn5Z/"
        "JhzeINXPW2Y0nX9OlOrpUMbzqq+EVZ/bAFM95Q9h1X9+Qxl/f1CUTgAfc3JD"
    ), "web:law-p003-z100-block0 행 0~14 열 90~135"),
    "digit_row": (12, 180, (
        "eNrdlWtLwlAYxz9Cb3vb9wj6HkF9gr5CUC9KQmyui1lpL8ooR9mdorxQaUEEGVY0yoowL2OpkKJjezh51ljnuB2pd9lAHvhfzn7I"
        "sw2hH18dJXu9M2uvB3rZZ3WlmVash13rPkG/u/4qc1Fp/N4RgmyNxVzMIVTPwleOZtbUb5Virmc00mlmxj0LsxHXad4qTGYt0f+C"
        "kjOeS7S6Ml60Zz4/WNwo8ysB0HM0sz+GTJVkzvBRrkY4zcyNnoXZiOOhCJsDJeb/DNwLTIuPkwWnshG2ZQZfUuRjIdX5hnM0c8YR"
        "AVMlmfMXyphEOE3MjZ6F2ThIH9chVEWtmJWRvDx674bjVcZuwHJcCIPnCucoZi0RjCqmSu3Gq5dyaGbcszAbcX3sTAhBrRWzOpqT"
        "HCIHMYHBfHqE1o5gKoVzFHNa3I6qpko/gwWvTDg0M+5ZmI2D9CGsA//ccjd8N3fed2dVOLFnfjpTbxPBmlPCOYo5tT3s+lZJ5kgY"
        "uAfCoZlxT7bsxldcH9FDcKdZzBDv85UfeE5E+9Oeii2zNuce3qrOTu0iPUft88egq26qJHNqcmmedJr2GfcszyCOS0MyHvLCnr/e"
        "Lu9nMO6oSvDPviltwfwJWTrEPg=="
    ), "web:law-p003-z80-block1 행 0~11 열 520~699"),
    "tight_menu": (20, 68, (
        "eNq9lN9LwlAUx/8oCxMVkn6RLaJAjCgiIrCSIAL7QT0V9ItGD+aTSfQUPRhkYPQSRregn6wowQILs5orW2ue5+6uuzJjznrp+3Dv"
        "2Xb3uTvne+4AFH0cp6FIAsrQMJ6AXynp2CXz86pn5lDGwbmFo8/OzmnEr7BUW9q33VgxytgxD7KzdZ5sWUa3D19euVUhFKnhVEaq"
        "PoTHFyZQglGQPOoj+SI02raPEABnu1cZ+/YXZcVyj2jAEPBXfo341KvlrqwybbjeVQayPpL7A1JphsgEAaT+YBFD8gZoTZ+cflzP"
        "ZMMmlGG89sUow8Erm9viCsNkwsRTBzM3ZJ4U9RkCj5Vy+nkiksNnp/kE4K1jkXgb5pWG+Nhj1+5A39uvEZNWJJuj6uEpGcZa0pr+"
        "AEHOzzleNvCFSvIuJmqiwNxoe0xkVFapeogX2NAbupG/KQXrdi4BxYxwPtuYLiM9WOGaZsebLfOi0iVLVVE8slb4wWjMt16zHkPq"
        "nRBJkHCxeNy2EndykZ8Mo1ySdSfatpAzumfOmCF522/Jzge1odLnVmSodbr1yC7YLC53a2V9WMekwv9D4Kn0vc3x1+ghA3+VQX/8"
        "K+OSK7fiG39hf/0="
    ), "bar:edge-006-tight 행 0~19 열 36~103"),
    "tight_digits": (19, 44, (
        "eNr7/x8beH7/P9Fg80xsoidj1F3WgllvJxf8xFD7d4al6eK/QMbNaNU4o/VvV+vOAXJ6lJSCvqOr/TfN4eJ1n77//28ZzHu7+glQ"
        "ZKrHV5BED6bap2b7gVYbvvhbnfUXKqP7Dofabfaf/v//Yr3zp8tKqMxynOZODgN64U/OzF+hcyACv5Or/uNQ25P7H6S2+V9bNMTf"
        "WwzuEVBb8v+pRUBnLND9llDzsamN/w12w///n3dOvfH/Q3D5X5xqN4N88tN+A4T3ITgTpgKL2lsGF/7/v2p0BxLYgdGPPn78+P3/"
        "v48fmwNefvyLqvZPQcT3PwVpf/+fn/H773IlMJj5/wKY1riGFsdfo5SUQt78/38/WEnJgmDa+fwJlSYyndFXLfZ8AQCth93U"
    ), "bar:edge-022-tight 행 0~18 열 66~109"),
    "next_line_scraps": (28, 234, (
        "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"
        "rnq7EwbPcd+j/gaA+e2t"
    ), "e1:p077-z150-line0 행 0~27 열 366~599"),
}


def real(name):
    """SLICES의 회색 조각을 RGB 배열로. 회색으로 바꿔도 이 규칙의 판정(휘도로 잰다)은 원본 RGB와 같았다."""
    height, width, data, _ = SLICES[name]
    gray = np.frombuffer(zlib.decompress(base64.b64decode(data)), np.uint8).reshape(height, width)
    return np.repeat(gray[:, :, None], 3, axis=2)


def table_bars(region, pieces, rows=(0, None)):
    """region(고른 영역)을 여백을 둘러 제품처럼 읽는다. pieces는 [(글자, 영역 열)], rows는 영역 기준 상자 위·아래 행이다.
    상자는 영역 폭 전체이고 CTC 한 단계가 한 열이다. (뺀 뒤 글자들, 뒤 규칙에 넘길 crop, 원래 crop)을 돌려준다."""
    sharp = add_margin(region, DET_MARGIN)
    bottom = region.shape[0] if rows[1] is None else rows[1]
    box = (DET_MARGIN, DET_MARGIN + rows[0], DET_MARGIN + region.shape[1], DET_MARGIN + bottom)
    crop = sharp[box[1]:box[3], box[0]:box[2]]
    out, clean = engine._table_bars([(char, x - 0.5) for char, x in pieces], crop, sharp, box, region.shape[1], DET_MARGIN)
    return "".join(char for char, _ in out), clean, crop


# ── 표 세로선은 뺀다 ──
def test_table_rule_in_a_selected_row_is_dropped():
    """표의 한 행만 고르면 세로선이 영역 위 끝에서 아래 끝까지 지나가고 모델은 '|이하|'로 읽는다. 선 15행, 글자 10행."""
    text, clean, crop = table_bars(real("table_row"), [("|", 5), ("이", 16), ("하", 28), ("|", 40)], rows=(-1, 19))
    assert text == "이하"
    assert clean is not crop and (clean[:, 5:7] == 255).all() and (clean[:, 39:41] == 255).all()   # 뒤 규칙은 선을 보지 않는다
    assert (clean[:, 14:33] == crop[:, 14:33]).all()


def test_table_rule_beside_digits_is_dropped():
    """숫자만 든 칸: 숫자 6행에 선 12행(80% 축소). 글자 '|'는 숫자 높이의 1.52배를 넘지 않는다."""
    pieces = [("1", 15), ("0", 20), ("0", 25), ("|", 43), ("2", 51), ("0", 55), ("0", 59), ("|", 67), ("4", 77), ("0", 81), ("|", 91)]
    text, _, _ = table_bars(real("digit_row"), pieces, rows=(-2, 13))
    assert text == "100200" + "40"


def test_scraps_of_the_next_row_do_not_count_as_text_height():
    """드래그가 아랫행 글자의 윗부분을 걸쳤다. 그 조각까지 글자 줄로 세면 글자 높이가 영역 높이와 같아져 선을 남긴다."""
    text, _, _ = table_bars(real("next_line_scraps"), [("|", 10), ("연", 22), ("차", 38), ("별", 58)], rows=(-5, 28))
    assert text == "연차별"


def test_rule_that_stops_one_row_short_of_the_selection_end_is_dropped():
    region = np.concatenate((real("table_row"), np.full((1, 46, 3), 255, np.uint8)))
    text, _, _ = table_bars(region, [("|", 5), ("이", 16), ("하", 28), ("|", 40)], rows=(-1, 19))
    assert text == "이하"


# ── 진짜 '|'와 선이 아닌 것은 남긴다 ──
def test_real_bar_of_a_tightly_selected_menu_is_kept():
    """엣지 노토 14px(125%) '회원가입 |공지사항'을 바짝 골랐다. '|'가 영역 끝에서 끝까지 닿지만 길이 20행이 한글 15행의 1.23배+2보다 짧다."""
    pieces = [("가", 6), ("입", 18), ("|", 34), ("공", 50), ("지", 63)]
    text, clean, crop = table_bars(real("tight_menu"), pieces, rows=(-2, 22))
    assert text == "가입|공지" and clean is crop


def test_real_bar_between_digits_of_a_tight_selection_is_kept():
    """엣지 노토 16px '2023-08-21 | 09:00'을 바짝 골랐다. '|' 19행, 숫자 12행(1.58배)."""
    text, _, _ = table_bars(real("tight_digits"), [("2", 3), ("1", 12), ("|", 22), ("0", 33), ("9", 41)], rows=(0, 18))
    assert text == "21|09"


def test_real_bars_of_tight_lines_stacked_close_are_not_one_rule():
    """같은 x에 놓인 위아래 줄의 '|'가 2행 틈으로 거의 붙었다. 끊김을 3행까지 이으면 한 선이 되어 아랫줄 '|'를 뺐다."""
    menu = real("tight_menu")
    region = np.concatenate((menu, np.full((2, menu.shape[1], 3), 246, np.uint8), menu))
    pieces = [("가", 6), ("입", 18), ("|", 34), ("공", 50), ("지", 63)]
    text, _, _ = table_bars(region, pieces, rows=(menu.shape[0] + 2, region.shape[0] + 2))
    assert text == "가입|공지"


def test_rule_that_stops_short_of_the_selection_end_is_kept():
    """영역 끝에 닿지 않는 선(끝에서 2행)은 이 규칙이 보지 않는다(V1)."""
    region = np.concatenate((real("table_row"), np.full((2, 46, 3), 255, np.uint8)))
    text, _, _ = table_bars(region, [("|", 5), ("이", 16), ("하", 28), ("|", 40)], rows=(-1, 19))
    assert text == "|이하|"


def test_bar_alone_in_its_box_is_kept():
    """견줄 한글·숫자가 없으면 길이로 가를 수 없다."""
    text, _, _ = table_bars(real("table_row"), [("|", 5)], rows=(-1, 19))
    assert text == "|"


def test_box_without_bar_is_returned_as_it_is():
    region = real("table_row")
    sharp = add_margin(region, DET_MARGIN)
    box = (DET_MARGIN, DET_MARGIN, DET_MARGIN + region.shape[1], DET_MARGIN + region.shape[0])
    pieces = [("이", 15.5), ("하", 27.5)]
    crop = sharp[box[1]:box[3], box[0]:box[2]]
    out, clean = engine._table_bars(pieces, crop, sharp, box, region.shape[1], DET_MARGIN)
    assert out is pieces and clean is crop


def render(text, pixel_size, family="Malgun Gothic", pad=6):
    """Qt로 그린 한 줄을 글자 픽셀(문턱 40)에 바짝 붙여 자른다(make_tight.py와 같다)."""
    font = QFont(family)
    font.setPixelSize(pixel_size)
    probe = QImage(10, 10, QImage.Format_RGB888)
    painter = QPainter(probe)
    painter.setFont(font)
    width = painter.fontMetrics().horizontalAdvance(text) + 2 * pad
    height = painter.fontMetrics().height() + 2 * pad
    painter.end()
    image = QImage(width, height, QImage.Format_RGB888)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setFont(font)
    painter.setPen(QColor("black"))
    painter.drawText(pad, pad + painter.fontMetrics().ascent(), text)
    painter.end()
    pixels = rgb_from_buffer(image.width(), image.height(), image.bytesPerLine(), bytes(image.constBits()))
    ink = (255 - pixels.min(axis=2)) > 40
    rows, columns = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    return np.ascontiguousarray(pixels[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1])


def glyph_columns(region):
    """글자 픽셀 열 묶음의 가운데 열들(왼쪽부터)."""
    filled = ((255 - region.min(axis=2)) > 40).any(axis=0)
    edges = np.flatnonzero(np.diff(np.r_[0, filled.astype(np.int8), 0]))
    return [int((start + end - 1) // 2) for start, end in zip(edges[::2], edges[1::2])]


def test_bar_among_lowercase_latin_is_kept(qapp):
    """영문 소문자는 x높이라 글자 '|'가 그 2배쯤 된다. 견줄 한글·숫자가 없는 상자는 건드리지 않는다."""
    region = render("on | no", 16)
    columns = glyph_columns(region)
    assert len(columns) == 5
    text, _, _ = table_bars(region, list(zip("on|no", columns)), rows=(-2, region.shape[0] + 2))
    assert text == "on|no"


# ── 글자 조각 단계 전체(_finish_batch) ──
@pytest.fixture(scope="module")
def reader():
    """모델 없이 _finish_batch만 부르는 엔진. 확률은 시험이 만든다."""
    ocr = object.__new__(OcrEngine)
    ocr._charset = load_charset(model_dir() / "dict.txt")
    return ocr


def finish(reader, region, pieces):
    """pieces [(글자, 영역 열)]를 모델이 그 열에서 읽은 것으로 하고 글자 조각 규칙을 모두 거친 판독을 돌려준다(공백 확률 0)."""
    sharp = add_margin(region, DET_MARGIN)
    box = (DET_MARGIN, DET_MARGIN, DET_MARGIN + region.shape[1], DET_MARGIN + region.shape[0])
    steps = region.shape[1]
    probs = np.zeros((1, steps, len(reader._charset) + 1), np.float32)
    probs[0, :, 0] = 1.0
    for char, x in pieces:
        probs[0, x, 0] = 0.0
        probs[0, x, reader._charset.index(char) + 1] = 1.0
    reader._char_marks = {}
    results = [None]
    reader._finish_batch([0], probs, [steps], [box], sharp, 1, results, lambda: False)
    return results[0][0]


def with_rule(parts, height=40):
    """parts [(글자, 왼쪽 열)]를 Qt 16px로 그리고 '|' 자리에는 영역 끝에서 끝까지 실제 표 선 값(219·35, law-p003)을 둔다."""
    region = np.full((height, 120, 3), 255, np.uint8)
    pieces = []
    for char, left in parts:
        if char == "|":
            region[:, left] = 219
            region[:, left + 1] = 35
            pieces.append((char, left + 1))
            continue
        glyph = render(char, 16)
        top = (height - glyph.shape[0]) // 2
        region[top:top + glyph.shape[0], left:left + glyph.shape[1]] = np.minimum(region[top:top + glyph.shape[0], left:left + glyph.shape[1]], glyph)
        pieces.append((char, left + glyph.shape[1] // 2))
    return region, pieces


def test_dropped_rule_is_not_read_again_as_capital_i(reader, qapp):
    """'(R&D|ㅅ'(e5 p432): 선을 판독에서만 빼면 대문자 뒤 가는 세로획 규칙이 그 선을 'I'로 넣었다('DIㅅ')."""
    region, pieces = with_rule([("가", 2), ("D", 20), ("|", 46), ("나", 66)])
    text = finish(reader, region, pieces)
    assert "|" not in text and "I" not in text and text.replace(" ", "") == "가D나"


def test_dropped_rule_is_not_read_again_as_roman_numeral(reader, qapp):
    """줄 맨 앞 선 뒤에 ':'가 오면 로마 숫자 규칙이 '|'를 'Ⅰ'로 바꿨다('■ Ⅰ : 한국연구재단', e1 p072). 선은 그보다 먼저 뺀다."""
    region, pieces = with_rule([("|", 4), (":", 14), ("한", 24), ("국", 42)])
    text = finish(reader, region, pieces)
    assert "|" not in text and "Ⅰ" not in text and text.replace(" ", "") == ":한국"


# ── 실제 모델 ──
@pytest.fixture(scope="module")
def ocr():
    return OcrEngine()


def test_real_model_drops_table_rules_of_a_selected_row(ocr):
    """법령 별표 표의 한 행(80% 축소)을 고르면 '| 40'으로 읽혔다."""
    texts = [box.text for box in sorted(ocr.recognize(real("digit_row")), key=lambda box: box.x)]
    assert texts == ["100", "200", "40", "30", "4", "0.06"]


@pytest.mark.parametrize("text, family, pixel_size", [
    ("홈 | 로그인 | 회원가입", "Gulim", 12), ("홈 | 로그인 | 회원가입", "Dotum", 14), ("홈 | 로그인 | 회원가입", "Malgun Gothic", 20),
    ("작성일 2026-11-24 | 조회 1,234", "Gulim", 14), ("작성일 2026-11-24 | 조회 1,234", "Dotum", 16),
    ("작성일 2026-11-24 | 조회 1,234", "Malgun Gothic", 14), ("작성일 2026-11-24 | 조회 1,234", "Noto Sans KR", 16),
])
def test_real_model_keeps_real_bars_of_a_tightly_selected_line(qapp, ocr, text, family, pixel_size):
    """메뉴·머리글의 진짜 '|'를 위아래 바짝 골라도(영역 끝에서 끝까지 닿는다) 남긴다."""
    found = "".join(box.text for box in ocr.recognize(render(text, pixel_size, family)))
    assert found.count("|") == text.count("|"), found
