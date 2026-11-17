"""「정부대전 2026」을 기후노트에 붙이는 부분: 아이콘·주머니 등록·수명(5단계 ②)."""
from PySide6.QtGui import QIcon, QImage

from app_paths import resource_root

ICON = resource_root() / "ministry_fighter" / "icon.png"


def test_icon_is_a_rounded_illustration_square(qapp):
    """사용자 결정(2026-11-17): 아이콘은 기획예산처 대표 일러스트의 얼굴(도트·선 아이콘이 아니라). 미니앱 아이콘 규칙의
    예외라 PNG다: 256px, 둥근 사각(48 기준 rx 12.5) 밖은 투명, 안은 불투명, 위쪽 바탕은 남색 그라데이션."""
    image = QImage(str(ICON))
    assert (image.width(), image.height()) == (256, 256) and image.hasAlphaChannel()
    for x, y in ((0, 0), (255, 0), (0, 255), (255, 255), (6, 6), (249, 249)):
        assert image.pixelColor(x, y).alpha() == 0, (x, y)
    for x, y in ((128, 128), (128, 2), (2, 128), (128, 253), (253, 128), (40, 40), (215, 215)):
        assert image.pixelColor(x, y).alpha() == 255, (x, y)
    for x in range(40, 217, 8):                      # 머리 위 바탕 띠는 남색(파랑이 빨강보다 뚜렷이 진하다)
        color = image.pixelColor(x, 8)
        assert color.blue() > color.red() + 40, (x, color.name())


def test_icon_draws_at_the_pocket_sizes(qapp):
    """주머니는 QIcon(str(icon_path))로 읽는다: 100·125·150% 크기에서 비지 않은 그림이 나온다."""
    icon = QIcon(str(ICON))
    for size in (48, 60, 72):
        image = icon.pixmap(size, size).toImage()
        assert (image.width(), image.height()) == (size, size)
        assert image.pixelColor(size // 2, size // 2).alpha() == 255
        assert image.pixelColor(0, 0).alpha() == 0
