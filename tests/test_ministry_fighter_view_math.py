"""「정부대전」 화면 계산: 도트 정수배와 카메라."""
import pytest

from ministry_fighter import view_math as vm


def test_screen_is_224_by_126_with_ground_at_104():
    assert (vm.VIEW_W, vm.VIEW_H, vm.GROUND_Y, vm.STAGE_W, vm.SUB) == (224, 126, 104, 320, 16)


def test_dot_scale_follows_display_scaling():
    assert vm.dot_scale(1.0, 4000, 4000) == 3
    assert vm.dot_scale(1.25, 4000, 4000) == 4
    assert vm.dot_scale(1.5, 4000, 4000) == 5


def test_dot_scale_shrinks_until_the_view_fits():
    assert vm.dot_scale(1.5, 1000, 1000) == 4      # 224×5=1120은 안 들어간다
    assert vm.dot_scale(1.0, 4000, 300) == 2       # 126×3=378은 안 들어간다
    assert vm.dot_scale(1.0, 10, 10) == 1


def test_camera_follows_the_middle_of_both_fighters():
    middle = 160 * vm.SUB
    assert vm.camera_x(middle - 40 * vm.SUB, middle + 40 * vm.SUB) == 160 - 112
    assert vm.camera_x(150 * vm.SUB, 200 * vm.SUB) == 175 - 112


def test_camera_stays_inside_the_stage():
    assert vm.camera_x(10 * vm.SUB, 40 * vm.SUB) == 0
    assert vm.camera_x(300 * vm.SUB, 310 * vm.SUB) == vm.STAGE_W - vm.VIEW_W == 96


# ── 픽셀 글꼴 크기(엔딩 설계 9절: Neo둥근모는 16화소 배수에서만 또렷하다) ──
GLYPH_TABLE = [((5, 3), 16), ((6, 3), 16), ((9, 3), 32), ((12, 3), 32), ((14, 3), 48), ((15, 3), 48),
               ((5, 4), 16), ((6, 4), 16), ((9, 4), 32), ((5, 5), 32), ((6, 5), 32), ((5, 6), 32),
               ((6, 2), None), ((5, 2), None), ((5, 1), None), ((6, 7), 32), ((9, 7), 64), ((6, 8), 48),
               ((5, 8), 32), ((12, 2), 16)]


def test_glyph_pixels_pick_the_nearest_multiple_of_16():
    """px·k에 가장 가까운 16의 배수(같으면 작은 쪽). 16이 px·k의 1.5배를 넘으면 None(맑은 고딕으로 그린다). 배율 3~6
    밖(2·7·8)에서는 판 짜기 어림(glyph_dots·k)을 넘지 않는 가장 큰 배수, 16보다 작으면 None."""
    assert vm.GLYPH == 16
    for (px, k), expected in GLYPH_TABLE:
        assert vm.glyph_pixels(px, k) == expected, (px, k)


def test_glyph_dots_is_the_biggest_of_scales_3_to_6():
    """판 짜기는 배율과 무관한 도트라 배율 3~6 가운데 글자가 가장 큰 경우(배율 5에서 작은 글자 6.4도트)에 맞춘다."""
    assert vm.glyph_dots(5) == vm.glyph_dots(6) == 6.4
    assert vm.glyph_dots(9) == pytest.approx(32 / 3)


def test_glyph_pixels_never_exceed_the_layout_size():
    """어느 배율(1~8)에서도 게임 글꼴 크기는 판 짜기 어림(glyph_dots(px)·k)을 넘지 않는다: 판·화면을 넘지 않는다."""
    for px in range(4, 16):
        for k in range(1, 9):
            size = vm.glyph_pixels(px, k)
            assert size is None or size <= vm.glyph_dots(px) * k + 1e-9, (px, k, size)
