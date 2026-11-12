"""「정부대전」 화면 계산: 도트 정수배와 카메라."""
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
