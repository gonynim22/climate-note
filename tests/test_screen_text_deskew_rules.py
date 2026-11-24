"""기울기 보정은 표의 한 행을 고른 멀쩡한 영역을 돌리지 않는다(deskew._rule_columns, 2026-11-24). 진짜 기운 영역은 전처럼 돌린다.

위치 찾기 덩어리가 표 세로선을 넘어 이웃 칸의 글자를 한 덩어리로 이으면, 칸마다 줄 높이가 다를 때 그 덩어리가 비스듬해져 '덩어리 자신'
조건을 넘었다(평가 자료 17,082장 중 멀쩡한 9장). 화면의 세로선에서 덩어리를 나눠 칸마다 센 것도 또렷해져야 돌린다.

시험 그림은 평가 자료에서 가져온 실제 화면의 회색 값이고(SLICES, 출처는 항목마다 적었다. output/screen_text_lab 의 실행 자료), 덩어리는
그 그림을 제품 위치 찾기 모델(작업자 1)로 찾은 확률 맵의 덩어리다(여백 32를 두른 위치 찾기 입력 좌표, 이 크기는 줄이지 않는다).
판정은 글자 픽셀 문턱과 모델이 이은 덩어리 모양에 달려 있어 그린 그림으로는 실제와 다른 이유로 통과한다.
"""
import base64
import zlib

import numpy as np
import pytest

import screen_text.deskew as deskew
import screen_text.engine as engine
from screen_text.deskew import ink_pixels, skew_angle
from screen_text.engine import DET_MARGIN, OcrEngine, label_components

# 실제 화면 조각: 이름 → (높이, 폭, zlib+base64 회색 값, zlib+base64 덩어리 마스크(np.packbits), 출처)
SLICES = {
    "table_row": (26, 386, (
        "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"
    ), (
        "eNrtk7sNwjAQhg9ZyHQUDBB2oKTwTJkgGYVRPAASEyBRUpoCuQkxuQsExyEodCD9n5RTfLn3OUQAAAAAAL9IEdakTHhw2zbiQtnzbMfc"
        "+GN9CB2iIM2y4mfgsAxvsZzaqu5cxqXlRRjDcYmOxIDFuddSwlHK4mrrvRLjOSu0hPjgF3Fi47rtwsvrC5MaV0ZGYMTMyDQMp8r6DQ5G"
        "Iv04Hq7nsF6C522GaBOzxO3a6FbTdh0tbFFOviM6cvuKjfjs8JcBAAAA4K+4AwcxPIQ="
    ), "cond:gunsan-p048-clean100-line0 표의 숫자 줄. 왼쪽 칸은 세 줄이라 둘째 줄이 약 5px 아래에 놓이고 모델이 그 줄과 첫 '300' 둘을 세로선 넘어 이었다"),
    "table_row_150": (39, 579, (
        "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"
        "FeJ9ELsjjQg9HQj9D5VYKL4="
    ), (
        "eNrtlb9OwzAQxi+ySkYPTAiJPAlKN16jEq+AxGiz8RaVmBgRIwztiyB1ZuqAlKKiHP6Toia2kyEZqPT9hpzlfPpi350dIgAAAAAAAAD4"
        "v0ieyOjWPXNm1nZQMG/dTMm1FyjeHBTbQTdhVK9EmQm8axmXzYRVMJ+XLugBO+fDLFYurIku3r2xsJGr6knxMV+9btwWM7/QrLJxb97F"
        "SS0wK2Jq8/krN1hQEfdLZDCh/tQ0+7CD5yZtAXW4Mk1yGejU39ezlc/kpcsgP8q2cN6p5z33sbeNaNmQjCt2kXKmsZ229NtqMlxn7c38"
        "dLstzUF64zdM135S9FRYRY2+H4zs7C7VVrn27R1pF5lalxg8SkJFui+awPWI01+Gdm9jbpM8qP983PU04V47J62e5v6cbmnHJV7gDwcA"
        "AAAAAAAAJ8MvZ/Zcow=="
    ), "cond:gunsan-p048-clean150-line0 같은 줄 150%"),
    "two_heights": (24, 249, (
        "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"
        "vq8m"
    ), (
        "eNpjYBgFo2AUjIIRCgTwSfL/////+cz/YPAAt7L6/0jgDy5VzP9RwA08dsIBUE8DFjXs/3/gcTWyAQtwqmJEVkak54hUVoBbmT1c0S8G"
        "A3wB/wNiZgNNIl0BweQg7FK8Xq9HVYYrXuRRlf0jztL/WBVxn0RS8cEeTRmS3Huc9qC4G0+sIjnoD74ARXjvAD5lzHjtGgWjYBSMgmEO"
        "AD8j9S8="
    ), "e1:p508-z100-line0 높이가 다른 두 칸의 줄(화면 픽셀로 재도 1~2도에서 또렷해진다)"),
    "tilted_row": (30, 564, (
        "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"
        "6epIvq7N0KEF9v8BQBVQRQ=="
    ), (
        "eNrt1DEOgjAUgGEaBkyMwc2xR+nR4GgchSM4OhCe0dQChZQWO+n/TaSY+qe+WhQAAAAA/oCRtyHPbqUsZIr7GLLGSe9/QIvcvaVrdNzo"
        "v6/si86trLdPiGv8rzGh860j41zQTeRhHy+BMwzHuSDVuGe1+9OdduP0FGfSJ8uPey208zi3eQzlx1WruC59KseNkyuPTv2soJxC9YG4"
        "jRuyPIbvruTZTZKd1zbb/1otodsGAAAA4Jc8AVH4AZo="
    ), "cond:gunsan-p010-scan10-line0 스캔처럼 1도 기운 표 한 행(세로선 하나)"),
    "tilted_line": (33, 231, (
        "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"
        "QXCHr6GEq6x4K10CMdKa9P8CiQdZ9g=="
    ), (
        "eNrtkTESQEAMRYPCMbiF0tHoXMtR9gh0W+wIxSKMb3Wa/7rsvEz+JiKEEELIZwrVQVNSqQdzj6TqlDQgqQVSjiRvU5jZmXHU7UKzFQKk"
        "0cRckBQndI+f6KIUy3s+se/B9kxgXd52OLCy2sYck9e8bgBKS0LKXs9ICCHkf1agrqE/"
    ), "cond:kma-p054-scan20-line0 스캔처럼 2도 기운 한 줄(세로선 없음)"),
}

# table_row의 표 세로선 열 [시작, 끝)
TABLE_ROW_RULES = ((74, 75), (113, 115), (158, 160), (203, 205), (249, 250), (294, 295), (338, 340), (384, 385))
FRAME = (DET_MARGIN, 1.0)   # 이 크기의 영역은 위치 찾기 입력을 줄이지 않는다


def real(name):
    """SLICES의 회색 조각(RGB 배열)과 그 덩어리(label_components)."""
    height, width, gray, mask, _ = SLICES[name]
    image = np.frombuffer(zlib.decompress(base64.b64decode(gray)), np.uint8).reshape(height, width)
    shape = (height + 2 * DET_MARGIN, width + 2 * DET_MARGIN)
    bits = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(mask)), np.uint8))
    assert bits.size >= shape[0] * shape[1]
    return np.repeat(image[:, :, None], 3, axis=2), label_components(bits[:shape[0] * shape[1]].reshape(shape).astype(bool))


def angle(image, components):
    return skew_angle(components, image, None, FRAME)


def before(monkeypatch, image, components):
    """고치기 전의 판정(세로선을 찾지 않는다)."""
    with monkeypatch.context() as patch:
        patch.setattr(deskew, "_rule_columns", lambda image, ink, frame: [])
        return angle(image, components)


def rules_of(image, frame=(0, 1.0)):
    return deskew._rule_columns(image, ink_pixels(image), frame)


# ── 멀쩡한 표 한 행은 돌리지 않는다 ──
@pytest.mark.parametrize("name, was", [("table_row", 0.75), ("table_row_150", 0.75), ("two_heights", 1.85)])
def test_level_table_row_joined_across_a_rule_is_not_turned(monkeypatch, name, was):
    """모델이 세로선 넘어 이웃 칸의 줄을 한 덩어리로 이었다. 칸마다 줄 높이가 달라 고치기 전에는 그 각도로 돌렸다."""
    image, components = real(name)
    assert before(monkeypatch, image, components) == was
    assert angle(image, components) == 0.0


def test_split_shape_uses_the_threshold_of_a_short_region(monkeypatch):
    """table_row_150은 나눈 덩어리가 1.010배 또렷해진다. 한두 줄 영역의 문턱(1.02)이라 돌리지 않는다(여러 줄 문턱 1.002면 돌린다)."""
    image, components = real("table_row_150")
    assert angle(image, components) == 0.0
    monkeypatch.setattr(deskew, "SKEW_SHORT_SHAPE", deskew.SKEW_MIN_SHAPE)
    assert angle(image, components) == 0.75


# ── 진짜 기운 영역은 전처럼 돌린다 ──
def test_tilted_scan_row_with_a_table_rule_is_turned_as_before(monkeypatch):
    """1도 기운 스캔의 표 한 행. 세로선을 찾지만 칸 사이를 지나 덩어리를 가르지 않는다."""
    image, components = real("tilted_row")
    assert len(rules_of(image, FRAME)) == 1
    assert angle(image, components) == before(monkeypatch, image, components) == -1.0


def test_tilted_scan_line_without_rules_is_turned_as_before(monkeypatch):
    image, components = real("tilted_line")
    assert rules_of(image, FRAME) == []
    assert angle(image, components) == before(monkeypatch, image, components) == -2.1


# ── 세로선이 없으면 판정이 전과 같다 ──
def lines(degrees, words=((0, 130), (150, 300), (320, 420)), rows=2, gap=26, lift=0):
    """글자 줄을 흉내 낸 세로획 막대(그림)와 줄 가운데 띠(덩어리 마스크). 줄은 degrees만큼 오른쪽이 올라가고 낱말마다 lift만큼 내려간다."""
    image = np.full((rows * gap + 30, 480, 3), 255, np.uint8)
    mask = np.zeros(image.shape[:2], bool)
    slope = np.tan(np.radians(degrees))
    for row in range(rows):
        for index, (start, end) in enumerate(words):
            top = 15 + row * gap + index * lift
            for x in range(start, end):
                shift = int(round((210 - x) * slope))
                if x % 3 < 2:
                    image[top + shift:top + shift + 12, 30 + x] = 0
                mask[top + 3 + shift:top + 9 + shift, 30 + x] = True
    return image, label_components(mask)


@pytest.mark.parametrize("degrees, rows, lift", [(0.0, 2, 0), (0.0, 1, 6), (0.8, 2, 0), (-2.0, 1, 0), (3.0, 6, 0), (0.0, 6, 3)])
def test_without_rules_the_judgement_is_unchanged(monkeypatch, degrees, rows, lift):
    image, components = lines(degrees, rows=rows, lift=lift)
    assert rules_of(image) == []
    assert skew_angle(components, image) == before(monkeypatch, image, components)


# ── 세로선이 무엇인가 ──
def ruled(spans, height=30, width=120, value=60):
    """spans [(시작 열, 끝 열, 위에서 비운 행 수)]를 value로 칠한 그림."""
    image = np.full((height, width, 3), 255, np.uint8)
    for x0, x1, blank in spans:
        image[blank:, x0:x1] = value
    return image


def test_thin_full_height_lines_are_rules():
    """폭 1~4px. 자리는 묶음의 가운데 열이다."""
    assert rules_of(ruled([(10, 11, 0), (30, 32, 0), (50, 53, 0), (70, 74, 0)])) == [10.0, 30.5, 51.0, 71.5]


def test_wide_band_is_not_a_rule():
    """폭 5px 넘게 채운 열 묶음은 바탕색 띠다."""
    assert rules_of(ruled([(10, 15, 0), (40, 60, 0)])) == []


def test_line_must_fill_nine_tenths_of_the_region():
    """영역 높이 30의 0.9 = 27행. 비운 행 3까지는 선이고 4부터는 아니다."""
    assert rules_of(ruled([(10, 12, 3)])) == [10.5]
    assert rules_of(ruled([(10, 12, 4)])) == []
    assert rules_of(ruled([(10, 12, 9)])) == []


def test_rule_position_is_moved_into_component_coordinates():
    """덩어리 x = (화면 x + 여백) × 배율."""
    assert rules_of(ruled([(30, 32, 0)]), (32, 0.5)) == [(30.5 + 32) * 0.5]


def with_rules(image, width=None, blank=0, value=60):
    """table_row의 표 세로선을 가운데에 맞춰 폭 width로 다시 칠하고 위에서 blank행을 바탕으로 비운다."""
    image = image.copy()
    for x0, x1 in TABLE_ROW_RULES:
        if width:
            left = int(round((x0 + x1 - 1) / 2 - (width - 1) / 2))
            image[:, left:left + width] = value
            x0, x1 = left, left + width
        image[:blank, x0:x1] = 255
    return image


@pytest.mark.parametrize("width, turned", [(4, 0.0), (5, 0.75), (8, 0.75)])
def test_only_rules_up_to_four_pixels_wide_split_the_row(monkeypatch, width, turned):
    """세로선 자리를 넓은 띠로 바꾸면 세로선이 아니다. 판정이 고치기 전과 같다."""
    image, components = real("table_row")
    image = with_rules(image, width)
    assert angle(image, components) == turned
    assert before(monkeypatch, image, components) == 0.75


@pytest.mark.parametrize("blank, turned", [(2, 0.0), (6, 0.75)])
def test_rules_must_fill_the_selected_row(monkeypatch, blank, turned):
    """영역 높이 26행에서 세로선 위 2행이 비면 24행(0.92)이라 세로선이고, 6행이 비면 20행(0.77)이라 아니다."""
    image, components = real("table_row")
    image = with_rules(image, blank=blank)
    assert angle(image, components) == turned
    assert before(monkeypatch, image, components) == 0.75


# ── engine이 덩어리 좌표를 넘긴다 ──
class _Stop(Exception):
    pass


class _DarkDetector:
    """정규화한 입력의 어두운 화소를 글자 확률로 내는 위치 모델 대역."""

    def run(self, _, feed):
        return [(feed["x"][0].mean(axis=0) < 0.0)[None, None].astype(np.float32)]


def frame_given(monkeypatch, image):
    """engine.recognize가 skew_angle에 넘기는 (덩어리, frame). 모델 없이 첫 위치 찾기까지만 돈다."""
    seen = {}

    def spy(components, image, ink=None, frame=None):
        seen.update(components=components, frame=frame)
        raise _Stop

    monkeypatch.setattr(engine, "skew_angle", spy)
    reader = object.__new__(OcrEngine)
    reader._det = _DarkDetector()
    with pytest.raises(_Stop):
        reader.recognize(image)
    return seen["components"], seen["frame"]


@pytest.mark.parametrize("width", [400, 1500])
def test_engine_passes_where_screen_columns_land_among_the_components(monkeypatch, width):
    """1,500px 폭은 위치 찾기 입력을 긴 변 960으로 줄인다. 폭의 2/3 자리에 그린 막대가 frame으로 옮긴 덩어리 자리에 있어야 한다."""
    image = np.full((60, width, 3), 255, np.uint8)
    left = width * 2 // 3
    image[20:40, left:left + 10] = 0
    components, frame = frame_given(monkeypatch, image)
    margin, scale = frame
    assert margin == DET_MARGIN
    assert scale == (1.0 if width == 400 else 960 / (width + 2 * DET_MARGIN))
    (x0, _, x1, _, _), = components
    assert abs(x0 - (left + margin) * scale) <= 1 and abs(x1 - (left + 9 + margin) * scale) <= 1


# ── 실제 모델 ──
@pytest.fixture(scope="module")
def ocr():
    return OcrEngine()


@pytest.mark.parametrize("name", ["table_row", "two_heights"])
def test_real_model_reads_a_level_table_row_without_turning_it(ocr, monkeypatch, name):
    called = []
    monkeypatch.setattr(engine, "straighten", lambda image, degrees: called.append(degrees) or image)
    ocr.recognize(real(name)[0])
    assert called == []
