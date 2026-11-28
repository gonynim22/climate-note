"""선택형 미니앱 공용 연결부: 등록부·주머니 높이·메인 창 수명 지점 (가짜 앱 사용)."""
import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget
from qfluentwidgets.common.font import fontFamilies, setFontFamilies
from shiboken6 import isValid

from app_fonts import apply_app_font
from app_paths import resource_root
import database as db
import optional_mini_apps
import ui_main
from ui_main import MainCalendarWindow
from ui_mini_apps import MiniAppSpec, pocket_body_height


class FakeOptionalWindow(QWidget):
    instances = []

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Tool)
        self.calls = []
        FakeOptionalWindow.instances.append(self)

    def show_near(self, anchor, available):
        self.calls.append("show_near")
        self.show()

    def hide_owned_popups(self, *, restore=False):
        self.calls.append("hide_owned_popups(restore)" if restore else "hide_owned_popups")

    def cancel_work(self):
        self.calls.append("cancel_work")

    def fit_to_screen(self, available=None):
        self.calls.append("fit_to_screen")

    def shutdown(self):
        self.calls.append("shutdown")


FAKE = MiniAppSpec(
    app_id="fake", title="가짜\n앱", accessible_name="가짜 앱 실행", description="공용 연결부 검사용",
    icon_path=resource_root() / "resources" / "icons" / "mini_apps" / "upcoming.svg",
    create_window=FakeOptionalWindow,
)


@pytest.fixture(autouse=True)
def isolated(app_dir, qapp, monkeypatch):
    previous_font, previous_families = qapp.font(), fontFamilies()
    apply_app_font(db.DEFAULT_APP_FONT, qapp)
    db.save_setting(db.SETTING_KEEP_ON_SHOW_DESKTOP, "0")
    db.save_setting(db.SETTING_SHOW_SIDEBAR, "1")
    monkeypatch.setattr(ui_main.InfoBar, "error", lambda **kw: None)
    monkeypatch.setattr(optional_mini_apps, "OPTIONAL_MINI_APPS", (FAKE,))
    FakeOptionalWindow.instances.clear()
    yield
    qapp.setFont(previous_font)
    setFontFamilies(previous_families, save=False)


def window(qtbot):
    db.save_setting(db.SETTING_CALENDAR_SCALE, "compact")
    win = MainCalendarWindow()
    qtbot.addWidget(win)
    win.show()
    win.activateWindow()
    assert QTest.qWaitForWindowExposed(win)
    return win


def open_pocket(qtbot, win):
    qtbot.mouseClick(win.sidebar.mini_apps_button, Qt.LeftButton)
    qtbot.waitUntil(lambda: win._mini_apps_popup is not None and win._mini_apps_popup.isVisible())
    return win._mini_apps_popup


def open_fake(qtbot, win):
    popup = open_pocket(qtbot, win)
    qtbot.mouseClick(popup.optional_cards["fake"], Qt.LeftButton)
    qtbot.waitUntil(lambda: "fake" in win._optional_windows)
    return win._optional_windows["fake"]


def test_pocket_body_height_by_app_count():
    assert [pocket_body_height(n) for n in (1, 4, 5, 6, 7, 8, 9)] == [280, 280, 390, 390, 500, 500, 500]   # 4줄까지 보이고 그 뒤는 스크롤


def test_pocket_appends_optional_tile_and_grows_to_three_rows(qtbot):
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    assert popup.card.size() == QSize(252, 390)
    assert popup.size() == QSize(300, 438)
    assert popup.apps_grid.count() == 5
    tile = popup.optional_cards["fake"]
    assert popup.apps_grid.itemAtPosition(2, 0).widget() is tile
    assert tile.text() == "가짜\n앱" and tile.accessibleName() == "가짜 앱 실행"
    assert not tile.icon().isNull()
    assert popup.count_label.text() == "5개"
    assert popup.apps_scroll.verticalScrollBar().maximum() == 0
    win._close_mini_apps()


def test_empty_registry_keeps_original_pocket(qtbot, monkeypatch):
    monkeypatch.setattr(optional_mini_apps, "OPTIONAL_MINI_APPS", ())
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    assert popup.card.size() == QSize(252, 280)
    assert popup.apps_grid.count() == 4 and popup.optional_cards == {}
    win._close_mini_apps()


def test_tile_opens_and_reuses_single_window(qtbot):
    win = window(qtbot)
    first = open_fake(qtbot, win)
    assert win._mini_apps_popup is None
    assert first.isVisible() and first.isEnabled()
    second = open_fake(qtbot, win)
    assert second is first and len(FakeOptionalWindow.instances) == 1
    assert first.calls.count("show_near") == 2


def test_locked_main_does_not_open_optional_app(qtbot):
    win = window(qtbot)
    win._lock()
    win._open_optional_mini_app("fake")
    assert win._optional_windows == {}
    win._unlock()


@pytest.mark.parametrize("action", ["lock", "tray", "sidebar", "scale", "reset_before"])
def test_hiding_lifecycle_cancels_and_hides(qtbot, action):
    win = window(qtbot)
    fake = open_fake(qtbot, win)
    fake.calls.clear()
    actions = {
        "lock": win._lock, "tray": win._minimize_to_tray,
        "sidebar": lambda: (db.save_setting(db.SETTING_SHOW_SIDEBAR, "0"), win._apply_sidebar_visibility()),
        # 크기 적용은 사이드바가 사라질 때만 미니앱을 숨긴다(기존 4개 앱과 같은 규칙).
        "scale": lambda: (db.save_setting(db.SETTING_SHOW_SIDEBAR, "0"), win._apply_calendar_scale()),
        "reset_before": win._discard_data_widgets,
    }
    actions[action]()
    assert fake.calls[:2] == ["cancel_work", "hide_owned_popups"]
    assert not fake.isVisible()
    assert fake.isEnabled() == (action != "lock")
    if action == "lock":
        win._unlock()


def test_screen_change_closes_popups_and_fits_without_cancelling(qtbot):
    win = window(qtbot)
    fake = open_fake(qtbot, win)
    fake.calls.clear()
    win._on_screen_changed()
    # 화면 변경은 창을 숨기지 않으므로 영역 고르기로 숨겨 둔 창을 되돌리게 한다.
    assert fake.calls == ["hide_owned_popups(restore)", "fit_to_screen"]


@pytest.mark.parametrize("route", ["quit", "reset_success"])
def test_quit_and_reset_success_shut_down_and_delete(qtbot, route):
    win = window(qtbot)
    fake = open_fake(qtbot, win)
    if route == "quit":
        assert win.prepare_for_quit()
    else:
        win._on_settings()
        win._settings_window.reset_succeeded.emit()
    assert "shutdown" in fake.calls
    assert win._optional_windows == {}
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert not isValid(fake)


def test_main_window_hide_cancels_and_hides(qtbot):
    win = window(qtbot)
    fake = open_fake(qtbot, win)
    fake.calls.clear()
    win.hide()
    assert fake.calls[:2] == ["cancel_work", "hide_owned_popups"]
    assert not fake.isVisible()


# ── 초기화 성공 때 자기 데이터 지우기(정부대전 5단계 ② 과제 6: clear_data·discard·reset_note) ──
ORDER: list = []


class FakeDiscardWindow(FakeOptionalWindow):
    """저장하지 않고 폐기하는 discard()를 둔 가짜 창."""

    def discard(self):
        self.calls.append("discard")
        ORDER.append("discard")


FAKE_GAME = MiniAppSpec(
    app_id="fake_game", title="가짜\n게임", accessible_name="가짜 게임 실행", description="초기화 지우기 검사용",
    icon_path=resource_root() / "resources" / "icons" / "mini_apps" / "upcoming.svg",
    create_window=FakeDiscardWindow, clear_data=lambda: ORDER.append("clear"), reset_note="가짜 게임 진행",
)


@pytest.fixture
def with_game(monkeypatch):
    monkeypatch.setattr(optional_mini_apps, "OPTIONAL_MINI_APPS", (FAKE, FAKE_GAME))
    ORDER.clear()


def open_card(qtbot, win, app_id):
    popup = open_pocket(qtbot, win)
    qtbot.mouseClick(popup.optional_cards[app_id], Qt.LeftButton)
    qtbot.waitUntil(lambda: app_id in win._optional_windows)
    return win._optional_windows[app_id]


def test_reset_success_discards_without_saving_then_clears_data(qtbot, with_game):
    win = window(qtbot)
    game = open_card(qtbot, win, "fake_game")
    plain = open_card(qtbot, win, "fake")
    game.calls.clear()
    plain.calls.clear()
    win._on_settings()
    win._settings_window.reset_succeeded.emit()
    assert "discard" in game.calls and "shutdown" not in game.calls and "cancel_work" not in game.calls
    assert "shutdown" in plain.calls                          # discard가 없는 창은 지금처럼 shutdown
    assert ORDER == ["discard", "clear"] and win._optional_windows == {}


def test_reset_success_clears_data_even_if_never_opened(qtbot, with_game):
    win = window(qtbot)
    win._on_settings()
    win._settings_window.reset_succeeded.emit()
    assert ORDER == ["clear"]


def test_reset_failure_keeps_data(qtbot, with_game, monkeypatch):
    import sqlite3
    import ui_settings
    win = window(qtbot)
    win._on_settings()
    monkeypatch.setattr(ui_settings.MessageBox, "exec", lambda self: 1)

    def broken():
        raise sqlite3.OperationalError("초기화 실패 흉내")

    monkeypatch.setattr(ui_settings.db, "reset_database", broken)
    monkeypatch.setattr(ui_settings.InfoBar, "error", lambda **kw: None)
    win._settings_window._on_reset()
    assert "clear" not in ORDER


@pytest.mark.parametrize("apps, note", [((FAKE, FAKE_GAME), "가짜 게임 진행 기록도 함께 지워집니다."), ((FAKE,), None)])
def test_reset_confirm_lists_registered_notes(qtbot, monkeypatch, apps, note):
    import ui_settings
    monkeypatch.setattr(optional_mini_apps, "OPTIONAL_MINI_APPS", apps)
    shown = []

    def capture(self):
        shown.append(self.contentLabel.text())
        return 0

    monkeypatch.setattr(ui_settings.MessageBox, "exec", capture)
    win = window(qtbot)
    win._on_settings()
    win._settings_window._on_reset()
    base = "모든 일정, 메모, 스티키 노트가 영구적으로 삭제됩니다."
    expected = f"{base}\n{note}\n정말 초기화하시겠습니까?" if note else f"{base}\n정말 초기화하시겠습니까?"
    assert shown == [expected]


# ── 닫힌 시간(정부대전 근무시간 잠금 설계 2절: closed_notice) ──
from PySide6.QtGui import QIcon  # noqa: E402

from ui_mini_apps import CLOSED_NOTICE_MS  # noqa: E402

CLOSED_TEXT = "근무시간에는 열리지 않습니다\n오늘 12:00부터 할 수 있습니다"
CLOSED = {"text": CLOSED_TEXT}
COLOR_ICON = resource_root() / "resources" / "icons" / "mini_apps" / "unit_converter.svg"

FAKE_CLOSED = MiniAppSpec(
    app_id="fake_closed", title="가짜\n닫힘", accessible_name="가짜 닫힘 실행", description="닫힌 시간 검사용",
    icon_path=COLOR_ICON, create_window=FakeOptionalWindow, closed_notice=lambda: CLOSED["text"],
)


@pytest.fixture
def with_closed(monkeypatch):
    monkeypatch.setattr(optional_mini_apps, "OPTIONAL_MINI_APPS", (FAKE, FAKE_CLOSED))
    CLOSED["text"] = CLOSED_TEXT


def pixels(icon) -> tuple[int, int]:
    """(보이는 화소 수, 그중 색이 있는(r·g·b가 같지 않은) 화소 수)."""
    image = icon.pixmap(48, 48).toImage()
    seen = colored = 0
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            if color.alpha() > 0:
                seen += 1
                colored += not (color.red() == color.green() == color.blue())
    return seen, colored


def test_closed_tile_is_grayscale_but_still_reachable(qtbot, with_closed):
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    closed, plain = popup.optional_cards["fake_closed"], popup.optional_cards["fake"]
    seen, colored = pixels(closed.icon())
    assert pixels(QIcon(str(COLOR_ICON)))[1] > 0                 # 원래 아이콘은 색이 있다
    assert seen > 0 and colored == 0                                # 닫힌 시간: 그림은 그대로, 색만 뺐다
    assert closed.isEnabled() and closed.focusPolicy() == Qt.StrongFocus   # 누르고 Tab으로 갈 수 있다(안내를 봐야 한다)
    assert closed.accessibleName() == "가짜 닫힘 실행 (근무시간에는 열리지 않습니다)"
    assert closed.toolTip() == "근무시간에는 열리지 않습니다 · 오늘 12:00부터 할 수 있습니다"
    assert plain.accessibleName() == "가짜 앱 실행" and plain.toolTip() == "공용 연결부 검사용"
    win._close_mini_apps()


def test_closed_tile_click_shows_notice_and_opens_nothing(qtbot, with_closed):
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    requested = []
    popup.optional_app_requested.connect(requested.append)
    qtbot.mouseClick(popup.optional_cards["fake_closed"], Qt.LeftButton)
    assert requested == [] and win._optional_windows == {} and FakeOptionalWindow.instances == []
    assert popup.isVisible() and win._mini_apps_popup is popup     # 주머니는 열린 채 안내만
    label = popup.closed_notice_label
    assert label.isVisible() and label.text() == CLOSED_TEXT and label.parent() is popup.card
    assert popup.card.rect().contains(label.geometry())             # 카드 밖으로 나가지 않는다(새 최상위 창 아님)
    assert popup._notice_timer.isActive() and popup._notice_timer.interval() == CLOSED_NOTICE_MS == 3000
    popup._notice_timer.timeout.emit()
    assert not label.isVisible()
    win._close_mini_apps()


def test_click_decides_again_when_lunch_starts(qtbot, with_closed):
    """11:59에 연 주머니를 12:00에 누르면 원래 아이콘으로 열린다."""
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    tile = popup.optional_cards["fake_closed"]
    seen = []
    popup.optional_app_requested.connect(lambda app_id: seen.append((app_id, pixels(tile.icon())[1] > 0,
                                                                     tile.accessibleName())))
    CLOSED["text"] = None
    qtbot.mouseClick(tile, Qt.LeftButton)
    qtbot.waitUntil(lambda: "fake_closed" in win._optional_windows)
    assert seen == [("fake_closed", True, "가짜 닫힘 실행")]


def test_click_decides_again_when_lunch_ends(qtbot, with_closed):
    """12:59에 연 주머니를 13:00에 누르면 회색이 되고 안내만 뜬다."""
    CLOSED["text"] = None
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    tile = popup.optional_cards["fake_closed"]
    assert pixels(tile.icon())[1] > 0 and tile.accessibleName() == "가짜 닫힘 실행"
    CLOSED["text"] = CLOSED_TEXT
    qtbot.mouseClick(tile, Qt.LeftButton)
    assert win._optional_windows == {} and popup.closed_notice_label.isVisible()
    assert pixels(tile.icon())[1] == 0 and tile.accessibleName().endswith("(근무시간에는 열리지 않습니다)")
    win._close_mini_apps()


def test_main_refuses_closed_app_without_the_pocket(qtbot, with_closed):
    win = window(qtbot)
    win._open_optional_mini_app("fake_closed")
    assert win._optional_windows == {} and FakeOptionalWindow.instances == []


def test_window_opened_at_lunch_is_not_shown_again_after_lunch(qtbot, with_closed):
    CLOSED["text"] = None
    win = window(qtbot)
    win._open_optional_mini_app("fake_closed")
    fake = win._optional_windows["fake_closed"]
    win._hide_optional_mini_apps()                         # 12:58에 트레이로 숨겼다
    CLOSED["text"] = CLOSED_TEXT                           # 13:05
    fake.calls.clear()
    win._open_optional_mini_app("fake_closed")
    assert not fake.isVisible() and "show_near" not in fake.calls


def test_notice_lets_clicks_through_and_hides_on_another_click(qtbot, with_closed):
    """최종 검토 5: 말풍선은 밑의 타일 누름을 가로채지 않고, 카드 안 다른 곳을 누르면 사라진다(설계 2절)."""
    from PySide6.QtCore import QPoint
    win = window(qtbot)
    popup = open_pocket(qtbot, win)
    qtbot.mouseClick(popup.optional_cards["fake_closed"], Qt.LeftButton)
    label = popup.closed_notice_label
    assert label.isVisible()
    assert popup.childAt(label.mapTo(popup, label.rect().center())) is not label    # 누름은 밑의 위젯으로 간다
    qtbot.mouseClick(popup.card, Qt.LeftButton, pos=QPoint(popup.card.width() // 2, 24))   # 머리 띠 빈 곳
    assert not label.isVisible() and not popup._notice_timer.isActive() and popup.isVisible()
    win._close_mini_apps()
