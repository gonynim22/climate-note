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


# ── 주머니 등록과 수명(과제 6, 실제 등록부·실제 게임 창·합성 데이터) ──
from dataclasses import replace  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402


@pytest.fixture(autouse=True)
def day_off(monkeypatch):
    """실제 등록부로 게임을 여는 시험은 쉬는 날(2026-11-21 토 10:00)로 고정한다: 근무시간에 시험을 돌려도 열린다."""
    from datetime import datetime
    from ministry_fighter import playtime
    monkeypatch.setattr(playtime, "now", lambda: datetime(2026, 11, 21, 10, 0))


@pytest.fixture
def main(app_dir, qapp, qtbot, monkeypatch):
    import database as db
    import ui_main
    from app_fonts import apply_app_font
    from qfluentwidgets.common.font import fontFamilies, setFontFamilies
    from ministry_fighter import window

    previous_font, previous_families = qapp.font(), fontFamilies()
    apply_app_font(db.DEFAULT_APP_FONT, qapp)
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")
    db.save_setting(db.SETTING_SHOW_SIDEBAR, "1")
    db.save_setting(db.SETTING_CALENDAR_SCALE, "compact")
    monkeypatch.setattr(ui_main.InfoBar, "error", lambda **kw: None)
    monkeypatch.setattr(window, "motion_allowed", lambda: True)
    win = ui_main.MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    assert QTest.qWaitForWindowExposed(win)
    yield win
    qapp.setFont(previous_font)
    setFontFamilies(previous_families, save=False)


def save_folder() -> Path:
    import security
    from ministry_fighter import savefile
    return Path(security.APP_DIR) / savefile.SUBFOLDER


def open_game(qtbot, win):
    qtbot.mouseClick(win.sidebar.mini_apps_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: win._mini_apps_popup is not None and win._mini_apps_popup.isVisible())
    qtbot.mouseClick(win._mini_apps_popup.optional_cards["ministry_fighter"], Qt.LeftButton)
    qtbot.waitUntil(lambda: "ministry_fighter" in win._optional_windows)
    return win._optional_windows["ministry_fighter"]


def changed(game) -> None:
    """저장할 것이 생기게 한다(난이도를 바꾼다): 그 뒤 저장 지점에서 파일이 생긴다."""
    game.game.progress = replace(game.game.progress, level="hard")


def test_pocket_has_game_tile_last(qapp):
    import optional_mini_apps
    from ui_mini_apps import MiniAppsPocket, POCKET_HEIGHT, pocket_body_height
    # 2026-11-28 개인정보 가림(redaction)이 글자 따기와 게임 사이에 들어와 타일이 일곱 개(4줄)가 됐다
    assert [spec.app_id for spec in optional_mini_apps.OPTIONAL_MINI_APPS] == ["screen_text", "redaction", "ministry_fighter"]
    spec = optional_mini_apps.OPTIONAL_MINI_APPS[-1]
    assert (spec.title, spec.accessible_name, spec.reset_note) == ("정부대전\n2026", "정부대전 2026 실행", "정부대전 2026 진행")
    pocket = MiniAppsPocket(None, optional_apps=optional_mini_apps.OPTIONAL_MINI_APPS)
    assert pocket_body_height(6) == 390 > POCKET_HEIGHT and pocket_body_height(7) == 500
    assert pocket.optional_cards["ministry_fighter"].accessibleName() == "정부대전 2026 실행"
    pocket.deleteLater()


def test_tile_opens_one_game_window(qtbot, main):
    from ministry_fighter.window import MinistryFighterWindow
    first = open_game(qtbot, main)
    assert isinstance(first, MinistryFighterWindow) and first.isVisible()
    assert open_game(qtbot, main) is first


def test_lock_hides_disables_and_saves_mid_bout(qtbot, main):
    game = open_game(qtbot, main)
    game.game.free_match("climate", "defense", "cpu")
    game.advance(30)
    assert game.mode == "fight"
    changed(game)
    main._lock()
    assert not game.isVisible() and not game.isEnabled() and not game.timer.isActive()
    assert (save_folder() / "save.json").is_file()
    main._unlock()
    open_game(qtbot, main)
    assert game.isVisible() and game.isEnabled() and game.mode == "paused"


def test_reset_success_erases_save_and_window_never_writes_again(qtbot, main):
    game = open_game(qtbot, main)
    changed(game)
    game.cancel_work()
    assert (save_folder() / "save.json").is_file()
    main._on_settings()
    main._settings_window.reset_succeeded.emit()
    assert main._optional_windows == {} and not save_folder().exists()
    changed(game)                                              # 폐기된 창이 늦게 저장하려 해도
    game.cancel_work()
    assert not save_folder().exists()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_reset_success_erases_a_save_from_a_run_that_never_opened_the_game(main):
    from ministry_fighter import savefile
    savefile.write(save_folder(), {"edition": 2026, "level": "hard", "home": "none", "endings": [], "tournament": None})
    savefile.write(save_folder(), {"edition": 2026, "level": "easy", "home": "none", "endings": [], "tournament": None})
    main._on_settings()
    main._settings_window.reset_succeeded.emit()
    assert not save_folder().exists()


def test_quit_saves_and_shuts_down(qtbot, main):
    game = open_game(qtbot, main)
    changed(game)
    assert main.prepare_for_quit()
    assert main._optional_windows == {} and (save_folder() / "save.json").is_file()


# ── 근무시간 잠금(설계 docs/superpowers/specs/2026-11-20-ministry-fighter-work-hours-design.md) ──
def at(monkeypatch, *moment):
    from datetime import datetime
    from ministry_fighter import playtime
    monkeypatch.setattr(playtime, "now", lambda: datetime(*moment))


def test_registered_game_is_closed_during_work_hours(qtbot, main, monkeypatch):
    from ministry_fighter.app import APP
    at(monkeypatch, 2026, 11, 20, 10, 0)                              # 금요일 10시
    assert APP.closed_notice() == "근무시간에는 열리지 않습니다\n오늘 12:00부터 할 수 있습니다"
    qtbot.mouseClick(main.sidebar.mini_apps_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: main._mini_apps_popup is not None and main._mini_apps_popup.isVisible())
    popup = main._mini_apps_popup
    tile = popup.optional_cards["ministry_fighter"]
    assert tile.accessibleName() == "정부대전 2026 실행 (근무시간에는 열리지 않습니다)"
    qtbot.mouseClick(tile, Qt.LeftButton)
    assert "ministry_fighter" not in main._optional_windows and popup.closed_notice_label.isVisible()
    main._close_mini_apps()


@pytest.mark.parametrize("moment, closed", [
    ((2026, 11, 20, 12, 30), False), ((2026, 11, 20, 14, 0), True), ((2026, 11, 20, 18, 0), False),
    ((2026, 10, 9, 10, 0), False),                                    # 한글날(금): 앱 공휴일 자료로 쉬는 날
])
def test_registered_notice_follows_the_clock_and_holiday_data(monkeypatch, moment, closed):
    from ministry_fighter.app import APP
    at(monkeypatch, *moment)
    assert (APP.closed_notice() is not None) is closed


def test_game_opened_at_lunch_closes_itself_at_one(qtbot, main, monkeypatch):
    at(monkeypatch, 2026, 11, 20, 12, 30)
    game = open_game(qtbot, main)
    qtbot.waitUntil(lambda: game._work_timer.isActive() and game._work_timer.interval() == 30_000)
    changed(game)
    at(monkeypatch, 2026, 11, 20, 13, 0)
    game._work_timer.timeout.emit()
    assert not game.isVisible() and (save_folder() / "save.json").is_file()
    main._open_optional_mini_app("ministry_fighter")                  # 13시 뒤에 다시 눌러도
    assert not game.isVisible()
